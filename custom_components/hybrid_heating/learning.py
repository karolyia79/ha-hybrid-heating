"""Background self-learning Schedule Recorder (1 day – 4 weeks or 24h custom template)."""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta
import math
import time
from typing import Any, Callable

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import COOLING_MODES, DOMAIN, STORAGE_VERSION
from .schedule import DAY_KEYS, ScheduleManager

LEARN_MODE_CYCLE = "cycle"
LEARN_MODE_TEMPLATE = "template"


class ScheduleLearner:
    """Passively observes all registered thermostats and builds standardized hourly schedules."""

    def __init__(self, hass: HomeAssistant, entry_id: str):
        self.hass = hass
        self.entry_id = entry_id
        self._store = Store(hass, STORAGE_VERSION, f"{DOMAIN}_learning_{entry_id}")
        self.state: dict[str, Any] = self._empty_state()
        self._last_persist_mono: float = 0.0
        self._dirty: bool = False

    @staticmethod
    def _empty_state() -> dict[str, Any]:
        return {
            "active": False,
            "completed": False,
            "mode": LEARN_MODE_CYCLE,
            "duration_days": 7,
            "target_season": "winter",
            "template_name": "",
            "started_at": None,
            "started_ts": 0.0,
            "ends_at": None,
            "ends_ts": 0.0,
            "cycle_start_monday": None,
            "total_samples": 0,
            "buckets": {},
        }

    async def async_load(self) -> None:
        loaded = await self._store.async_load()
        if isinstance(loaded, dict):
            base = self._empty_state()
            base.update(loaded)
            if not isinstance(base.get("buckets"), dict):
                base["buckets"] = {}
            self.state = base

    async def async_save(self, force: bool = True) -> None:
        now_m = time.monotonic()
        if not force and (not self._dirty or (now_m - self._last_persist_mono) < 300.0):
            return
        self._last_persist_mono = now_m
        self._dirty = False
        await self._store.async_save(self.state)

    async def async_start(
        self,
        now_local: datetime,
        mode: str = LEARN_MODE_CYCLE,
        duration_days: int = 7,
        target_season: str = "winter",
        template_name: str = "",
    ) -> dict[str, Any]:
        if mode not in (LEARN_MODE_CYCLE, LEARN_MODE_TEMPLATE):
            mode = LEARN_MODE_CYCLE
        if target_season not in ("winter", "summer"):
            target_season = "winter"
        if mode == LEARN_MODE_TEMPLATE:
            duration_days = 1
        else:
            duration_days = max(1, min(28, int(duration_days)))

        now_ts = time.time()
        end_dt = now_local + timedelta(days=duration_days)
        ends_ts = now_ts + (duration_days * 86400.0)
        monday = now_local.date() - timedelta(days=now_local.date().weekday())

        self.state = {
            "active": True,
            "completed": False,
            "mode": mode,
            "duration_days": duration_days,
            "target_season": target_season,
            "template_name": (template_name or "").strip(),
            "started_at": now_local.strftime("%Y-%m-%d %H:%M"),
            "started_ts": now_ts,
            "ends_at": end_dt.strftime("%Y-%m-%d %H:%M"),
            "ends_ts": ends_ts,
            "cycle_start_monday": monday.isoformat(),
            "total_samples": 0,
            "buckets": {},
        }
        self._dirty = True
        await self.async_save(force=True)
        return self.state

    async def async_stop(self) -> dict[str, Any]:
        if self.state.get("active"):
            self.state["active"] = False
            self.state["completed"] = self.state.get("total_samples", 0) > 0
            self._dirty = True
            await self.async_save(force=True)
        return self.state

    async def async_discard(self) -> dict[str, Any]:
        self.state = self._empty_state()
        self._dirty = True
        await self.async_save(force=True)
        return self.state

    async def async_record_tick(
        self,
        now_local: datetime,
        now_ts: float,
        all_devices: list[str],
        window_paused: dict[str, bool],
        to_room_target_fn: Callable[[str, float], float | None],
    ) -> bool:
        """Records one 30-second sample for all registered thermostats. Returns True if newly finished."""
        if not self.state.get("active"):
            return False

        ends_ts = float(self.state.get("ends_ts", 0.0))
        if ends_ts > 0 and now_ts >= ends_ts:
            self.state["active"] = False
            self.state["completed"] = self.state.get("total_samples", 0) > 0
            self._dirty = True
            await self.async_save(force=True)
            return True

        mode = self.state.get("mode", LEARN_MODE_CYCLE)
        hour_key = str(now_local.hour)
        buckets = self.state.setdefault("buckets", {})

        # Compute week index (1..4) and day key for cycle mode
        day_key = DAY_KEYS[now_local.weekday()]
        start_monday_s = self.state.get("cycle_start_monday")
        try:
            start_monday = date.fromisoformat(start_monday_s) if start_monday_s else now_local.date()
        except ValueError:
            start_monday = now_local.date()
        delta_days = max(0, (now_local.date() - start_monday).days)
        week_num = min(4, (delta_days // 7) + 1)
        week_key = str(week_num)

        sampled_any = False
        for dev_id in all_devices:
            if window_paused.get(dev_id, False):
                continue
            st = self.hass.states.get(dev_id)
            if not st or st.state in ("unknown", "unavailable", "none", ""):
                continue
            target_season = self.state.get("target_season", "winter")
            if target_season == "summer":
                if st.state in ("dry", "fan_only"):
                    continue
                is_on = st.state in ("cool", "heat")
            else:
                if st.state in COOLING_MODES:
                    continue
                is_on = st.state == "heat"
            raw_t = st.attributes.get("temperature")
            norm_t: float | None = None
            if is_on and raw_t is not None:
                try:
                    t_val = float(raw_t)
                    converted = to_room_target_fn(dev_id, t_val)
                    if converted is not None:
                        norm_t = round(converted * 2) / 2
                except (TypeError, ValueError):
                    norm_t = None

            if mode == LEARN_MODE_TEMPLATE:
                dev_bucket = buckets.setdefault(dev_id, {})
                slot = dev_bucket.setdefault(hour_key, {"on": 0, "off": 0, "temps": {}})
            else:
                dev_bucket = buckets.setdefault(dev_id, {})
                wk_bucket = dev_bucket.setdefault(week_key, {})
                day_bucket = wk_bucket.setdefault(day_key, {})
                slot = day_bucket.setdefault(hour_key, {"on": 0, "off": 0, "temps": {}})

            if is_on:
                slot["on"] = int(slot.get("on", 0)) + 1
                if norm_t is not None:
                    tk = f"{norm_t:.1f}"
                    temps = slot.setdefault("temps", {})
                    temps[tk] = int(temps.get(tk, 0)) + 1
            else:
                slot["off"] = int(slot.get("off", 0)) + 1
            sampled_any = True

        if sampled_any:
            self.state["total_samples"] = int(self.state.get("total_samples", 0)) + 1
            self._dirty = True
            await self.async_save(force=False)

        return False

    @staticmethod
    def _resolve_bucket_cell(slot: dict[str, Any] | None, fallback_temp: float) -> dict[str, Any] | None:
        if not isinstance(slot, dict):
            return None
        on_c = int(slot.get("on", 0))
        off_c = int(slot.get("off", 0))
        total = on_c + off_c
        if total <= 0:
            return None
        is_on = on_c >= off_c
        temps = slot.get("temps", {})
        best_temp = fallback_temp
        if isinstance(temps, dict) and temps:
            # Dominant (mode) temperature; break ties by higher temp
            best_k = max(temps.items(), key=lambda kv: (int(kv[1]), float(kv[0])))[0]
            try:
                best_temp = round(float(best_k) * 2) / 2
            except ValueError:
                best_temp = fallback_temp
        return {"on": is_on, "temp": best_temp, "samples": total}

    def get_status(self, all_devices: list[str], acs: list[str]) -> dict[str, Any]:
        s = self.state
        now_ts = time.time()
        active = bool(s.get("active", False))
        completed = bool(s.get("completed", False))
        started_ts = float(s.get("started_ts", 0.0))
        ends_ts = float(s.get("ends_ts", 0.0))
        total_sec = max(1.0, ends_ts - started_ts) if ends_ts > started_ts else 1.0
        elapsed_sec = max(0.0, min(total_sec, now_ts - started_ts)) if started_ts > 0 else 0.0
        remaining_sec = max(0.0, ends_ts - now_ts) if active and ends_ts > now_ts else 0.0
        progress_pct = round((elapsed_sec / total_sec) * 100.0, 1) if (active or completed) else 0.0
        if completed and not active and s.get("total_samples", 0) > 0:
            progress_pct = min(100.0, progress_pct if progress_pct > 0 else 100.0)

        mode = s.get("mode", LEARN_MODE_CYCLE)
        buckets = s.get("buckets", {})
        preview: dict[str, Any] = {}
        sampled_slots = 0
        weeks_recorded: set[int] = set()

        for dev_id in all_devices:
            fallback_t = 19.5 if dev_id in acs else 22.0
            if mode == LEARN_MODE_TEMPLATE:
                dev_b = buckets.get(dev_id, {})
                hours = []
                for h in range(24):
                    cell = self._resolve_bucket_cell(dev_b.get(str(h)), fallback_t)
                    if cell:
                        sampled_slots += 1
                    hours.append(cell)
                preview[dev_id] = hours
            else:
                dev_b = buckets.get(dev_id, {})
                weeks_out: dict[str, dict[str, list[dict[str, Any] | None]]] = {}
                for w in range(1, 5):
                    wk = str(w)
                    wk_b = dev_b.get(wk, {})
                    if wk_b:
                        weeks_recorded.add(w)
                    days_out: dict[str, list[dict[str, Any] | None]] = {}
                    for dk in DAY_KEYS:
                        day_b = wk_b.get(dk, {})
                        hours = []
                        for h in range(24):
                            cell = self._resolve_bucket_cell(day_b.get(str(h)), fallback_t)
                            if cell:
                                sampled_slots += 1
                            hours.append(cell)
                        days_out[dk] = hours
                    weeks_out[wk] = days_out
                preview[dev_id] = weeks_out

        recorded_weeks = max(weeks_recorded) if weeks_recorded else max(1, min(4, math.ceil(int(s.get("duration_days", 7)) / 7)))

        return {
            "active": active,
            "completed": completed,
            "has_data": sampled_slots > 0,
            "mode": mode,
            "duration_days": int(s.get("duration_days", 7)),
            "recorded_weeks": recorded_weeks,
            "target_season": s.get("target_season", "winter"),
            "template_name": s.get("template_name", ""),
            "started_at": s.get("started_at"),
            "ends_at": s.get("ends_at"),
            "elapsed_hours": round(elapsed_sec / 3600.0, 1),
            "remaining_hours": round(remaining_sec / 3600.0, 1),
            "progress_pct": progress_pct,
            "total_samples": int(s.get("total_samples", 0)),
            "sampled_slots": sampled_slots,
            "preview": preview,
        }

    async def async_apply_to_schedule(
        self,
        schedule: ScheduleManager,
        target_season: str | None = None,
        template_name: str | None = None,
        merge_only_sampled: bool = True,
    ) -> dict[str, Any]:
        """Applies learned hourly slots into the target seasonal cycle or a new custom 24h template."""
        all_devices = list(schedule.fancoils) + list(schedule.acs)
        status = self.get_status(all_devices, schedule.acs)
        if not status["has_data"]:
            raise ValueError("no_learned_data")

        season = target_season if target_season in ("winter", "summer") else status["target_season"]
        profile = copy.deepcopy(schedule.profiles[season])
        mode = status["mode"]
        preview = status["preview"]
        applied_slots = 0

        if mode == LEARN_MODE_TEMPLATE:
            name = (template_name or status["template_name"] or f"Learned {date.today().isoformat()}").strip()
            tid = f"tpl_learned_{int(time.time())}"
            tpl_devs: dict[str, list[dict[str, Any]]] = {}
            for dev_id in all_devices:
                fallback_t = 19.5 if dev_id in schedule.acs else 22.0
                hours = preview.get(dev_id, [None] * 24)
                resolved_hours = []
                last_known = {"on": True, "temp": fallback_t}
                for h in range(24):
                    cell = hours[h] if h < len(hours) else None
                    if cell is not None:
                        last_known = {"on": bool(cell["on"]), "temp": float(cell["temp"])}
                        resolved_hours.append(dict(last_known))
                        applied_slots += 1
                    else:
                        resolved_hours.append(dict(last_known) if not merge_only_sampled else {"on": True, "temp": fallback_t})
                tpl_devs[dev_id] = resolved_hours
            profile.setdefault("templates", {})[tid] = {"name": name, "devices": tpl_devs}
            schedule.profiles[season] = schedule._normalize(profile)
            if schedule.active_season == season:
                schedule.data = schedule.profiles[season]
            await schedule._persist()
            return {"applied_slots": applied_slots, "mode": mode, "season": season, "template_name": name, "template_id": tid}

        # Cycle mode (1-4 weeks)
        needed_weeks = max(int(profile.get("cycle_weeks", 1)), int(status["recorded_weeks"]))
        profile["cycle_weeks"] = max(1, min(4, needed_weeks))
        if self.state.get("cycle_start_monday"):
            profile["cycle_start_monday"] = self.state["cycle_start_monday"]

        for dev_id in all_devices:
            if dev_id not in profile.get("devices", {}):
                continue
            dev_preview = preview.get(dev_id, {})
            for w in range(1, 5):
                wk = str(w)
                for dk in DAY_KEYS:
                    day_hours = dev_preview.get(wk, {}).get(dk, [])
                    for h in range(24):
                        cell = day_hours[h] if h < len(day_hours) else None
                        if cell is not None:
                            profile["devices"][dev_id]["weeks"][wk][dk][h] = {
                                "on": bool(cell["on"]),
                                "temp": float(cell["temp"]),
                            }
                            applied_slots += 1
                        elif not merge_only_sampled:
                            profile["devices"][dev_id]["weeks"][wk][dk][h]["on"] = False

        schedule.profiles[season] = schedule._normalize(profile)
        if schedule.active_season == season:
            schedule.data = schedule.profiles[season]
        await schedule._persist()
        return {"applied_slots": applied_slots, "mode": mode, "season": season, "cycle_weeks": profile["cycle_weeks"]}
