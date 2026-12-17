"""Persistent schedule, multi-week rotation, special days, templates and per-device settings."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import math
from typing import Any
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from .const import DOMAIN, STORAGE_VERSION

DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

HUNGARIAN_FIXED_HOLIDAYS = [
    {"id": "hu_01_01", "name_hu": "Újév", "name_en": "New Year's Day", "month": 1, "day": 1, "end_month": 1, "end_day": 1},
    {"id": "hu_03_15", "name_hu": "Nemzeti ünnep (március 15.)", "name_en": "National Day (March 15)", "month": 3, "day": 15, "end_month": 3, "end_day": 15},
    {"id": "hu_05_01", "name_hu": "A munka ünnepe", "name_en": "Labour Day", "month": 5, "day": 1, "end_month": 5, "end_day": 1},
    {"id": "hu_08_20", "name_hu": "Államalapítás ünnepe", "name_en": "State Foundation Day", "month": 8, "day": 20, "end_month": 8, "end_day": 20},
    {"id": "hu_10_23", "name_hu": "Nemzeti ünnep (október 23.)", "name_en": "National Day (October 23)", "month": 10, "day": 23, "end_month": 10, "end_day": 23},
    {"id": "hu_11_01", "name_hu": "Mindenszentek", "name_en": "All Saints' Day", "month": 11, "day": 1, "end_month": 11, "end_day": 1},
    {"id": "hu_12_25", "name_hu": "Karácsony", "name_en": "Christmas", "month": 12, "day": 25, "end_month": 12, "end_day": 26},
]


def _default_day_hours(default_temp: float, default_on: bool = True) -> list[dict[str, Any]]:
    return [{"on": default_on, "temp": default_temp} for _ in range(24)]


def _nearest_monday_iso(ref: date | None = None) -> str:
    d = ref or date.today()
    monday = d - timedelta(days=d.weekday())
    return monday.isoformat()


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def _safe_float(value: Any, default: float) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return result if math.isfinite(result) else default


class ScheduleManager:
    """Manages 1-4 week rotation schedules, special days, templates, and device config."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        fancoils: list[str],
        acs: list[str],
        heat_source_switch: str | None = None,
    ):
        self.hass = hass
        self.entry_id = entry_id
        self.fancoils = list(fancoils)
        self.acs = list(acs)
        self.heat_source_switch = heat_source_switch
        self._store = Store(hass, STORAGE_VERSION, f"{DOMAIN}_schedule_{entry_id}")
        self.data: dict[str, Any] = {}

    async def async_load(self) -> dict[str, Any]:
        loaded = await self._store.async_load()
        if not isinstance(loaded, dict):
            loaded = {}
        self.data = self._normalize(loaded)
        await self._store.async_save(self.data)
        return self.data

    async def async_save(self, new_data: dict[str, Any] | None = None) -> dict[str, Any]:
        if new_data is not None:
            self.data = self._normalize(new_data)
        await self._store.async_save(self.data)
        return self.data

    def _normalize(self, raw: dict[str, Any]) -> dict[str, Any]:
        cycle_weeks = _safe_int(raw.get("cycle_weeks"), 1)
        if cycle_weeks not in (1, 2, 3, 4):
            cycle_weeks = 1

        cycle_start = raw.get("cycle_start_monday")
        try:
            parsed = date.fromisoformat(cycle_start) if cycle_start else date.today()
            parsed = parsed - timedelta(days=parsed.weekday())
            cycle_start = parsed.isoformat()
        except (TypeError, ValueError):
            cycle_start = _nearest_monday_iso()

        raw_devices = raw.get("devices", {}) if isinstance(raw.get("devices"), dict) else {}
        devices: dict[str, dict[str, Any]] = {}

        all_entities = [(e, "fancoil", 22.0, 0) for e in self.fancoils] + [
            (e, "ac", 19.5, idx + 1) for idx, e in enumerate(self.acs)
        ]
        if self.heat_source_switch:
            all_entities.append((self.heat_source_switch, "boiler", 20.0, 0))

        for entity_id, dev_type, def_temp, def_prio in all_entities:
            existing = raw_devices.get(entity_id, {}) if isinstance(raw_devices.get(entity_id), dict) else {}
            raw_weeks = existing.get("weeks", {}) if isinstance(existing.get("weeks"), dict) else {}
            weeks: dict[str, dict[str, list[dict[str, Any]]]] = {}
            for w in range(1, 5):
                wk = str(w)
                w_data = raw_weeks.get(wk, {}) if isinstance(raw_weeks.get(wk), dict) else {}
                week_norm: dict[str, list[dict[str, Any]]] = {}
                for day in DAY_KEYS:
                    hours = w_data.get(day)
                    if isinstance(hours, list) and len(hours) == 24:
                        norm_hours = []
                        for h in hours:
                            if isinstance(h, dict):
                                is_on = bool(h.get("on", True))
                                try:
                                    t = float(h.get("temp", def_temp))
                                except (TypeError, ValueError, OverflowError):
                                    t = def_temp
                                norm_hours.append({"on": is_on, "temp": round(_safe_float(t, def_temp) * 2) / 2})
                            else:
                                norm_hours.append({"on": True, "temp": def_temp})
                        week_norm[day] = norm_hours
                    else:
                        week_norm[day] = _default_day_hours(def_temp, True)
                weeks[wk] = week_norm

            devices[entity_id] = {
                "type": dev_type,
                "enabled": bool(existing.get("enabled", True)),
                "priority": _safe_int(existing.get("priority"), def_prio) if dev_type == "ac" else 0,
                "room_temp_sensor": existing.get("room_temp_sensor") or "",
                "temperature_source": (
                    "room"
                    if dev_type == "boiler" or existing.get("temperature_source") == "room"
                    else "thermostat"
                ),
                "window_sensors": self._normalize_window_sensors(
                    existing.get("window_sensors", existing.get("window_sensor"))
                ),
                "weeks": weeks,
            }

        raw_templates = raw.get("templates", {}) if isinstance(raw.get("templates"), dict) else {}
        templates: dict[str, dict[str, Any]] = {}
        for tid, tpl in raw_templates.items():
            if not isinstance(tpl, dict):
                continue
            tpl_devs = tpl.get("devices", {}) if isinstance(tpl.get("devices"), dict) else {}
            norm_tpl_devs = {}
            for entity_id, _, def_temp, _ in all_entities:
                hours = tpl_devs.get(entity_id)
                if isinstance(hours, list) and len(hours) == 24:
                    norm_tpl_devs[entity_id] = [
                        {
                            "on": bool(h.get("on", True)) if isinstance(h, dict) else True,
                            "temp": round(_safe_float(h.get("temp"), def_temp) * 2) / 2
                            if isinstance(h, dict)
                            else def_temp,
                        }
                        for h in hours
                    ]
                else:
                    norm_tpl_devs[entity_id] = _default_day_hours(def_temp, True)
            templates[str(tid)] = {
                "name": str(tpl.get("name", tid)),
                "devices": norm_tpl_devs,
            }

        raw_specials = raw.get("special_days", []) if isinstance(raw.get("special_days"), list) else []
        special_days: list[dict[str, Any]] = []
        for idx, sp in enumerate(raw_specials):
            if not isinstance(sp, dict):
                continue
            start_s = str(sp.get("start_date", ""))
            end_s = str(sp.get("end_date", start_s))
            try:
                d1 = date.fromisoformat(start_s)
                d2 = date.fromisoformat(end_s)
                if d2 < d1:
                    d2 = d1
            except ValueError:
                continue

            sp_type = sp.get("type", "use_cycle_day")
            if sp_type not in ("use_cycle_day", "vacation", "template"):
                sp_type = "use_cycle_day"

            ret_hour = sp.get("return_hour")
            if ret_hour in ("", None):
                ret_hour_val = None
            else:
                try:
                    ret_hour_val = max(0, min(23, int(ret_hour)))
                except (TypeError, ValueError):
                    ret_hour_val = None

            vac_temp = round(_safe_float(sp.get("vacation_temp"), 16.5) * 2) / 2

            special_days.append({
                "id": str(sp.get("id") or f"sp_{idx}_{start_s}"),
                "name": str(sp.get("name") or "Special Day"),
                "start_date": d1.isoformat(),
                "end_date": d2.isoformat(),
                "repeat_yearly": bool(sp.get("repeat_yearly", False)),
                "type": sp_type,
                "cycle_week": max(1, min(4, _safe_int(sp.get("cycle_week"), 1))),
                "cycle_day": sp.get("cycle_day") if sp.get("cycle_day") in DAY_KEYS else "sun",
                "vacation_temp": vac_temp,
                "return_hour": ret_hour_val,
                "template_id": str(sp.get("template_id") or ""),
            })

        return {
            "cycle_weeks": cycle_weeks,
            "cycle_start_monday": cycle_start,
            "devices": devices,
            "templates": templates,
            "special_days": special_days,
        }

    def add_hungarian_fixed_holidays(self, lang: str = "en", year: int | None = None) -> int:
        """Adds Hungarian fixed public holidays mapped to Week 1 Sunday."""
        yr = year or date.today().year
        use_hu = (lang or "en").lower().startswith("hu")
        existing_keys = {
            (sp["start_date"][5:], sp["end_date"][5:], sp["repeat_yearly"])
            for sp in self.data.get("special_days", [])
        }
        added = 0
        for hol in HUNGARIAN_FIXED_HOLIDAYS:
            s_md = f"{hol['month']:02d}-{hol['day']:02d}"
            e_md = f"{hol['end_month']:02d}-{hol['end_day']:02d}"
            if (s_md, e_md, True) in existing_keys:
                continue
            self.data["special_days"].append({
                "id": hol["id"],
                "name": hol["name_hu"] if use_hu else hol["name_en"],
                "start_date": f"{yr}-{s_md}",
                "end_date": f"{yr}-{e_md}",
                "repeat_yearly": True,
                "type": "use_cycle_day",
                "cycle_week": 1,
                "cycle_day": "sun",
                "vacation_temp": 16.5,
                "return_hour": None,
                "template_id": "",
            })
            added += 1
        return added

    def get_cycle_position(self, today: date) -> tuple[int, str]:
        cycle_weeks = self.data.get("cycle_weeks", 1)
        start = date.fromisoformat(self.data["cycle_start_monday"])
        delta_days = (today - start).days
        week_num = ((delta_days // 7) % cycle_weeks) + 1
        day_key = DAY_KEYS[today.weekday()]
        return week_num, day_key

    def _matches_special(self, sp: dict[str, Any], now_local: datetime) -> tuple[bool, bool]:
        today = now_local.date()
        d1 = date.fromisoformat(sp["start_date"])
        d2 = date.fromisoformat(sp["end_date"])

        if sp.get("repeat_yearly"):
            md_today = (today.month, today.day)
            md1 = (d1.month, d1.day)
            md2 = (d2.month, d2.day)
            if md1 <= md2:
                in_range = md1 <= md_today <= md2
            else:
                in_range = md_today >= md1 or md_today <= md2
            is_last_day = md_today == md2
        else:
            in_range = d1 <= today <= d2
            is_last_day = today == d2

        if not in_range:
            return False, False

        if sp["type"] == "vacation" and is_last_day and sp.get("return_hour") is not None:
            if now_local.hour >= int(sp["return_hour"]):
                return False, True

        return True, False

    def get_active_special(self, now_local: datetime) -> dict[str, Any] | None:
        prio = {"vacation": 3, "template": 2, "use_cycle_day": 1}
        matched = []
        for sp in self.data.get("special_days", []):
            ok, _ = self._matches_special(sp, now_local)
            if ok:
                matched.append(sp)
        if not matched:
            return None
        matched.sort(key=lambda x: prio.get(x["type"], 0), reverse=True)
        return matched[0]

    def get_device_config(self, entity_id: str) -> dict[str, Any]:
        return self.data.get("devices", {}).get(entity_id, {
            "type": (
                "boiler"
                if entity_id == self.heat_source_switch
                else "ac" if entity_id in self.acs else "fancoil"
            ),
            "enabled": True,
            "priority": 1,
            "room_temp_sensor": "",
            "temperature_source": "thermostat",
            "window_sensors": [],
        })

    @staticmethod
    def _normalize_window_sensors(raw_sensors: Any) -> list[str]:
        if isinstance(raw_sensors, str):
            sensors = [raw_sensors]
        elif isinstance(raw_sensors, list):
            sensors = raw_sensors
        else:
            sensors = []
        return list(dict.fromkeys(sensor for sensor in sensors if isinstance(sensor, str) and sensor))

    def get_ordered_acs(self) -> list[str]:
        return sorted(
            self.acs,
            key=lambda e: (self.get_device_config(e).get("priority", 99), self.acs.index(e)),
        )

    def resolve_device_slot(
        self,
        entity_id: str,
        now_local: datetime,
        manual_template_id: str | None = None,
    ) -> dict[str, Any]:
        dev = self.get_device_config(entity_id)
        enabled = bool(dev.get("enabled", True))
        hour = now_local.hour
        week_num, day_key = self.get_cycle_position(now_local.date())
        special = self.get_active_special(now_local)

        if special is not None:
            sp_type = special["type"]
            sp_name = special["name"]
            if sp_type == "vacation":
                temp = float(special.get("vacation_temp", 16.5))
                return {
                    "enabled": enabled,
                    "on": enabled,
                    "temp": temp,
                    "slot_key": f"vac:{special['id']}:{temp}",
                    "source": "vacation",
                    "is_vacation": True,
                    "special_name": sp_name,
                    "cycle_week": week_num,
                    "cycle_day": day_key,
                }
            if sp_type == "template":
                tpl = self.data.get("templates", {}).get(special.get("template_id", ""))
                if tpl and entity_id in tpl.get("devices", {}):
                    cell = tpl["devices"][entity_id][hour]
                    return {
                        "enabled": enabled,
                        "on": enabled and bool(cell["on"]),
                        "temp": float(cell["temp"]),
                        "slot_key": f"tpl:{special['template_id']}:{hour}:{cell['on']}:{cell['temp']}",
                        "source": "special_template",
                        "is_vacation": False,
                        "special_name": sp_name,
                        "cycle_week": week_num,
                        "cycle_day": day_key,
                    }
            if sp_type == "use_cycle_day":
                w_str = str(special.get("cycle_week", 1))
                d_key = special.get("cycle_day", "sun")
                cell = dev["weeks"][w_str][d_key][hour]
                return {
                    "enabled": enabled,
                    "on": enabled and bool(cell["on"]),
                    "temp": float(cell["temp"]),
                    "slot_key": f"spday:{special['id']}:{w_str}:{d_key}:{hour}:{cell['on']}:{cell['temp']}",
                    "source": "special_cycle",
                    "is_vacation": False,
                    "special_name": sp_name,
                    "cycle_week": int(w_str),
                    "cycle_day": d_key,
                }

        if manual_template_id:
            tpl = self.data.get("templates", {}).get(manual_template_id)
            if tpl and entity_id in tpl.get("devices", {}):
                cell = tpl["devices"][entity_id][hour]
                return {
                    "enabled": enabled,
                    "on": enabled and bool(cell["on"]),
                    "temp": float(cell["temp"]),
                    "slot_key": f"manual_tpl:{manual_template_id}:{hour}:{cell['on']}:{cell['temp']}",
                    "source": "manual_template",
                    "is_vacation": False,
                    "special_name": None,
                    "cycle_week": week_num,
                    "cycle_day": day_key,
                }

        cell = dev["weeks"][str(week_num)][day_key][hour]
        return {
            "enabled": enabled,
            "on": enabled and bool(cell["on"]),
            "temp": float(cell["temp"]),
            "slot_key": f"cyc:{week_num}:{day_key}:{hour}:{cell['on']}:{cell['temp']}",
            "source": "cycle",
            "is_vacation": False,
            "special_name": None,
            "cycle_week": week_num,
            "cycle_day": day_key,
        }
