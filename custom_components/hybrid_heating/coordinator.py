"""Main state machine coordinator for Hybrid Heating Controller (v1.4.0)."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import timedelta
import logging
import time
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import *
from .learning import ScheduleLearner
from .schedule import ScheduleManager

_LOGGER = logging.getLogger(__name__)

FAN_SYNONYMS = {
    "quiet": ["quiet", "silent", "mute", "low", "min", "1"],
    "low": ["low", "quiet", "silent", "min", "1"],
    "auto": ["auto", "medium", "mid", "normal"],
    "medium": ["medium", "mid", "auto", "normal"],
    "high": ["high", "max", "turbo", "auto"],
}


def build_device_info(entry_id: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name="Hybrid Heating Controller",
        manufacturer="karolyia79",
        model="Hybrid Heating Controller",
        sw_version=VERSION,
    )


class HybridHeatingCoordinator(DataUpdateCoordinator):
    """Coordinates modular buffer, circuits, rooms, wall thermostats, fancoils, ACs, PV/battery, frost, window & overrides."""

    def __init__(self, hass: HomeAssistant, entry_id: str, config: dict[str, Any]):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
        )
        self.entry_id = entry_id
        self.cfg = config
        subs = infer_subsystems(config)
        self.subsystems = subs
        self.schedule = ScheduleManager(
            hass,
            entry_id,
            list(config.get(CONF_FANCOILS, [])) if subs[CONF_HAS_FANCOILS] else [],
            list(config.get(CONF_ACS, [])) if subs[CONF_HAS_ACS] else [],
        )
        self.learner = ScheduleLearner(hass, entry_id)
        self._state_store = Store(hass, STORAGE_VERSION, f"{DOMAIN}_runtime_{entry_id}")

        # Persistent switches & runtime flags
        self.automation_enabled: bool = True
        self.control_mode: str = CONTROL_MODE_AUTO
        self.auto_away_enabled: bool = True
        self._battery_can_discharge: bool = False
        self._away_active: bool = False
        self._away_suppressed_date: str | None = None
        self._buffer_min_since_stop: float | None = None
        self._last_pump_run_ts: float = time.time()

        # Persisted overrides, boost, startup snapshot & legacy takeover
        self._manual_overrides: dict[str, dict[str, Any]] = {}
        self._room_overrides: dict[str, dict[str, Any]] = {}
        self._startup_snapshot: dict[str, Any] | None = None
        self._legacy_automation_states: dict[str, str] = {}
        self._boost_until: float = 0.0
        self._boost_delta: float = DEFAULT_BOOST_DELTA_TEMP

        # Tracking last commanded states (for manual edit detection without ping-pong)
        self._last_commanded: dict[str, dict[str, Any]] = {}
        self._last_wall_synced: dict[str, dict[str, Any]] = {}
        self._last_fan_mode: dict[str, str] = {}

        # Dynamic AC calibration (RAM)
        self._dynamic_offsets: dict[str, float] = {}
        self._dynamic_calib_ts: dict[str, float] = {}

        # Volatile runtime state
        self._pure_pv_active: bool = False
        self._pure_pv_stage: int = 0
        self._battery_heating_active: bool = False
        self._buffer_overheat: bool = False
        self._summer_standby: bool = False
        self._min_temp_active: bool = False
        self._antiseize_started_at: float | None = None
        self._away_applied_at: float | None = None
        self._fire_reminder_active: bool = False
        self._fire_reminder_sent_ts: float = 0.0
        self._buffer_history: deque[tuple[float, float]] = deque(maxlen=40)
        self._buffer_trend: str = TREND_STAGNATING
        self._buffer_rate_c_per_h: float = 0.0
        self._buffer_was_warm_recently: bool = False
        self._solar_pause_blocked_by_cold: bool = False

        # Cloud filter timers
        self._pv_on_since: float | None = None
        self._pv_off_since: float | None = None

        # Per-device tracking
        self._frost_active: dict[str, bool] = {}
        self._window_open_since: dict[str, float] = {}
        self._window_closed_since: dict[str, float] = {}
        self._window_paused: dict[str, bool] = {}
        self._ac_last_on_ts: dict[str, float] = {}
        self._ac_last_off_ts: dict[str, float] = {}
        self._last_applied_key: dict[str, str] = {}
        self._fancoil_group_ready: bool = False

        # Recorder-free RAM decision log (last 50 events) & dry-run action buffer
        self._decision_log: deque[dict[str, Any]] = deque(maxlen=50)
        self._last_log_dedup: dict[str, float] = {}
        self._dry_run_actions: list[str] = []

        self.current_mode: str = MODE_STANDBY
        self._last_reported_mode: str | None = None
        self._last_saved_snapshot: dict[str, Any] = {}
        self._mode_runtime_seconds: dict[str, float] = {"pv": 0.0, "battery": 0.0}
        self._mode_energy_kwh: dict[str, float] = {"pv": 0.0, "battery": 0.0}
        self._stats_last_update: float | None = None
        self._stats_last_mode: str | None = None
        self._stats_last_power_watts = 0.0
        self._stats_last_persist = time.monotonic()
        self._active_notifications: dict[str, str] = {}
        self._notifications_initialized = False

    @property
    def dry_run(self) -> bool:
        return bool(self.cfg.get(CONF_DRY_RUN, False))

    def _log_decision(self, key: str, params: dict[str, Any] | None = None, level: str = "info") -> None:
        """Records an in-memory event for the Live Decision Log (zero Recorder writes)."""
        p = params or {}
        dedup_sig = f"{key}:{sorted(p.items())}"
        now_m = time.monotonic()
        last_t = self._last_log_dedup.get(dedup_sig)
        if last_t is not None and (now_m - last_t) < 60.0:
            return
        self._last_log_dedup[dedup_sig] = now_m
        self._decision_log.appendleft({
            "ts": dt_util.now().strftime("%H:%M:%S"),
            "key": key,
            "params": p,
            "level": level,
        })

    def clear_decision_log(self) -> None:
        self._decision_log.clear()
        self._last_log_dedup.clear()

    async def async_initialize(self) -> None:
        await self.schedule.async_load()
        await self.learner.async_load()
        saved = await self._state_store.async_load()
        if isinstance(saved, dict):
            self.automation_enabled = bool(saved.get("automation_enabled", True))
            saved_mode = saved.get("control_mode")
            self.control_mode = (
                saved_mode
                if saved_mode in CONTROL_MODES
                else (CONTROL_MODE_AUTO if self.automation_enabled else CONTROL_MODE_PAUSED)
            )
            self.automation_enabled = self.control_mode != CONTROL_MODE_PAUSED
            self.auto_away_enabled = bool(saved.get("auto_away_enabled", True))
            self._battery_can_discharge = bool(saved.get("battery_can_discharge", False))
            self._away_active = bool(saved.get("away_active", False))
            self._away_suppressed_date = saved.get("away_suppressed_date")

            if isinstance(saved.get("startup_snapshot"), dict):
                self._startup_snapshot = saved["startup_snapshot"]
            if isinstance(saved.get("legacy_automation_states"), dict):
                self._legacy_automation_states = {
                    str(k): str(v) for k, v in saved["legacy_automation_states"].items()
                }

            now_ts = time.time()
            raw_ov = saved.get("manual_overrides", {})
            if isinstance(raw_ov, dict):
                for eid, ov in raw_ov.items():
                    if isinstance(ov, dict) and float(ov.get("until", 0)) > now_ts:
                        self._manual_overrides[str(eid)] = {
                            "until": float(ov["until"]),
                            "mode": str(ov.get("mode", "heat")),
                            "temp": float(ov["temp"]) if ov.get("temp") is not None else None,
                            "set_at": float(ov.get("set_at", now_ts)),
                            "source": str(ov.get("source", "device")),
                        }
            raw_rov = saved.get("room_overrides", {})
            if isinstance(raw_rov, dict):
                for rid, ov in raw_rov.items():
                    if isinstance(ov, dict) and float(ov.get("until", 0)) > now_ts:
                        self._room_overrides[str(rid)] = {
                            "until": float(ov["until"]),
                            "mode": str(ov.get("mode", "heat")),
                            "temp": float(ov["temp"]) if ov.get("temp") is not None else None,
                            "set_at": float(ov.get("set_at", now_ts)),
                            "source": str(ov.get("source", "room")),
                        }

            boost_until = float(saved.get("boost_until", 0.0) or 0.0)
            if boost_until > now_ts:
                self._boost_until = boost_until
                self._boost_delta = float(saved.get("boost_delta", DEFAULT_BOOST_DELTA_TEMP))

            stats = saved.get("mode_runtime_seconds", {})
            energy_stats = saved.get("mode_energy_kwh", {})
            if isinstance(stats, dict):
                for key in self._mode_runtime_seconds:
                    try:
                        self._mode_runtime_seconds[key] = max(0.0, float(stats.get(key, 0.0)))
                    except (TypeError, ValueError):
                        continue
            if isinstance(energy_stats, dict):
                for key in self._mode_energy_kwh:
                    try:
                        self._mode_energy_kwh[key] = max(0.0, float(energy_stats.get(key, 0.0)))
                    except (TypeError, ValueError):
                        continue
            bmin = saved.get("buffer_min_since_stop")
            self._buffer_min_since_stop = float(bmin) if bmin is not None else None
            lp = saved.get("last_pump_run_ts")
            if lp is not None:
                self._last_pump_run_ts = float(lp)
            self._last_saved_snapshot = dict(saved)

    async def _async_persist_runtime(self) -> None:
        snapshot = {
            "automation_enabled": self.automation_enabled,
            "control_mode": self.control_mode,
            "auto_away_enabled": self.auto_away_enabled,
            "battery_can_discharge": self._battery_can_discharge,
            "away_active": self._away_active,
            "away_suppressed_date": self._away_suppressed_date,
            "buffer_min_since_stop": self._buffer_min_since_stop,
            "last_pump_run_ts": round(self._last_pump_run_ts, 0),
            "startup_snapshot": self._startup_snapshot,
            "legacy_automation_states": self._legacy_automation_states,
            "boost_until": round(self._boost_until, 0) if self._boost_until > time.time() else 0.0,
            "boost_delta": self._boost_delta,
            "manual_overrides": {
                eid: {
                    "until": round(ov["until"], 0),
                    "mode": ov["mode"],
                    "temp": ov["temp"],
                    "set_at": round(ov["set_at"], 0),
                    "source": ov.get("source", "device"),
                }
                for eid, ov in self._manual_overrides.items()
            },
            "room_overrides": {
                rid: {
                    "until": round(ov["until"], 0),
                    "mode": ov["mode"],
                    "temp": ov["temp"],
                    "set_at": round(ov["set_at"], 0),
                    "source": ov.get("source", "room"),
                }
                for rid, ov in self._room_overrides.items()
            },
        }
        now = time.monotonic()
        if (
            now - self._stats_last_persist >= 900
            or "mode_runtime_seconds" not in self._last_saved_snapshot
            or "mode_energy_kwh" not in self._last_saved_snapshot
        ):
            snapshot["mode_runtime_seconds"] = {
                key: round(value, 1)
                for key, value in self._mode_runtime_seconds.items()
            }
            snapshot["mode_energy_kwh"] = {
                key: round(value, 4)
                for key, value in self._mode_energy_kwh.items()
            }
            self._stats_last_persist = now
        elif (
            "mode_runtime_seconds" in self._last_saved_snapshot
            and "mode_energy_kwh" in self._last_saved_snapshot
        ):
            snapshot["mode_runtime_seconds"] = self._last_saved_snapshot["mode_runtime_seconds"]
            snapshot["mode_energy_kwh"] = self._last_saved_snapshot["mode_energy_kwh"]
        if snapshot != self._last_saved_snapshot:
            self._last_saved_snapshot = snapshot
            await self._state_store.async_save(snapshot)

    # ------------------------------------------------------------------
    # Startup Snapshot, Legacy Automations & Shutdown Restore
    # ------------------------------------------------------------------
    def _capture_startup_snapshot(self) -> dict[str, Any]:
        subs = infer_subsystems(self.cfg)
        pump_id = self.cfg.get(CONF_PUMP_SWITCH) if (subs[CONF_HAS_BUFFER] or subs[CONF_HAS_FANCOILS]) else None
        pump_val = None
        if pump_id and (pst := self.hass.states.get(pump_id)):
            pump_val = pst.state == "on"

        devices_snap: dict[str, dict[str, Any]] = {}
        for dev_id in (list(self.cfg.get(CONF_FANCOILS, [])) + list(self.cfg.get(CONF_ACS, []))):
            st = self.hass.states.get(dev_id)
            if st and st.state not in ("unknown", "unavailable"):
                raw_t = st.attributes.get("temperature")
                devices_snap[dev_id] = {
                    "mode": st.state,
                    "temp": float(raw_t) if raw_t is not None else None,
                }

        circuits_snap: dict[str, dict[str, Any]] = {}
        for circ in self.schedule.get_circuits():
            ctrl = circ.get("control_entity")
            if ctrl:
                circuits_snap[circ["id"]] = {
                    "entity": ctrl,
                    "active": self._is_circuit_entity_on(ctrl),
                }

        legacy_snap: dict[str, str] = {}
        for aid in self.cfg.get(CONF_LEGACY_AUTOMATIONS, []) or []:
            st = self.hass.states.get(aid)
            if st and st.state in ("on", "off"):
                legacy_snap[aid] = st.state

        snap = {
            "captured_at": dt_util.now().strftime("%Y-%m-%d %H:%M"),
            "pump_entity": pump_id,
            "pump_on": pump_val,
            "devices": devices_snap,
            "circuits": circuits_snap,
            "legacy_automations": legacy_snap,
        }
        self._startup_snapshot = snap
        self._log_decision("snapshot_captured", {"count": len(devices_snap)})
        return snap

    async def _async_takeover_legacy_automations(self) -> None:
        legacy_list = list(self.cfg.get(CONF_LEGACY_AUTOMATIONS, []) or [])
        if not legacy_list:
            return
        for aid in legacy_list:
            st = self.hass.states.get(aid)
            if not st or st.state in ("unknown", "unavailable"):
                continue
            if aid not in self._legacy_automation_states:
                self._legacy_automation_states[aid] = st.state
            if st.state == "on":
                if self.dry_run:
                    self._dry_run_actions.append(f"automation.turn_off({aid})")
                else:
                    await self.hass.services.async_call(
                        "automation", "turn_off", {"entity_id": aid, "stop_actions": False}
                    )
                    self._log_decision("legacy_taken_over", {"entity": aid})

    async def _async_restore_legacy_automations(self) -> None:
        if not self._legacy_automation_states:
            return
        restored = 0
        for aid, orig_state in list(self._legacy_automation_states.items()):
            if orig_state == "on":
                if self.dry_run:
                    self._dry_run_actions.append(f"automation.turn_on({aid})")
                else:
                    await self.hass.services.async_call("automation", "turn_on", {"entity_id": aid})
                    restored += 1
        self._legacy_automation_states.clear()
        if restored:
            self._log_decision("legacy_restored", {"count": restored})

    async def async_set_control_mode(self, mode: str) -> None:
        if mode not in CONTROL_MODES:
            raise ValueError(f"Unknown control mode: {mode}")
        was_paused = self.control_mode == CONTROL_MODE_PAUSED
        self.control_mode = mode
        self.automation_enabled = mode != CONTROL_MODE_PAUSED
        if was_paused and self.automation_enabled:
            self._capture_startup_snapshot()
            await self._async_takeover_legacy_automations()
        self.reset_applied_keys()

    def set_control_mode(self, mode: str) -> None:
        if mode not in CONTROL_MODES:
            raise ValueError(f"Unknown control mode: {mode}")
        was_paused = self.control_mode == CONTROL_MODE_PAUSED
        self.control_mode = mode
        self.automation_enabled = mode != CONTROL_MODE_PAUSED
        if was_paused and self.automation_enabled:
            self._capture_startup_snapshot()
        self.reset_applied_keys()

    async def async_pause_with_mode(
        self,
        pause_mode: str = PAUSE_BEHAVIOR_ONLY,
        restore_legacy: bool | None = None,
    ) -> None:
        """Pauses automation with selectable behavior: pause_only, restore_snapshot, or all_off."""
        if pause_mode not in PAUSE_BEHAVIORS:
            pause_mode = PAUSE_BEHAVIOR_ONLY
        should_restore_legacy = (
            bool(self.cfg.get(CONF_RESTORE_LEGACY_ON_PAUSE, True))
            if restore_legacy is None
            else bool(restore_legacy)
        )

        self.control_mode = CONTROL_MODE_PAUSED
        self.automation_enabled = False
        self._boost_until = 0.0
        self.reset_applied_keys()

        subs = infer_subsystems(self.cfg)
        buf_temp = self._get_float(self.cfg.get(CONF_BUFFER_TEMP)) if subs[CONF_HAS_BUFFER] else None
        buf_min = float(self.cfg.get(CONF_BUFFER_MIN, DEFAULT_BUFFER_MIN))

        if pause_mode == PAUSE_BEHAVIOR_RESTORE and self._startup_snapshot:
            snap = self._startup_snapshot
            for dev_id, dstate in snap.get("devices", {}).items():
                await self._apply_climate(
                    dev_id,
                    dstate.get("mode", "off"),
                    dstate.get("temp"),
                    f"restore:{dev_id}",
                    force=True,
                    respect_cooling=False,
                )
            for cid, cstate in snap.get("circuits", {}).items():
                if cstate.get("entity") and cstate.get("active") is not None:
                    await self._set_circuit_entity(cstate["entity"], bool(cstate["active"]))
            pump_ent = snap.get("pump_entity")
            pump_on = snap.get("pump_on")
            if pump_ent and pump_on is not None:
                if pump_on and buf_temp is not None and buf_temp < buf_min:
                    self._log_decision("restore_pump_skipped_cold", {"temp": buf_temp}, level="warn")
                else:
                    await self._set_switch(pump_ent, bool(pump_on))
            self._log_decision("shutdown_restored", {"at": snap.get("captured_at", "")})
        elif pause_mode == PAUSE_BEHAVIOR_ALL_OFF:
            for dev_id in (list(self.cfg.get(CONF_FANCOILS, [])) + list(self.cfg.get(CONF_ACS, []))):
                await self._apply_climate(dev_id, "off", None, f"all_off:{dev_id}", force=True, respect_cooling=True)
            for circ in self.schedule.get_circuits():
                if circ.get("control_entity"):
                    await self._set_circuit_entity(circ["control_entity"], False)
            pump_id = self.cfg.get(CONF_PUMP_SWITCH) if (subs[CONF_HAS_BUFFER] or subs[CONF_HAS_FANCOILS]) else None
            if pump_id and not self._buffer_overheat:
                await self._set_switch(pump_id, False)
            self._log_decision("shutdown_all_off")
        else:
            self._log_decision("shutdown_pause_only")

        if should_restore_legacy:
            await self._async_restore_legacy_automations()

        await self._async_persist_runtime()

    # ------------------------------------------------------------------
    # Boost, Away, Overrides helpers
    # ------------------------------------------------------------------
    def activate_boost(self, minutes: int | None = None, delta: float | None = None) -> None:
        mins = minutes if minutes is not None else int(self.cfg.get(CONF_BOOST_MINUTES, DEFAULT_BOOST_MINUTES))
        d_temp = delta if delta is not None else float(self.cfg.get(CONF_BOOST_DELTA_TEMP, DEFAULT_BOOST_DELTA_TEMP))
        self._boost_until = time.time() + max(5, mins) * 60.0
        self._boost_delta = max(0.5, min(5.0, d_temp))
        self.reset_applied_keys()
        self._log_decision("boost_started", {"min": mins, "delta": self._boost_delta})

    def cancel_boost(self) -> None:
        if self._boost_until > 0:
            self._boost_until = 0.0
            self.reset_applied_keys()
            self._log_decision("boost_ended")

    def is_boost_active(self, now_ts: float) -> bool:
        if self._boost_until > 0 and now_ts >= self._boost_until:
            self._boost_until = 0.0
            self.reset_applied_keys()
            self._log_decision("boost_ended")
            return False
        return self._boost_until > now_ts

    def clear_away_for_today(self) -> None:
        today_str = dt_util.now().date().isoformat()
        self._away_active = False
        self._away_applied_at = None
        self._away_suppressed_date = today_str
        for ac in self.cfg.get(CONF_ACS, []):
            self._last_applied_key.pop(ac, None)

    def set_room_manual_override(
        self,
        room_id: str,
        mode: str,
        temp: float | None,
        source: str = "room",
    ) -> None:
        """Sets a room-level manual override for configured manual_override_minutes (default 120m)."""
        mins = max(1, int(self.cfg.get(CONF_MANUAL_OVERRIDE_MIN, DEFAULT_MANUAL_OVERRIDE_MIN) or DEFAULT_MANUAL_OVERRIDE_MIN))
        now_ts = time.time()
        room = self.schedule.get_room(room_id)
        self._room_overrides[room_id] = {
            "until": now_ts + (mins * 60.0),
            "mode": mode,
            "temp": round(float(temp) * 2) / 2 if temp is not None else None,
            "set_at": now_ts,
            "source": source,
        }
        if room:
            for dev_id in room.get("devices", []):
                self._manual_overrides.pop(dev_id, None)
                self._last_applied_key.pop(dev_id, None)
            self._log_decision("room_override_set", {
                "room": room["name"],
                "temp": f"{temp}°C" if temp is not None else mode,
                "min": mins,
            })

    def clear_manual_override(self, entity_id: str | None = None, room_id: str | None = None) -> None:
        if room_id:
            self._room_overrides.pop(room_id, None)
            room = self.schedule.get_room(room_id)
            if room:
                for dev_id in room.get("devices", []):
                    self._last_applied_key.pop(dev_id, None)
                self._log_decision("override_cleared", {"target": room["name"]})
        elif entity_id:
            self._manual_overrides.pop(entity_id, None)
            self._last_applied_key.pop(entity_id, None)
            room = self.schedule.get_room_for_device(entity_id)
            if room and room["id"] in self._room_overrides:
                self._room_overrides.pop(room["id"], None)
                for dev_id in room.get("devices", []):
                    self._last_applied_key.pop(dev_id, None)
            self._log_decision("override_cleared", {"target": entity_id})
        else:
            self._manual_overrides.clear()
            self._room_overrides.clear()
            self._last_applied_key.clear()
            self._log_decision("override_cleared", {"target": "ALL"})

    def reset_applied_keys(self) -> None:
        self._last_applied_key.clear()

    # ------------------------------------------------------------------
    # Sensor Readers
    # ------------------------------------------------------------------
    def _get_float(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unknown", "unavailable", "none", ""):
            return None
        try:
            return float(state.state)
        except ValueError:
            return None

    def _read_weather_temp(self, entity_id: str) -> float | None:
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unknown", "unavailable", "none", ""):
            return None
        val = state.attributes.get("temperature")
        if val is None:
            return None
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    def _get_outdoor_temp(self) -> tuple[float | None, str | None]:
        configured = self.cfg.get(CONF_OUTDOOR_TEMP)
        if configured:
            if configured.startswith("weather."):
                val = self._read_weather_temp(configured)
                if val is not None:
                    return val, configured
            else:
                val = self._get_float(configured)
                if val is not None:
                    return val, configured
                val = self._read_weather_temp(configured)
                if val is not None:
                    return val, configured

        val = self._read_weather_temp(DEFAULT_WEATHER_FALLBACK)
        if val is not None:
            return val, DEFAULT_WEATHER_FALLBACK

        for st in self.hass.states.async_all("weather"):
            val = self._read_weather_temp(st.entity_id)
            if val is not None:
                return val, st.entity_id

        return None, None

    def _get_indoor_temp(self, frost_info: dict[str, dict[str, Any]]) -> float | None:
        val = self._get_float(self.cfg.get(CONF_INDOOR_TEMP))
        if val is not None:
            return val
        room_vals = [
            info["temp"]
            for info in frost_info.values()
            if info.get("temp") is not None
        ]
        if room_vals:
            return round(sum(room_vals) / len(room_vals), 1)
        return None

    def _is_someone_home(self) -> bool | None:
        ent = self.cfg.get(CONF_PRESENCE_ENTITY)
        if not ent:
            return None
        state = self.hass.states.get(ent)
        if not state or state.state in ("unknown", "unavailable"):
            return None
        s = state.state.lower()
        if s in ("home", "on", "true"):
            return True
        if s in ("not_home", "away", "off", "false"):
            return False
        try:
            return int(float(s)) > 0
        except ValueError:
            return None

    def _is_climate_in_cooling(self, entity_id: str) -> bool:
        state = self.hass.states.get(entity_id)
        return state is not None and state.state in COOLING_MODES

    # ------------------------------------------------------------------
    # Offset & Dynamic Calibration
    # ------------------------------------------------------------------
    def _get_device_total_offset(self, entity_id: str) -> tuple[float, float, float]:
        """Returns (static_offset, dynamic_offset, total_offset)."""
        static_off = float(self.schedule.get_device_config(entity_id).get("temp_offset", 0.0) or 0.0)
        dyn_off = float(self._dynamic_offsets.get(entity_id, 0.0)) if self.cfg.get(CONF_DYNAMIC_AC_CALIBRATION) else 0.0
        return static_off, dyn_off, round((static_off + dyn_off) * 2) / 2

    def _to_device_setpoint(self, entity_id: str, room_target: float | None) -> float | None:
        if room_target is None:
            return None
        _, _, total_off = self._get_device_total_offset(entity_id)
        sp = round((room_target + total_off) * 2) / 2
        if entity_id in self.schedule.acs:
            sp = max(16.0, sp)
        return sp

    def _to_room_target(self, entity_id: str, device_setpoint: float | None) -> float | None:
        if device_setpoint is None:
            return None
        _, _, total_off = self._get_device_total_offset(entity_id)
        return round((device_setpoint - total_off) * 2) / 2

    def _update_dynamic_ac_calibration(
        self,
        acs: list[str],
        desired_room_targets: dict[str, float],
        frost_info: dict[str, dict[str, Any]],
        now: float,
    ) -> None:
        if not self.cfg.get(CONF_DYNAMIC_AC_CALIBRATION, False):
            self._dynamic_offsets.clear()
            return
        for ac in acs:
            st = self.hass.states.get(ac)
            if not st or st.state != "heat":
                continue
            room_temp = frost_info.get(ac, {}).get("temp")
            desired_room = desired_room_targets.get(ac)
            if room_temp is None or desired_room is None:
                continue
            last_t = self._dynamic_calib_ts.get(ac)
            if last_t is None:
                self._dynamic_calib_ts[ac] = now
                continue
            if (now - last_t) < 900.0:
                continue
            self._dynamic_calib_ts[ac] = now
            cur_dyn = self._dynamic_offsets.get(ac, 0.0)
            diff = room_temp - desired_room
            new_dyn = cur_dyn
            if diff > 0.6:
                new_dyn = max(-3.0, round((cur_dyn - 0.5) * 2) / 2)
            elif diff < -0.6:
                new_dyn = min(3.0, round((cur_dyn + 0.5) * 2) / 2)
            if new_dyn != cur_dyn:
                self._dynamic_offsets[ac] = new_dyn
                self._last_applied_key.pop(ac, None)
                self._log_decision("dynamic_calib_adjusted", {"entity": ac, "offset": new_dyn})

    # ------------------------------------------------------------------
    # Night / Quiet Fan Profile
    # ------------------------------------------------------------------
    def _update_buffer_trend(self, buffer_temp: float | None, now_mono: float, buffer_delta_t: float, away_delta_t: float) -> tuple[str, float]:
        """Continuously classifies buffer as rising / stagnating / cooling using a rolling ~15-min window."""
        if buffer_temp is None:
            self._buffer_trend = TREND_STAGNATING
            self._buffer_rate_c_per_h = 0.0
            return self._buffer_trend, self._buffer_rate_c_per_h

        self._buffer_history.append((now_mono, buffer_temp))
        # Prune samples older than 15 minutes
        while len(self._buffer_history) > 2 and (now_mono - self._buffer_history[0][0]) > 900.0:
            self._buffer_history.popleft()

        oldest_t, oldest_temp = self._buffer_history[0]
        dt_sec = now_mono - oldest_t
        if dt_sec < 120.0:
            if buffer_delta_t >= away_delta_t:
                self._buffer_trend = TREND_RISING
            return self._buffer_trend, self._buffer_rate_c_per_h

        delta_w = buffer_temp - oldest_temp
        rate = round(delta_w / (dt_sec / 3600.0), 2)
        self._buffer_rate_c_per_h = rate

        if (rate >= 1.0 and delta_w >= 0.2) or buffer_delta_t >= away_delta_t:
            self._buffer_trend = TREND_RISING
        elif rate <= -0.8 and delta_w <= -0.2:
            self._buffer_trend = TREND_COOLING
        else:
            self._buffer_trend = TREND_STAGNATING

        return self._buffer_trend, self._buffer_rate_c_per_h

    @staticmethod
    def _is_hour_in_window(hour: int, start_h: int, end_h: int) -> bool:
        if start_h == end_h:
            return True
        if start_h < end_h:
            return start_h <= hour < end_h
        return hour >= start_h or hour < end_h

    def _is_night_fan_window(self, now_local) -> bool:
        start_h = int(self.cfg.get(CONF_NIGHT_FAN_START_HOUR, DEFAULT_NIGHT_FAN_START_HOUR))
        end_h = int(self.cfg.get(CONF_NIGHT_FAN_END_HOUR, DEFAULT_NIGHT_FAN_END_HOUR))
        h = now_local.hour
        if start_h == end_h:
            return False
        if start_h < end_h:
            return start_h <= h < end_h
        return h >= start_h or h < end_h

    def _pick_supported_fan_mode(self, available: list[str], desired: str) -> str | None:
        if not available:
            return None
        lower_map = {str(m).lower(): str(m) for m in available}
        d_low = str(desired or "").lower()
        if d_low in lower_map:
            return lower_map[d_low]
        for syn in FAN_SYNONYMS.get(d_low, []):
            if syn in lower_map:
                return lower_map[syn]
        return None

    async def _apply_ac_fan_mode(self, ac: str, now_local) -> None:
        if not self.cfg.get(CONF_NIGHT_FAN_ENABLED, False):
            return
        st = self.hass.states.get(ac)
        if not st or st.state != "heat":
            return
        available = st.attributes.get("fan_modes")
        if not isinstance(available, list) or not available:
            return
        is_night = self._is_night_fan_window(now_local)
        desired = (
            self.cfg.get(CONF_NIGHT_FAN_MODE, DEFAULT_NIGHT_FAN_MODE)
            if is_night
            else self.cfg.get(CONF_DAY_FAN_MODE, DEFAULT_DAY_FAN_MODE)
        )
        matched = self._pick_supported_fan_mode(available, desired)
        if not matched:
            return
        cur_fan = st.attributes.get("fan_mode")
        if str(cur_fan).lower() == matched.lower():
            self._last_fan_mode[ac] = matched
            return
        if self._last_fan_mode.get(ac) == matched:
            return
        self._last_fan_mode[ac] = matched
        if self.dry_run:
            self._dry_run_actions.append(f"climate.set_fan_mode({ac} -> {matched})")
            return
        await self.hass.services.async_call(
            "climate", "set_fan_mode", {"entity_id": ac, "fan_mode": matched}
        )
        self._log_decision("fan_mode_set", {"entity": ac, "fan": matched})

    # ------------------------------------------------------------------
    # Actuators (all respect Dry-Run mode!)
    # ------------------------------------------------------------------
    async def _set_switch(self, entity_id: str | None, turn_on: bool) -> None:
        if not entity_id:
            return
        state = self.hass.states.get(entity_id)
        if not state:
            return
        is_on = state.state == "on"
        if turn_on and not is_on:
            if self.dry_run:
                self._dry_run_actions.append(f"turn_on({entity_id})")
                return
            await self.hass.services.async_call("homeassistant", "turn_on", {"entity_id": entity_id})
        elif not turn_on and is_on:
            if self.dry_run:
                self._dry_run_actions.append(f"turn_off({entity_id})")
                return
            await self.hass.services.async_call("homeassistant", "turn_off", {"entity_id": entity_id})

    def _is_circuit_entity_on(self, entity_id: str | None) -> bool | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unknown", "unavailable"):
            return None
        domain = entity_id.split(".", 1)[0]
        if domain in ("valve", "cover"):
            return state.state in ("open", "opening")
        if domain in ("number", "input_number"):
            try:
                min_v = float(state.attributes.get("min", 0.0))
                return float(state.state) > min_v
            except (TypeError, ValueError):
                return None
        if domain == "climate":
            return state.state != "off"
        return state.state == "on"

    async def _set_circuit_entity(self, entity_id: str | None, turn_on: bool) -> None:
        if not entity_id:
            return
        state = self.hass.states.get(entity_id)
        if not state:
            return
        domain = entity_id.split(".", 1)[0]
        cur_on = self._is_circuit_entity_on(entity_id)

        if domain == "valve":
            if turn_on and cur_on is not True:
                if self.dry_run:
                    self._dry_run_actions.append(f"valve.open({entity_id})")
                    return
                await self.hass.services.async_call("valve", "open_valve", {"entity_id": entity_id})
            elif not turn_on and cur_on is not False:
                if self.dry_run:
                    self._dry_run_actions.append(f"valve.close({entity_id})")
                    return
                await self.hass.services.async_call("valve", "close_valve", {"entity_id": entity_id})
        elif domain == "cover":
            if turn_on and cur_on is not True:
                if self.dry_run:
                    self._dry_run_actions.append(f"cover.open({entity_id})")
                    return
                await self.hass.services.async_call("cover", "open_cover", {"entity_id": entity_id})
            elif not turn_on and cur_on is not False:
                if self.dry_run:
                    self._dry_run_actions.append(f"cover.close({entity_id})")
                    return
                await self.hass.services.async_call("cover", "close_cover", {"entity_id": entity_id})
        elif domain in ("number", "input_number"):
            min_v = float(state.attributes.get("min", 0.0))
            max_v = float(state.attributes.get("max", 100.0))
            target_v = max_v if turn_on else min_v
            try:
                cur_v = float(state.state)
            except (TypeError, ValueError):
                cur_v = None
            if cur_v is None or abs(cur_v - target_v) >= 0.1:
                if self.dry_run:
                    self._dry_run_actions.append(f"{domain}.set_value({entity_id}={target_v})")
                    return
                await self.hass.services.async_call(
                    domain, "set_value", {"entity_id": entity_id, "value": target_v}
                )
        elif domain == "climate":
            desired = "heat" if turn_on else "off"
            if state.state != desired:
                if self.dry_run:
                    self._dry_run_actions.append(f"climate.set_hvac_mode({entity_id}={desired})")
                    return
                await self.hass.services.async_call(
                    "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": desired}
                )
        else:
            if turn_on and cur_on is not True:
                if self.dry_run:
                    self._dry_run_actions.append(f"turn_on({entity_id})")
                    return
                await self.hass.services.async_call("homeassistant", "turn_on", {"entity_id": entity_id})
            elif not turn_on and cur_on is not False:
                if self.dry_run:
                    self._dry_run_actions.append(f"turn_off({entity_id})")
                    return
                await self.hass.services.async_call("homeassistant", "turn_off", {"entity_id": entity_id})

    async def _apply_climate(
        self,
        entity_id: str,
        desired_mode: str,
        desired_temp: float | None,
        command_key: str,
        force: bool = False,
        respect_cooling: bool = True,
    ) -> bool:
        state = self.hass.states.get(entity_id)
        if not state:
            return False

        if respect_cooling and state.state in COOLING_MODES:
            return False

        prev_key = self._last_applied_key.get(entity_id)
        if not force and prev_key == command_key:
            return False

        if self.dry_run:
            t_str = f" {desired_temp}°C" if desired_temp is not None and desired_mode != "off" else ""
            self._dry_run_actions.append(f"{entity_id} -> {desired_mode}{t_str}")
            self._last_applied_key[entity_id] = command_key
            return desired_mode != "off" and state.state != desired_mode

        turned_on = False
        if desired_mode == "off":
            if state.state != "off":
                await self.hass.services.async_call(
                    "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": "off"}
                )
        else:
            if state.state != desired_mode:
                await self.hass.services.async_call(
                    "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": desired_mode}
                )
                turned_on = True
            if desired_temp is not None:
                cur_temp = state.attributes.get("temperature")
                if cur_temp is None or abs(float(cur_temp) - desired_temp) >= 0.1:
                    await self.hass.services.async_call(
                        "climate",
                        "set_temperature",
                        {"entity_id": entity_id, "temperature": desired_temp},
                    )

        self._last_applied_key[entity_id] = command_key
        self._last_commanded[entity_id] = {
            "mode": desired_mode,
            "temp": desired_temp if desired_mode != "off" else None,
            "ts": time.monotonic(),
        }
        return turned_on

    async def _sync_wall_thermostat(self, wall_id: str, target_temp: float | None, mode: str) -> None:
        """Keeps a physical ZB/wall thermostat display aligned with the room's current target."""
        if target_temp is None or self.dry_run:
            return
        st = self.hass.states.get(wall_id)
        if not st or st.state in ("unknown", "unavailable"):
            return
        last_sync = self._last_wall_synced.get(wall_id)
        if last_sync and abs((last_sync.get("temp") or 0.0) - target_temp) < 0.1 and last_sync.get("mode") == mode:
            return
        cur_t = st.attributes.get("temperature")
        if cur_t is None or abs(float(cur_t) - target_temp) >= 0.1:
            await self.hass.services.async_call(
                "climate", "set_temperature", {"entity_id": wall_id, "temperature": target_temp}
            )
        self._last_wall_synced[wall_id] = {
            "mode": st.state,
            "temp": target_temp,
            "ts": time.monotonic(),
        }

    # ------------------------------------------------------------------
    # Manual Override Detection (Device + Room + Physical ZB Wall Thermostats)
    # ------------------------------------------------------------------
    def _get_effective_override(self, entity_id: str, now_ts: float) -> tuple[dict[str, Any] | None, str | None]:
        """Returns (override_dict, room_id_if_room_override)."""
        room = self.schedule.get_room_for_device(entity_id)
        if room:
            rov = self._room_overrides.get(room["id"])
            if rov:
                if now_ts >= rov["until"]:
                    self._room_overrides.pop(room["id"], None)
                    for d in room.get("devices", []):
                        self._last_applied_key.pop(d, None)
                else:
                    return rov, room["id"]
        ov = self._manual_overrides.get(entity_id)
        if ov:
            if now_ts >= ov["until"]:
                self._manual_overrides.pop(entity_id, None)
                self._last_applied_key.pop(entity_id, None)
                return None, None
            return ov, None
        return None, None

    def _detect_manual_overrides(
        self,
        all_devices: list[str],
        acs: list[str],
        ac_away_target: float,
        now: float,
        now_ts: float,
        override_sec: float,
    ) -> None:
        """Detects manual edits on physical wall thermostats OR any heating thermostat."""
        # Expire elapsed overrides
        for dev_id in list(self._manual_overrides.keys()):
            if now_ts >= self._manual_overrides[dev_id]["until"]:
                self._manual_overrides.pop(dev_id, None)
                self._last_applied_key.pop(dev_id, None)
        for rid in list(self._room_overrides.keys()):
            if now_ts >= self._room_overrides[rid]["until"]:
                room = self.schedule.get_room(rid)
                self._room_overrides.pop(rid, None)
                if room:
                    for d in room.get("devices", []):
                        self._last_applied_key.pop(d, None)

        if override_sec <= 0:
            self._manual_overrides.clear()
            self._room_overrides.clear()
            return

        # 1) Check physical/logical wall thermostats assigned to rooms (e.g. ZB thermostats)
        for room in self.schedule.get_rooms():
            rid = room["id"]
            for wt_id in room.get("wall_thermostats", []):
                st = self.hass.states.get(wt_id)
                if not st or st.state in ("unknown", "unavailable"):
                    continue
                raw_t = st.attributes.get("temperature")
                try:
                    cur_temp = float(raw_t) if raw_t is not None else None
                except (TypeError, ValueError):
                    cur_temp = None
                cur_mode = st.state

                last_w = self._last_wall_synced.get(wt_id)
                if last_w is None:
                    # Initialize baseline without firing false override on first cycle
                    self._last_wall_synced[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                    continue
                if (now - last_w["ts"]) < 15.0:
                    continue

                temp_changed = (
                    cur_temp is not None
                    and last_w.get("temp") is not None
                    and abs(cur_temp - last_w["temp"]) >= 0.4
                )
                mode_changed = cur_mode in ("heat", "off") and cur_mode != last_w.get("mode")

                if temp_changed or mode_changed:
                    eff_mode = "off" if cur_mode == "off" else "heat"
                    self._room_overrides[rid] = {
                        "until": now_ts + override_sec,
                        "mode": eff_mode,
                        "temp": cur_temp,
                        "set_at": now_ts,
                        "source": wt_id,
                    }
                    for d in room.get("devices", []):
                        self._manual_overrides.pop(d, None)
                        self._last_applied_key.pop(d, None)
                    self._last_wall_synced[wt_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                    self._log_decision("room_override_set", {
                        "room": room["name"],
                        "temp": f"{cur_temp}°C" if cur_temp is not None else eff_mode,
                        "min": int(round(override_sec / 60)),
                    })
                    if self._away_active and eff_mode == "heat" and cur_temp is not None and cur_temp > (ac_away_target + 0.5):
                        self.clear_away_for_today()

        # 2) Check heating devices themselves (fancoils / ACs / generic thermostats)
        for dev_id in all_devices:
            st = self.hass.states.get(dev_id)
            if not st or st.state in ("unknown", "unavailable"):
                continue
            if st.state in COOLING_MODES:
                continue
            if self._buffer_overheat or self._frost_active.get(dev_id) or self._window_paused.get(dev_id):
                continue

            last_cmd = self._last_commanded.get(dev_id)
            if not last_cmd or (now - last_cmd["ts"]) < 15.0:
                continue

            cur_mode = st.state
            raw_t = st.attributes.get("temperature")
            try:
                cur_temp = float(raw_t) if raw_t is not None else None
            except (TypeError, ValueError):
                cur_temp = None

            mode_changed = cur_mode != last_cmd["mode"]
            temp_changed = (
                cur_mode == "heat"
                and last_cmd["mode"] == "heat"
                and cur_temp is not None
                and last_cmd["temp"] is not None
                and abs(cur_temp - last_cmd["temp"]) >= 0.4
            )

            if mode_changed or temp_changed:
                room = self.schedule.get_room_for_device(dev_id)
                room_temp_target = self._to_room_target(dev_id, cur_temp) if cur_temp is not None else None
                if room:
                    self._room_overrides[room["id"]] = {
                        "until": now_ts + override_sec,
                        "mode": cur_mode,
                        "temp": room_temp_target,
                        "set_at": now_ts,
                        "source": dev_id,
                    }
                    for d in room.get("devices", []):
                        self._manual_overrides.pop(d, None)
                        self._last_applied_key.pop(d, None)
                    self._log_decision("room_override_set", {
                        "room": room["name"],
                        "temp": f"{room_temp_target}°C" if room_temp_target is not None else cur_mode,
                        "min": int(round(override_sec / 60)),
                    })
                else:
                    self._manual_overrides[dev_id] = {
                        "until": now_ts + override_sec,
                        "mode": cur_mode,
                        "temp": room_temp_target,
                        "set_at": now_ts,
                        "source": dev_id,
                    }
                    self._log_decision("device_override_set", {
                        "entity": dev_id,
                        "temp": f"{room_temp_target}°C" if room_temp_target is not None else cur_mode,
                        "min": int(round(override_sec / 60)),
                    })

                self._last_commanded[dev_id] = {"mode": cur_mode, "temp": cur_temp, "ts": now}
                if (
                    self._away_active
                    and dev_id in acs
                    and cur_mode == "heat"
                    and cur_temp is not None
                    and cur_temp > (ac_away_target + 0.5)
                ):
                    self.clear_away_for_today()

    # ------------------------------------------------------------------
    # Window & Frost Updates
    # ------------------------------------------------------------------
    def _update_window_states(
        self,
        all_devices: list[str],
        now: float,
        open_delay_sec: float,
        close_delay_sec: float,
    ) -> None:
        for dev_id in all_devices:
            dcfg = self.schedule.get_device_config(dev_id)
            window_sensors = dcfg.get("window_sensors", [])
            if not window_sensors and dcfg.get("window_sensor"):
                window_sensors = [dcfg["window_sensor"]]
            if not window_sensors:
                self._window_open_since.pop(dev_id, None)
                self._window_closed_since.pop(dev_id, None)
                self._window_paused[dev_id] = False
                continue

            is_open = any(
                (st := self.hass.states.get(entity_id)) is not None and st.state == "on"
                for entity_id in window_sensors
            )

            was_paused = self._window_paused.get(dev_id, False)
            if is_open:
                self._window_closed_since.pop(dev_id, None)
                if not was_paused:
                    if open_delay_sec <= 0:
                        self._window_paused[dev_id] = True
                        self._window_open_since.pop(dev_id, None)
                        self._log_decision("window_paused", {"entity": dev_id}, level="warn")
                    else:
                        if dev_id not in self._window_open_since:
                            self._window_open_since[dev_id] = now
                        if (now - self._window_open_since[dev_id]) >= open_delay_sec:
                            self._window_paused[dev_id] = True
                            self._window_open_since.pop(dev_id, None)
                            self._log_decision("window_paused", {"entity": dev_id}, level="warn")
            else:
                self._window_open_since.pop(dev_id, None)
                if was_paused:
                    if close_delay_sec <= 0:
                        self._window_paused[dev_id] = False
                        self._window_closed_since.pop(dev_id, None)
                        self._log_decision("window_resumed", {"entity": dev_id})
                    else:
                        if dev_id not in self._window_closed_since:
                            self._window_closed_since[dev_id] = now
                        if (now - self._window_closed_since[dev_id]) >= close_delay_sec:
                            self._window_paused[dev_id] = False
                            self._window_closed_since.pop(dev_id, None)
                            self._log_decision("window_resumed", {"entity": dev_id})
                else:
                    self._window_closed_since.pop(dev_id, None)
                    self._window_paused[dev_id] = False

    def _update_frost_states(self, all_devices: list[str], frost_temp: float) -> dict[str, dict[str, Any]]:
        info: dict[str, dict[str, Any]] = {}
        for dev_id in all_devices:
            sensor_id = self.schedule.get_effective_room_temp_sensor(dev_id)
            temp = self._get_float(sensor_id)
            was_frost = self._frost_active.get(dev_id, False)

            if temp is None:
                self._frost_active[dev_id] = False
                info[dev_id] = {"sensor": sensor_id, "temp": None, "frost": False, "fault": bool(sensor_id)}
                continue

            if not was_frost and temp < frost_temp:
                self._frost_active[dev_id] = True
                self._log_decision("frost_triggered", {"entity": dev_id, "temp": temp}, level="error")
            elif was_frost and temp >= (frost_temp + 0.8):
                self._frost_active[dev_id] = False
            else:
                self._frost_active[dev_id] = was_frost

            info[dev_id] = {
                "sensor": sensor_id,
                "temp": temp,
                "frost": self._frost_active[dev_id],
                "fault": False,
            }
        return info

    def _detect_manual_away_override(self, acs: list[str], away_target: float, now: float) -> bool:
        if not self._away_active or self._away_applied_at is None:
            return False
        if (now - self._away_applied_at) < 60:
            return False
        for ac in acs:
            st = self.hass.states.get(ac)
            if not st or st.state != "heat":
                continue
            temp = st.attributes.get("temperature")
            if temp is not None and float(temp) > (away_target + 0.5):
                return True
        return False

    def _can_ac_change_state(self, ac: str, want_on: bool, now: float, min_run_sec: float, min_off_sec: float) -> bool:
        st = self.hass.states.get(ac)
        is_on = st is not None and st.state == "heat"
        if want_on == is_on:
            return True
        if want_on and not is_on:
            last_off = self._ac_last_off_ts.get(ac)
            if last_off is not None and (now - last_off) < min_off_sec:
                return False
            return True
        if not want_on and is_on:
            last_on = self._ac_last_on_ts.get(ac)
            if last_on is not None and (now - last_on) < min_run_sec:
                return False
            return True
        return True

    def _compute_pv_stage_capacity(
        self,
        ordered_candidate_acs: list[str],
        pv_watts: float,
        load_watts: float,
        coverage_pct: float,
        ac_unit_watts: float,
    ) -> tuple[int, float]:
        if not ordered_candidate_acs or pv_watts < 250.0:
            cur_pct = round((pv_watts / load_watts) * 100.0, 1) if load_watts > 10 else 0.0
            return 0, cur_pct

        running_set = {
            ac for ac in ordered_candidate_acs
            if (st := self.hass.states.get(ac)) is not None and st.state == "heat"
        }
        cur_pct = round((pv_watts / load_watts) * 100.0, 1) if load_watts > 10 else 0.0

        base_load = max(0.0, load_watts - (len(running_set) * ac_unit_watts))
        ratio_req = coverage_pct / 100.0
        ratio_hold = max(0.35, (coverage_pct - 5.0) / 100.0)

        supported = 0
        for count in range(1, len(ordered_candidate_acs) + 1):
            expected_load = base_load + (count * ac_unit_watts)
            req = ratio_hold if count <= len(running_set) else ratio_req
            if expected_load > 0 and (pv_watts / expected_load) >= req:
                supported = count
            else:
                break

        return supported, cur_pct

    # ------------------------------------------------------------------
    # Main 30s Update Cycle
    # ------------------------------------------------------------------
    async def _async_update_data(self) -> dict[str, Any]:
        now = time.monotonic()
        now_ts = time.time()
        now_local = dt_util.now()
        today_str = now_local.date().isoformat()
        self._dry_run_actions = []

        subs = infer_subsystems(self.cfg)
        self.subsystems = subs

        has_buffer = subs[CONF_HAS_BUFFER]
        has_fancoils = subs[CONF_HAS_FANCOILS]
        has_acs = subs[CONF_HAS_ACS]
        has_pv = subs[CONF_HAS_PV]
        has_battery = subs[CONF_HAS_BATTERY]

        fancoils: list[str] = list(self.cfg.get(CONF_FANCOILS, [])) if has_fancoils else []
        acs: list[str] = self.schedule.get_ordered_acs() if has_acs else []
        all_devices = fancoils + acs

        # Ensure startup snapshot & legacy automation takeover when active
        if self.automation_enabled:
            if self._startup_snapshot is None and not self.dry_run:
                self._capture_startup_snapshot()
            await self._async_takeover_legacy_automations()

        buffer_entity = self.cfg.get(CONF_BUFFER_TEMP) if has_buffer else None
        return_entity = self.cfg.get(CONF_RETURN_TEMP) if (has_buffer or has_fancoils) else None
        pump_id: str | None = self.cfg.get(CONF_PUMP_SWITCH) if (has_buffer or has_fancoils) else None
        pv_entity = self.cfg.get(CONF_PV_POWER) if has_pv else None
        load_entity = self.cfg.get(CONF_LOAD_POWER) if has_pv else None
        soc_entity = self.cfg.get(CONF_BATTERY_SOC) if has_battery else None

        buffer_temp = self._get_float(buffer_entity)
        return_temp = self._get_float(return_entity)
        outdoor_temp, outdoor_temp_source = self._get_outdoor_temp()
        pv_watts = (self._get_float(pv_entity) or 0.0) if pv_entity else 0.0
        load_watts = (self._get_float(load_entity) or 0.0) if load_entity else 0.0
        soc = (self._get_float(soc_entity) or 0.0) if soc_entity else 0.0

        frost_temp = max(16.0, float(self.cfg.get(CONF_FROST_TEMP, DEFAULT_FROST_TEMP)))
        window_open_delay = min(600.0, max(0.0, float(self.cfg.get(CONF_WINDOW_DELAY_SEC, DEFAULT_WINDOW_OPEN_DELAY_SEC))))
        window_close_delay = min(600.0, max(0.0, float(self.cfg.get(CONF_WINDOW_CLOSE_DELAY_SEC, DEFAULT_WINDOW_CLOSE_DELAY_SEC))))
        manual_override_sec = max(0.0, float(self.cfg.get(CONF_MANUAL_OVERRIDE_MIN, DEFAULT_MANUAL_OVERRIDE_MIN)) * 60.0)
        summer_cutoff = float(self.cfg.get(CONF_SUMMER_CUTOFF, DEFAULT_SUMMER_CUTOFF))
        ac_away_target = float(self.cfg.get(CONF_AC_AWAY_TARGET, DEFAULT_AC_AWAY_TARGET))

        slots = {dev: self.schedule.resolve_device_slot(dev, now_local) for dev in all_devices}
        frost_info = self._update_frost_states(all_devices, frost_temp)
        indoor_temp = self._get_indoor_temp(frost_info)
        self._update_window_states(all_devices, now, window_open_delay, window_close_delay)

        # Passive self-learning Schedule Recorder (runs even when paused or dry-run)
        if await self.learner.async_record_tick(
            now_local, now_ts, all_devices, self._window_paused, self._to_room_target
        ):
            self._log_decision("learning_completed", {"samples": self.learner.state.get("total_samples", 0)})

        # Detect manual edits on wall thermostats & heating devices
        self._detect_manual_overrides(all_devices, acs, ac_away_target, now, now_ts, manual_override_sec)

        cycle_week, cycle_day = self.schedule.get_cycle_position(now_local.date())
        active_special = self.schedule.get_active_special(now_local)
        boost_active = self.is_boost_active(now_ts) and self.automation_enabled
        boost_dual_source = bool(self.cfg.get(CONF_BOOST_DUAL_SOURCE, DEFAULT_BOOST_DUAL_SOURCE))

        if pump_id:
            pump_state = self.hass.states.get(pump_id)
            pump_currently_on = pump_state is not None and pump_state.state == "on"
            if pump_currently_on:
                self._last_pump_run_ts = now_ts
        else:
            pump_currently_on = True

        any_fc_frost = any(frost_info[fc]["frost"] for fc in fancoils)

        # Sensor fault ONLY when a configured buffer sensor is unavailable
        buffer_fault = bool(buffer_entity) and buffer_temp is None
        return_fault = bool(return_entity) and return_temp is None
        if buffer_fault or (bool(buffer_entity) and return_fault):
            _LOGGER.warning("Configured buffer or return temperature sensor unavailable; holding last safe state.")
            self.current_mode = MODE_SENSOR_FAULT
            self._log_decision("sensor_fault", level="error")
            return self._build_status(
                slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
                pv_watts, load_watts, soc, 0.0, 0.0, bool(pump_id and pump_currently_on), False,
                cycle_week, cycle_day, active_special, sensor_fault=True,
                outdoor_temp_source=outdoor_temp_source, circuits_live=[],
                room_active_targets={}, room_active_sources={}, now_ts=now_ts,
            )

        if outdoor_temp is not None:
            if not self._summer_standby and outdoor_temp >= summer_cutoff:
                self._summer_standby = True
            elif self._summer_standby and outdoor_temp <= (summer_cutoff - 1.5):
                self._summer_standby = False

        # Pump anti-seize
        antiseize_enabled = bool(self.cfg.get(CONF_PUMP_ANTISEIZE, True)) and bool(pump_id)
        if self._antiseize_started_at is not None:
            if (now - self._antiseize_started_at) >= 120:
                self._antiseize_started_at = None
                await self._set_switch(pump_id, False)
                pump_currently_on = False
            else:
                await self._set_switch(pump_id, True)
                pump_currently_on = True
        elif (
            antiseize_enabled
            and not pump_currently_on
            and (now_ts - self._last_pump_run_ts) >= (7 * 86400)
            and now_local.hour == 12
        ):
            _LOGGER.info("Starting weekly 2-minute pump anti-seize exercise.")
            self._antiseize_started_at = now
            await self._set_switch(pump_id, True)
            pump_currently_on = True

        buf_min = float(self.cfg.get(CONF_BUFFER_MIN, DEFAULT_BUFFER_MIN))
        buf_max_safety = float(self.cfg.get(CONF_BUFFER_MAX_SAFETY, DEFAULT_BUFFER_MAX_SAFETY))
        ret_min = float(self.cfg.get(CONF_RETURN_MIN, DEFAULT_RETURN_MIN))
        pump_auto_shutoff = bool(self.cfg.get(CONF_PUMP_AUTO_SHUTOFF, DEFAULT_PUMP_AUTO_SHUTOFF))

        pv_cov_pct = float(self.cfg.get(CONF_PV_COVERAGE_PCT, DEFAULT_PV_COVERAGE_PCT))
        ac_unit_watts = float(self.cfg.get(CONF_AC_UNIT_WATTS, DEFAULT_AC_UNIT_WATTS))
        pv_start_delay = float(self.cfg.get(CONF_PV_START_DELAY, DEFAULT_PV_START_DELAY))
        pv_stop_delay = float(self.cfg.get(CONF_PV_STOP_DELAY, DEFAULT_PV_STOP_DELAY))
        ac_stagger_sec = float(self.cfg.get(CONF_AC_STAGGER_SEC, DEFAULT_AC_STAGGER_SEC))
        soc_start = float(self.cfg.get(CONF_SOC_START, DEFAULT_SOC_START))
        soc_stop = float(self.cfg.get(CONF_SOC_STOP, DEFAULT_SOC_STOP))
        solar_pauses_fancoil = bool(self.cfg.get(CONF_SOLAR_PAUSES_FANCOIL, True))
        solar_min_out_enabled = bool(
            self.cfg.get(CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED, DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED)
        )
        solar_min_out_temp = float(
            self.cfg.get(CONF_SOLAR_PAUSE_MIN_OUTDOOR_TEMP, DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_TEMP)
        )
        if solar_pauses_fancoil and solar_min_out_enabled and outdoor_temp is not None:
            if not self._solar_pause_blocked_by_cold and outdoor_temp < solar_min_out_temp:
                self._solar_pause_blocked_by_cold = True
                self._log_decision("solar_pause_blocked_cold", {
                    "outdoor": outdoor_temp,
                    "limit": solar_min_out_temp,
                })
            elif self._solar_pause_blocked_by_cold and outdoor_temp >= (solar_min_out_temp + 1.0):
                self._solar_pause_blocked_by_cold = False
        else:
            self._solar_pause_blocked_by_cold = False

        effective_solar_pauses_fancoil = solar_pauses_fancoil and (not self._solar_pause_blocked_by_cold)
        normal_heating_allowed = (
            self.control_mode != CONTROL_MODE_PAUSED and not self._summer_standby
        )

        outdoor_bivalent = float(self.cfg.get(CONF_OUTDOOR_BIVALENT, DEFAULT_OUTDOOR_BIVALENT))
        indoor_min_temp = float(self.cfg.get(CONF_INDOOR_MIN_TEMP, DEFAULT_INDOOR_MIN_TEMP))
        away_start_hour = int(self.cfg.get(CONF_AWAY_START_HOUR, DEFAULT_AWAY_START_HOUR))
        away_delta_t = float(self.cfg.get(CONF_AWAY_BUFFER_DELTA, DEFAULT_AWAY_BUFFER_DELTA))
        away_only_below_biv = bool(self.cfg.get(CONF_AWAY_ONLY_BELOW_BIVALENT, False))

        min_run_sec = float(self.cfg.get(CONF_AC_MIN_RUN_MIN, DEFAULT_AC_MIN_RUN_MIN)) * 60.0
        min_off_sec = float(self.cfg.get(CONF_AC_MIN_OFF_MIN, DEFAULT_AC_MIN_OFF_MIN)) * 60.0

        # 0/A. Buffer overheat protection
        if buffer_temp is not None:
            if not self._buffer_overheat and buffer_temp >= buf_max_safety:
                self._buffer_overheat = True
                self._log_decision("buffer_overheat", {"temp": buffer_temp}, level="error")
            elif self._buffer_overheat and buffer_temp <= (buf_max_safety - 4.0):
                self._buffer_overheat = False
        else:
            self._buffer_overheat = False

        # 1. Battery discharge hysteresis
        if has_battery and soc_entity:
            if soc >= soc_start:
                self._battery_can_discharge = True
            elif soc <= soc_stop:
                self._battery_can_discharge = False
        else:
            self._battery_can_discharge = False

        scheduled_acs = [
            ac for ac in acs
            if (
                slots[ac]["on"]
                or ((ov := self._get_effective_override(ac, now_ts)[0]) is not None and ov["mode"] == "heat")
            )
            and not self._is_climate_in_cooling(ac)
            and not self._window_paused.get(ac, False)
        ]

        # 2. Direct PV staged mode
        if has_pv and pv_entity and has_acs and acs:
            supported_ac_count, current_pv_pct = self._compute_pv_stage_capacity(
                scheduled_acs, pv_watts, load_watts, pv_cov_pct, ac_unit_watts
            )
        else:
            supported_ac_count, current_pv_pct = 0, 0.0

        if not (has_pv and pv_entity and has_acs) or self.control_mode != CONTROL_MODE_AUTO or not normal_heating_allowed:
            self._pure_pv_active = False
            self._pure_pv_stage = 0
            self._pv_on_since = None
            self._pv_off_since = None
        elif not self._pure_pv_active:
            if supported_ac_count > 0:
                if self._pv_on_since is None:
                    self._pv_on_since = now
                elif (now - self._pv_on_since) >= pv_start_delay:
                    self._pure_pv_active = True
                    self._pure_pv_stage = supported_ac_count
                    self._pv_off_since = None
                    self._log_decision("pv_stage_on", {"stage": supported_ac_count})
            else:
                self._pv_on_since = None
        else:
            if supported_ac_count > 0:
                self._pv_off_since = None
                if supported_ac_count != self._pure_pv_stage:
                    self._pure_pv_stage = supported_ac_count
                    self._log_decision("pv_stage_on", {"stage": supported_ac_count})
            else:
                if self._pv_off_since is None:
                    self._pv_off_since = now
                elif (now - self._pv_off_since) >= pv_stop_delay:
                    self._pure_pv_active = False
                    self._pure_pv_stage = 0
                    self._pv_on_since = None
                    self._log_decision("pv_stage_off")

        # 3. Auto-Away
        any_vacation = any(slots[d]["is_vacation"] for d in all_devices)
        fancoil_was_running = (
            bool(fancoils)
            and pump_currently_on
            and (return_temp is None or return_temp >= ret_min or self._buffer_overheat)
            and (buffer_temp is None or buffer_temp >= buf_min or self._buffer_overheat)
        )
        buffer_delta_t = 0.0
        someone_home = self._is_someone_home()
        is_mild_outside = (outdoor_temp is None) or (outdoor_temp >= outdoor_bivalent)

        if fancoil_was_running and buffer_temp is not None:
            self._buffer_min_since_stop = None
            if self._away_active or now_local.hour >= away_start_hour:
                self.clear_away_for_today()
        else:
            if buffer_temp is not None:
                if self._buffer_min_since_stop is None:
                    self._buffer_min_since_stop = buffer_temp
                elif buffer_temp < self._buffer_min_since_stop:
                    self._buffer_min_since_stop = buffer_temp
                buffer_delta_t = round(buffer_temp - self._buffer_min_since_stop, 2)

            if buffer_temp is not None and buffer_delta_t >= away_delta_t:
                self.clear_away_for_today()
            elif self._detect_manual_away_override(acs, ac_away_target, now):
                self.clear_away_for_today()
            elif someone_home is True:
                if self._away_active:
                    self._away_active = False
                    self._away_applied_at = None
            elif (
                self.auto_away_enabled
                and has_acs
                and not boost_active
                and (buffer_temp is not None or someone_home is False)
                and not self._away_active
                and not self._pure_pv_active
                and not any_vacation
                and now_local.hour >= away_start_hour
                and self._away_suppressed_date != today_str
                and (not away_only_below_biv or not is_mild_outside)
            ):
                self._away_active = True
                self._away_applied_at = now
                self._log_decision("auto_away_on")

        if not self.auto_away_enabled and self._away_active:
            self._away_active = False
            self._away_applied_at = None

        # Update continuous rolling buffer trend (rising / stagnating / cooling)
        buffer_trend, buffer_rate_c_per_h = self._update_buffer_trend(buffer_temp, now, buffer_delta_t, away_delta_t)

        # 4. Battery discharge heating
        self._battery_heating_active = (
            has_battery
            and bool(soc_entity)
            and has_acs
            and normal_heating_allowed
            and not boost_active
            and self.control_mode == CONTROL_MODE_AUTO
            and (not self._pure_pv_active)
            and self._battery_can_discharge
            and (soc > soc_stop)
            and (not self._away_active)
            and (not any_vacation)
            and (not self._buffer_overheat)
            and (len(scheduled_acs) > 0)
        )

        solar_priority_active = (
            normal_heating_allowed
            and not boost_active
            and self.control_mode == CONTROL_MODE_AUTO
            and (self._pure_pv_active or self._battery_heating_active)
            and (not self._buffer_overheat)
        )

        # 4/B. Smart Fire-Lighting Reminder (PV/battery mute + active hours + dying fire in mild weather + trend)
        fire_rem_enabled = bool(self.cfg.get(CONF_FIRE_REMINDER_ENABLED, True)) and has_buffer
        fire_rem_temp = float(self.cfg.get(CONF_FIRE_REMINDER_BUFFER_TEMP, DEFAULT_FIRE_REMINDER_BUFFER_TEMP))
        fire_rem_start_h = int(self.cfg.get(CONF_FIRE_REMINDER_START_HOUR, DEFAULT_FIRE_REMINDER_START_HOUR))
        fire_rem_end_h = int(self.cfg.get(CONF_FIRE_REMINDER_END_HOUR, DEFAULT_FIRE_REMINDER_END_HOUR))
        fire_rem_mute_solar = bool(self.cfg.get(CONF_FIRE_REMINDER_MUTE_SOLAR, DEFAULT_FIRE_REMINDER_MUTE_SOLAR))
        fire_rem_dying_fire = bool(self.cfg.get(CONF_FIRE_REMINDER_DYING_FIRE, DEFAULT_FIRE_REMINDER_DYING_FIRE))

        if buffer_temp is not None:
            if buffer_temp >= (fire_rem_temp + 10.0):
                self._buffer_was_warm_recently = True
            elif buffer_temp < (buf_min - 5.0):
                self._buffer_was_warm_recently = False

        in_fire_rem_window = self._is_hour_in_window(now_local.hour, fire_rem_start_h, fire_rem_end_h)
        buffer_has_usable_heat = (buffer_temp is None) or (buffer_temp >= buf_min)
        muted_by_solar = fire_rem_mute_solar and solar_priority_active and (
            effective_solar_pauses_fancoil or not buffer_has_usable_heat
        )

        if fire_rem_enabled and buffer_temp is not None:
            if buffer_temp >= (fire_rem_temp + 5.0) or buffer_trend == TREND_RISING or muted_by_solar:
                self._fire_reminder_active = False
            else:
                cold_outside = outdoor_temp is not None and outdoor_temp < outdoor_bivalent
                dying_fire_condition = (
                    fire_rem_dying_fire
                    and self._buffer_was_warm_recently
                    and buffer_trend == TREND_COOLING
                )
                if (
                    normal_heating_allowed
                    and in_fire_rem_window
                    and not self._away_active
                    and not any_vacation
                    and buffer_temp < fire_rem_temp
                    and buffer_delta_t < away_delta_t
                    and (cold_outside or dying_fire_condition)
                ):
                    self._fire_reminder_active = True
                    if (now_ts - self._fire_reminder_sent_ts) >= (6 * 3600):
                        self._fire_reminder_sent_ts = now_ts
                        reason_tag = "dying_fire" if (dying_fire_condition and not cold_outside) else "cold_weather"
                        self._log_decision("fire_reminder", {
                            "buffer": buffer_temp,
                            "outdoor": outdoor_temp if outdoor_temp is not None else "—",
                        }, level="warn")
                        if not self.dry_run and hasattr(self.hass, "bus"):
                            self.hass.bus.async_fire(EVENT_FIRE_REMINDER, {
                                "buffer_temp": buffer_temp,
                                "outdoor_temp": outdoor_temp,
                                "indoor_temp": indoor_temp,
                                "buffer_trend": buffer_trend,
                                "reason": reason_tag,
                            })
        else:
            self._fire_reminder_active = False

        # 5. Buffer + Optional Pump Control + Multiple Heating Circuits + Fancoils
        pause_fancoil_for_solar = solar_priority_active and effective_solar_pauses_fancoil and (not any_fc_frost)
        circuits = self.schedule.get_circuits() if (has_fancoils or has_buffer) else []
        enabled_circuits = [c for c in circuits if c.get("enabled")]

        buffer_ready = (buffer_temp is None) or self._buffer_overheat or (
            buffer_temp >= (buf_min if pump_currently_on else (buf_min + 1.5))
        )

        # Evaluate per-circuit demand
        circuit_demands: dict[str, bool] = {}
        circuit_returns: dict[str, float | None] = {}
        for circ in enabled_circuits:
            cid = circ["id"]
            c_ret_sensor = circ.get("return_temp_sensor")
            c_ret = self._get_float(c_ret_sensor) if c_ret_sensor else return_temp
            circuit_returns[cid] = c_ret
            c_devs = [d for d in circ.get("devices", []) if d in slots]
            if self._buffer_overheat:
                demand = True
            elif any(frost_info.get(d, {}).get("frost") for d in c_devs):
                demand = buffer_ready
            elif not normal_heating_allowed or pause_fancoil_for_solar or not buffer_ready:
                demand = False
            elif c_devs:
                demand = False
                for d in c_devs:
                    if self._window_paused.get(d, False):
                        continue
                    ov, _ = self._get_effective_override(d, now_ts)
                    if ov is not None:
                        if ov["mode"] == "heat":
                            demand = True
                            break
                    elif slots[d]["on"] or boost_active:
                        demand = True
                        break
            else:
                demand = True
            circuit_demands[cid] = demand

        # Central pump switching (optional auto-shutoff)
        pump_running = pump_currently_on
        if pump_id and self._antiseize_started_at is None:
            any_circuit_or_fc_demand = (
                any(circuit_demands.values())
                if enabled_circuits
                else (
                    any_fc_frost
                    or (
                        normal_heating_allowed
                        and not pause_fancoil_for_solar
                        and (
                            not fancoils
                            or any(
                                (not self._window_paused.get(fc, False))
                                and (
                                    ((ov := self._get_effective_override(fc, now_ts)[0]) is not None and ov["mode"] == "heat")
                                    or (ov is None and (slots[fc]["on"] or boost_active))
                                )
                                for fc in fancoils
                            )
                        )
                    )
                )
            )

            if self._buffer_overheat:
                await self._set_switch(pump_id, True)
                pump_running = True
            elif buffer_temp is not None and buffer_temp < buf_min:
                if pump_auto_shutoff:
                    await self._set_switch(pump_id, False)
                    pump_running = False
            elif not normal_heating_allowed and not any_fc_frost:
                # Paused or summer standby: leave pump untouched unless overheat/frost requires it
                pass
            elif pause_fancoil_for_solar or (enabled_circuits and not any_circuit_or_fc_demand):
                if pump_auto_shutoff:
                    await self._set_switch(pump_id, False)
                    pump_running = False
            elif (buffer_temp is None or buffer_temp >= (buf_min + 1.5)) and any_circuit_or_fc_demand:
                await self._set_switch(pump_id, True)
                pump_running = True

        # Actuate individual heating circuits
        circuits_live: list[dict[str, Any]] = []
        for circ in circuits:
            cid = circ["id"]
            ctrl = circ.get("control_entity")
            is_enabled = bool(circ.get("enabled", True))
            demanding = circuit_demands.get(cid, False) if is_enabled else False
            c_ret = circuit_returns.get(cid, return_temp)

            if is_enabled and ctrl and (normal_heating_allowed or self._buffer_overheat or any_fc_frost):
                if demanding:
                    await self._set_circuit_entity(ctrl, True)
                elif circ.get("auto_shutoff", True):
                    await self._set_circuit_entity(ctrl, False)

            ctrl_state = self._is_circuit_entity_on(ctrl) if ctrl else None
            circuits_live.append({
                "id": cid,
                "name": circ["name"],
                "enabled": is_enabled,
                "control_entity": ctrl,
                "auto_shutoff": bool(circ.get("auto_shutoff", True)),
                "demanding": demanding,
                "active": ctrl_state if ctrl_state is not None else demanding,
                "return_temp": c_ret,
                "devices": list(circ.get("devices", [])),
            })

        # Track per-room active heat source & room target (for virtual climate + ZB wall sync)
        room_active_targets: dict[str, float] = {}
        room_active_sources: dict[str, list[str]] = {}
        desired_ac_room_targets: dict[str, float] = {}

        # Evaluate fancoil heating
        global_water_ready = (
            pump_running
            and (buffer_temp is None or buffer_temp >= buf_min or self._buffer_overheat)
            and (return_temp is None or return_temp >= ret_min or self._buffer_overheat)
        )
        any_fancoil_heating = False
        any_water_ready_fc = False
        active_fancoil_rooms: set[str] = set()

        if fancoils:
            just_became_ready = global_water_ready and (not self._fancoil_group_ready)
            self._fancoil_group_ready = global_water_ready

            for fc in fancoils:
                slot = slots[fc]
                is_frost = frost_info[fc]["frost"]
                win_paused = self._window_paused.get(fc, False)
                ov, ov_room_id = self._get_effective_override(fc, now_ts)
                room = self.schedule.get_room_for_device(fc)

                circ = self.schedule.get_circuit_for_device(fc)
                fc_ret = circuit_returns.get(circ["id"], return_temp) if circ else return_temp
                fc_water_ready = (
                    pump_running
                    and (buffer_temp is None or buffer_temp >= buf_min or self._buffer_overheat)
                    and (fc_ret is None or fc_ret >= ret_min or self._buffer_overheat)
                )
                if fc_water_ready:
                    any_water_ready_fc = True

                fc_heating_this_cycle = False
                room_target_used: float | None = None

                if not fc_water_ready:
                    await self._apply_climate(fc, "off", None, "fc_hard_off", force=True, respect_cooling=False)
                elif self._buffer_overheat:
                    room_target_used = max(slot["temp"], 24.0)
                    await self._apply_climate(fc, "heat", self._to_device_setpoint(fc, room_target_used), "fc_overheat", force=True, respect_cooling=False)
                    fc_heating_this_cycle = True
                elif is_frost:
                    room_target_used = frost_temp
                    await self._apply_climate(fc, "heat", self._to_device_setpoint(fc, frost_temp), f"fc_frost:{frost_temp}", force=True, respect_cooling=False)
                    fc_heating_this_cycle = True
                elif win_paused:
                    await self._apply_climate(fc, "off", None, "fc_window_off", force=True, respect_cooling=False)
                elif not normal_heating_allowed:
                    # Paused or summer standby: leave fancoil untouched (safety overheat/frost still handled above)
                    continue
                elif pause_fancoil_for_solar:
                    await self._apply_climate(fc, "off", None, "fc_solar_pause", force=True, respect_cooling=False)
                elif ov is not None:
                    room_target_used = ov["temp"]
                    dev_sp = self._to_device_setpoint(fc, room_target_used) if ov["mode"] == "heat" else None
                    restore_key = f"fc_manual:{ov['set_at']}:{ov['mode']}:{dev_sp}"
                    await self._apply_climate(fc, ov["mode"], dev_sp, restore_key, force=just_became_ready, respect_cooling=False)
                    fc_heating_this_cycle = ov["mode"] == "heat"
                elif boost_active:
                    room_target_used = round((slot["temp"] + self._boost_delta) * 2) / 2
                    dev_sp = self._to_device_setpoint(fc, room_target_used)
                    await self._apply_climate(fc, "heat", dev_sp, f"fc_boost:{dev_sp}", force=just_became_ready, respect_cooling=False)
                    fc_heating_this_cycle = True
                elif slot["on"]:
                    room_target_used = slot["temp"]
                    dev_sp = self._to_device_setpoint(fc, room_target_used)
                    await self._apply_climate(fc, "heat", dev_sp, f"fc_sched:{slot['slot_key']}:{dev_sp}", force=just_became_ready, respect_cooling=False)
                    fc_heating_this_cycle = True
                else:
                    await self._apply_climate(fc, "off", None, f"fc_sched_off:{slot['slot_key']}", force=just_became_ready, respect_cooling=False)

                if fc_heating_this_cycle:
                    any_fancoil_heating = True
                    if room:
                        active_fancoil_rooms.add(room["id"])
                        room_active_sources.setdefault(room["id"], []).append(fc)
                        if room_target_used is not None:
                            room_active_targets[room["id"]] = room_target_used

        # 6. AC execution
        ac_mode_group = MODE_STANDBY
        allowed_pv_acs: set[str] = set()
        hydronic_carrying_load = (any_water_ready_fc and any_fancoil_heating) or (
            not fancoils and any(circuit_demands.values())
        )

        if self._buffer_overheat:
            ac_mode_group = MODE_BUFFER_OVERHEAT
            self._min_temp_active = False
        elif not normal_heating_allowed:
            ac_mode_group = MODE_STANDBY
            self._min_temp_active = False
        elif boost_active and has_acs and acs and (boost_dual_source or not hydronic_carrying_load):
            ac_mode_group = MODE_BOOST
            self._min_temp_active = False
        elif self.control_mode == CONTROL_MODE_COMFORT:
            if any_vacation or self._away_active:
                ac_mode_group = MODE_AWAY_ECO
            elif hydronic_carrying_load:
                ac_mode_group = MODE_FANCOIL
            elif has_acs and acs:
                ac_mode_group = MODE_BIVALENT_COMFORT
            else:
                ac_mode_group = MODE_STANDBY
            self._min_temp_active = False
        elif hydronic_carrying_load and not effective_solar_pauses_fancoil:
            ac_mode_group = MODE_FANCOIL
            self._min_temp_active = False
        elif self._pure_pv_active:
            ac_mode_group = MODE_PURE_PV
            self._min_temp_active = False
            allowed_pv_acs = set(scheduled_acs[: max(1, self._pure_pv_stage)])
        elif self._battery_heating_active:
            ac_mode_group = MODE_BATTERY
            self._min_temp_active = False
        elif hydronic_carrying_load:
            ac_mode_group = MODE_FANCOIL
            self._min_temp_active = False
        elif (any_vacation or self._away_active) and has_acs and acs:
            ac_mode_group = MODE_AWAY_ECO
            self._min_temp_active = False
        elif has_acs and acs:
            if is_mild_outside:
                ac_mode_group = MODE_BIVALENT_COMFORT
                self._min_temp_active = False
            else:
                if indoor_temp is not None:
                    if not self._min_temp_active and indoor_temp < indoor_min_temp:
                        self._min_temp_active = True
                    elif self._min_temp_active and indoor_temp >= (indoor_min_temp + 0.8):
                        self._min_temp_active = False
                ac_mode_group = MODE_MIN_TEMP_FALLBACK if self._min_temp_active else MODE_STANDBY
        else:
            ac_mode_group = MODE_STANDBY

        any_ac_frost = False
        turned_on_count = 0

        for ac in acs:
            if self._is_climate_in_cooling(ac):
                continue

            slot = slots[ac]
            is_frost = frost_info[ac]["frost"]
            win_paused = self._window_paused.get(ac, False)
            ov, ov_room_id = self._get_effective_override(ac, now_ts)
            room = self.schedule.get_room_for_device(ac)

            # Determine if a fancoil in the same room is currently carrying the room's heat load!
            fc_active_in_same_room = bool(room and room["id"] in active_fancoil_rooms)

            ac_room_sensor = self.schedule.get_effective_room_temp_sensor(ac)
            fc_handles_same_room_frost = (
                is_frost
                and any_water_ready_fc
                and bool(ac_room_sensor)
                and any(
                    self.schedule.get_effective_room_temp_sensor(fc) == ac_room_sensor
                    for fc in fancoils
                )
            )

            want_on = False
            room_target_used: float | None = None
            cmd_key = ""
            safety_bypass = False

            if self._buffer_overheat:
                want_on = False
                cmd_key = "ac_overheat_off"
                safety_bypass = True
            elif is_frost and not fc_handles_same_room_frost:
                want_on = True
                room_target_used = frost_temp
                cmd_key = f"ac_frost:{frost_temp}"
                safety_bypass = True
                any_ac_frost = True
            elif win_paused:
                want_on = False
                cmd_key = "ac_window_off"
            elif not normal_heating_allowed:
                # Paused or summer standby: leave AC untouched (safety overheat/frost still handled above)
                continue
            elif fc_active_in_same_room and not (boost_active and boost_dual_source):
                # Same-room fancoil is actively heating -> keep AC OFF even if room override is active!
                want_on = False
                cmd_key = "ac_yield_to_room_fancoil"
            elif ov is not None:
                # Room override (when AC is the active heat source) or standalone device override
                if ov_room_id is None or ac_mode_group in (
                    MODE_PURE_PV, MODE_BATTERY, MODE_BIVALENT_COMFORT, MODE_MIN_TEMP_FALLBACK,
                    MODE_AWAY_ECO, MODE_BOOST, MODE_STANDBY
                ):
                    want_on = ov["mode"] == "heat"
                    room_target_used = ov["temp"]
                    cmd_key = f"ac_manual:{ov['set_at']}:{ov['mode']}:{room_target_used}"
                else:
                    want_on = False
                    cmd_key = f"ac_room_ov_idle:{ac_mode_group}"
            elif ac_mode_group == MODE_BOOST:
                want_on = True
                room_target_used = round((slot["temp"] + self._boost_delta) * 2) / 2
                cmd_key = f"ac_boost:{room_target_used}"
            elif ac_mode_group == MODE_PURE_PV:
                if ac in allowed_pv_acs:
                    want_on = True
                    room_target_used = slot["temp"]
                    cmd_key = f"ac_pv:{slot['slot_key']}"
                else:
                    want_on = False
                    cmd_key = f"ac_pv_off:{slot['slot_key']}"
            elif ac_mode_group in (MODE_BATTERY, MODE_BIVALENT_COMFORT, MODE_MIN_TEMP_FALLBACK):
                if slot["on"]:
                    want_on = True
                    room_target_used = slot["temp"]
                    cmd_key = f"ac_{ac_mode_group}:{slot['slot_key']}"
                else:
                    want_on = False
                    cmd_key = f"ac_sched_off:{slot['slot_key']}"
            elif ac_mode_group == MODE_AWAY_ECO:
                if slot["is_vacation"]:
                    want_on = slot["on"]
                    room_target_used = slot["temp"]
                    cmd_key = f"ac_vac:{slot['slot_key']}"
                elif slot["on"]:
                    want_on = True
                    room_target_used = min(slot["temp"], ac_away_target)
                    cmd_key = f"ac_away:{room_target_used}:{slot['slot_key']}"
                else:
                    want_on = False
                    cmd_key = f"ac_away_off:{slot['slot_key']}"
            else:
                want_on = False
                cmd_key = f"ac_standby_off:{ac_mode_group}"

            if want_on and room_target_used is not None:
                desired_ac_room_targets[ac] = room_target_used

            dev_target = self._to_device_setpoint(ac, room_target_used) if want_on else None
            if dev_target is not None:
                cmd_key = f"{cmd_key}:sp={dev_target}"

            if not safety_bypass and not self._can_ac_change_state(ac, want_on, now, min_run_sec, min_off_sec):
                continue

            cur_st = self.hass.states.get(ac)
            was_heating = cur_st is not None and cur_st.state == "heat"
            if want_on and not was_heating and turned_on_count > 0 and ac_stagger_sec > 0 and not self.dry_run:
                await asyncio.sleep(ac_stagger_sec)

            did_turn_on = await self._apply_climate(
                ac,
                "heat" if want_on else "off",
                dev_target,
                cmd_key,
                force=safety_bypass,
                respect_cooling=True,
            )

            if did_turn_on:
                self._ac_last_on_ts[ac] = time.monotonic()
                turned_on_count += 1
            elif not want_on and was_heating:
                self._ac_last_off_ts[ac] = time.monotonic()

            if want_on:
                await self._apply_ac_fan_mode(ac, now_local)
                if room:
                    room_active_sources.setdefault(room["id"], []).append(ac)
                    if room_target_used is not None and room["id"] not in room_active_targets:
                        room_active_targets[room["id"]] = room_target_used

        # Slow dynamic AC calibration based on external room thermometer
        self._update_dynamic_ac_calibration(acs, desired_ac_room_targets, frost_info, now)

        # Final mode selection & transition logging
        if self._buffer_overheat:
            self.current_mode = MODE_BUFFER_OVERHEAT
        elif any_ac_frost or any_fc_frost:
            self.current_mode = MODE_FROST_ONLY
        elif self.control_mode == CONTROL_MODE_PAUSED:
            self.current_mode = MODE_PAUSED
        elif self._summer_standby:
            self.current_mode = MODE_SUMMER_STANDBY
        elif boost_active:
            self.current_mode = MODE_BOOST
        else:
            self.current_mode = ac_mode_group

        if self.current_mode != self._last_reported_mode:
            self._log_decision("mode_changed", {"mode": self.current_mode})
            self._last_reported_mode = self.current_mode

        # Sync physical ZB / wall thermostat displays with each room's active target
        if normal_heating_allowed:
            for room in self.schedule.get_rooms():
                rid = room["id"]
                rov = self._room_overrides.get(rid)
                sync_temp = rov["temp"] if (rov and rov["temp"] is not None) else room_active_targets.get(rid)
                if sync_temp is None:
                    # Fallback to first scheduled device temp in room
                    for d in room.get("devices", []):
                        if d in slots:
                            sync_temp = slots[d]["temp"]
                            break
                sync_mode = rov["mode"] if rov else ("heat" if rid in room_active_sources else "off")
                for wt_id in room.get("wall_thermostats", []):
                    await self._sync_wall_thermostat(wt_id, sync_temp, sync_mode)

        await self._async_persist_runtime()

        return self._build_status(
            slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
            pv_watts, load_watts, soc, current_pv_pct, buffer_delta_t,
            bool(pump_id and pump_running), any_fancoil_heating, cycle_week, cycle_day, active_special,
            sensor_fault=False,
            outdoor_temp_source=outdoor_temp_source,
            circuits_live=circuits_live,
            room_active_targets=room_active_targets,
            room_active_sources=room_active_sources,
            now_ts=now_ts,
        )

    def _build_status(
        self,
        slots: dict[str, dict[str, Any]],
        frost_info: dict[str, dict[str, Any]],
        buffer_temp: float | None,
        return_temp: float | None,
        indoor_temp: float | None,
        outdoor_temp: float | None,
        pv_watts: float,
        load_watts: float,
        soc: float,
        pv_coverage_pct: float,
        buffer_delta_t: float,
        pump_running: bool,
        fancoil_active: bool,
        cycle_week: int,
        cycle_day: str,
        active_special: dict[str, Any] | None,
        sensor_fault: bool,
        outdoor_temp_source: str | None = None,
        circuits_live: list[dict[str, Any]] | None = None,
        room_active_targets: dict[str, float] | None = None,
        room_active_sources: dict[str, list[str]] | None = None,
        now_ts: float | None = None,
    ) -> dict[str, Any]:
        ts_now = now_ts if now_ts is not None else time.time()
        room_targets = room_active_targets or {}
        room_sources = room_active_sources or {}

        devices_live = {}
        for dev_id, slot in slots.items():
            st = self.hass.states.get(dev_id)
            device_config = self.schedule.get_device_config(dev_id)
            configured_window_sensors = device_config.get("window_sensors", [])
            if not configured_window_sensors and device_config.get("window_sensor"):
                configured_window_sensors = [device_config["window_sensor"]]
            window_sensor_fault = any(
                (window_state := self.hass.states.get(sensor_id)) is None
                or window_state.state in ("unknown", "unavailable")
                for sensor_id in configured_window_sensors
            )
            ov, ov_room_id = self._get_effective_override(dev_id, ts_now)
            ov_remaining_min = max(1, int(round((ov["until"] - ts_now) / 60.0))) if ov else 0
            static_off, dyn_off, total_off = self._get_device_total_offset(dev_id)
            room = self.schedule.get_room_for_device(dev_id)

            devices_live[dev_id] = {
                "friendly_name": st.attributes.get("friendly_name", dev_id) if st else dev_id,
                "type": device_config.get("type", "unknown"),
                "room_id": room["id"] if room else None,
                "room_name": room["name"] if room else None,
                "hvac_mode": st.state if st else "unavailable",
                "active_heating": (
                    st.attributes.get("hvac_action") == "heating"
                    if st and "hvac_action" in st.attributes
                    else bool(st and st.state == "heat")
                ),
                "current_target": st.attributes.get("temperature") if st else None,
                "fan_mode": st.attributes.get("fan_mode") if st else None,
                "temp_offset": static_off,
                "dynamic_offset": dyn_off,
                "total_offset": total_off,
                "enabled": slot["enabled"],
                "scheduled_on": slot["on"],
                "scheduled_temp": slot["temp"],
                "source": slot["source"],
                "frost_active": frost_info.get(dev_id, {}).get("frost", False),
                "room_temp": frost_info.get(dev_id, {}).get("temp"),
                "room_sensor_fault": frost_info.get(dev_id, {}).get("fault", False),
                "window_sensor_fault": window_sensor_fault,
                "window_paused": self._window_paused.get(dev_id, False),
                "window_open_pending": dev_id in self._window_open_since,
                "window_resume_pending": dev_id in self._window_closed_since,
                "manual_override_active": ov is not None,
                "manual_override_is_room": ov_room_id is not None,
                "manual_override_remaining_min": ov_remaining_min,
                "manual_override_mode": ov["mode"] if ov else None,
                "manual_override_temp": ov["temp"] if ov else None,
                "cooling_protected": self._is_climate_in_cooling(dev_id),
            }

        # Build rooms live dictionary (also powers virtual climate.py entities!)
        rooms_live: dict[str, dict[str, Any]] = {}
        for room in self.schedule.get_rooms():
            rid = room["id"]
            r_sensor = room.get("room_temp_sensor") or ""
            r_temp = self._get_float(r_sensor) if r_sensor else None
            if r_temp is None:
                for d in room.get("devices", []):
                    if d in frost_info and frost_info[d].get("temp") is not None:
                        r_temp = frost_info[d]["temp"]
                        break
            rov = self._room_overrides.get(rid)
            rov_active = rov is not None and ts_now < rov["until"]
            rov_rem = max(1, int(round((rov["until"] - ts_now) / 60.0))) if rov_active else 0

            active_srcs = room_sources.get(rid, [])
            active_heating = any(devices_live.get(d, {}).get("active_heating") for d in room.get("devices", []))
            eff_target = rov["temp"] if (rov_active and rov["temp"] is not None) else room_targets.get(rid)
            if eff_target is None:
                for d in room.get("devices", []):
                    if d in slots:
                        eff_target = slots[d]["temp"]
                        break
            r_hvac_mode = (
                rov["mode"]
                if rov_active
                else ("heat" if (active_srcs or any(slots.get(d, {}).get("on") for d in room.get("devices", []))) else "off")
            )
            rooms_live[rid] = {
                "id": rid,
                "name": room["name"],
                "room_temp_sensor": r_sensor,
                "room_temp": r_temp,
                "effective_target": eff_target,
                "hvac_mode": r_hvac_mode,
                "active_heating": active_heating,
                "active_heat_source": ", ".join(active_srcs) if active_srcs else None,
                "active_heat_source_names": [devices_live[d]["friendly_name"] for d in active_srcs if d in devices_live],
                "devices": list(room.get("devices", [])),
                "wall_thermostats": list(room.get("wall_thermostats", [])),
                "manual_override_active": rov_active,
                "manual_override_remaining_min": rov_rem,
                "manual_override_source": rov.get("source") if rov_active else None,
            }

        active_ac_count = sum(
            1
            for device in devices_live.values()
            if device["type"] == "ac" and device["active_heating"]
        )
        runtime_mode = None
        if active_ac_count and self.current_mode == MODE_PURE_PV:
            runtime_mode = "pv"
        elif active_ac_count and self.current_mode == MODE_BATTERY:
            runtime_mode = "battery"
        estimated_watts = (
            active_ac_count * float(self.cfg.get(CONF_AC_UNIT_WATTS, DEFAULT_AC_UNIT_WATTS))
            if runtime_mode
            else 0.0
        )
        self._update_mode_statistics(runtime_mode, estimated_watts)

        boost_rem = max(0, int(round((self._boost_until - ts_now) / 60.0))) if self._boost_until > ts_now else 0
        override_total = len(self._room_overrides) + sum(
            1 for d in self._manual_overrides if not self.schedule.get_room_for_device(d)
        )

        status = {
            "mode": self.current_mode,
            "control_mode": self.control_mode,
            "dry_run": self.dry_run,
            "dry_run_actions": list(self._dry_run_actions),
            "boost_active": boost_rem > 0,
            "boost_remaining_min": boost_rem,
            "fire_reminder_active": self._fire_reminder_active,
            "legacy_taken_over_count": sum(1 for v in self._legacy_automation_states.values() if v == "on"),
            "subsystems": dict(self.subsystems),
            "season_profile": self.schedule.active_season,
            "selected_template": self.schedule.get_selected_template_name(),
            "mode_reason": self._get_mode_reason(sensor_fault),
            "automation_enabled": self.automation_enabled,
            "auto_away_enabled": self.auto_away_enabled,
            "away_active": self._away_active,
            "pure_pv_active": self._pure_pv_active,
            "pure_pv_stage": self._pure_pv_stage,
            "solar_pause_blocked_by_cold": self._solar_pause_blocked_by_cold,
            "battery_can_discharge": self._battery_can_discharge,
            "battery_heating_active": self._battery_heating_active,
            "buffer_overheat": self._buffer_overheat,
            "summer_standby": self._summer_standby,
            "sensor_fault": sensor_fault,
            "pump_configured": bool(self.cfg.get(CONF_PUMP_SWITCH) and (self.subsystems[CONF_HAS_BUFFER] or self.subsystems[CONF_HAS_FANCOILS])),
            "pump_auto_shutoff": bool(self.cfg.get(CONF_PUMP_AUTO_SHUTOFF, DEFAULT_PUMP_AUTO_SHUTOFF)),
            "pump_running": pump_running,
            "fancoil_active": fancoil_active,
            "frost_any_active": any(v.get("frost") for v in frost_info.values()),
            "manual_override_count": override_total,
            "buffer_temp": buffer_temp,
            "return_temp": return_temp,
            "indoor_temp": indoor_temp,
            "outdoor_temp": outdoor_temp,
            "outdoor_temp_source": outdoor_temp_source,
            "pv_watts": round(pv_watts, 0),
            "load_watts": round(load_watts, 0),
            "soc": round(soc, 1),
            "pv_coverage_pct": pv_coverage_pct,
            "buffer_delta_t": buffer_delta_t,
            "buffer_trend": self._buffer_trend,
            "buffer_rate_c_per_h": self._buffer_rate_c_per_h,
            "buffer_min_since_stop": self._buffer_min_since_stop,
            "cycle_week": cycle_week,
            "cycle_day": cycle_day,
            "active_special": active_special["name"] if active_special else None,
            "pv_runtime_hours": round(self._mode_runtime_seconds["pv"] / 3600, 2),
            "battery_runtime_hours": round(self._mode_runtime_seconds["battery"] / 3600, 2),
            "pv_estimated_energy_kwh": round(self._mode_energy_kwh["pv"], 4),
            "battery_estimated_energy_kwh": round(self._mode_energy_kwh["battery"], 4),
            "circuits": circuits_live or [],
            "rooms": rooms_live,
            "devices": devices_live,
            "decision_log": list(self._decision_log),
            "startup_snapshot": self._startup_snapshot,
            "learning": self.learner.get_status(list(self.schedule.fancoils) + list(self.schedule.acs), list(self.schedule.acs)),
        }
        self.hass.async_create_task(self._sync_notifications(status))
        return status

    def _get_mode_reason(self, sensor_fault: bool) -> str:
        if sensor_fault:
            return "sensor_fault"
        if self._buffer_overheat:
            return "buffer_overheat"
        if self.current_mode == MODE_FROST_ONLY:
            return "frost_protection"
        if self.control_mode == CONTROL_MODE_PAUSED:
            return "manual_pause"
        if self._summer_standby:
            return "summer_standby"
        if self.current_mode == MODE_BOOST:
            return "boost_active"
        if (
            self.control_mode == CONTROL_MODE_COMFORT
            and self.current_mode == MODE_BIVALENT_COMFORT
        ):
            return "manual_comfort"
        if self.schedule.selected_template_id:
            return "selected_schedule_template"
        return {
            MODE_PURE_PV: "pv_surplus",
            MODE_BATTERY: "battery_available",
            MODE_FANCOIL: "buffer_ready",
            MODE_AWAY_ECO: "away_or_vacation",
            MODE_BIVALENT_COMFORT: "mild_outdoor",
            MODE_MIN_TEMP_FALLBACK: "indoor_below_minimum",
            MODE_STANDBY: "no_heating_demand",
            MODE_PAUSED: "manual_pause",
            MODE_SUMMER_STANDBY: "summer_standby",
            MODE_SENSOR_FAULT: "sensor_fault",
            MODE_BUFFER_OVERHEAT: "buffer_overheat",
            MODE_BOOST: "boost_active",
        }.get(self.current_mode, "no_heating_demand")

    def _update_mode_statistics(self, runtime_mode: str | None, active_power_watts: float) -> None:
        now = time.monotonic()
        previous_mode = self._stats_last_mode
        if self._stats_last_update is not None:
            elapsed = min(max(now - self._stats_last_update, 0.0), 90.0)
            if previous_mode == "pv":
                self._mode_runtime_seconds["pv"] += elapsed
                self._mode_energy_kwh["pv"] += (
                    self._stats_last_power_watts * elapsed / 3_600_000
                )
            elif previous_mode == "battery":
                self._mode_runtime_seconds["battery"] += elapsed
                self._mode_energy_kwh["battery"] += (
                    self._stats_last_power_watts * elapsed / 3_600_000
                )
        self._stats_last_update = now
        mode_changed = self._stats_last_mode != runtime_mode
        self._stats_last_mode = runtime_mode
        self._stats_last_power_watts = active_power_watts
        if (
            mode_changed
            or now - self._stats_last_persist >= 900
            or "mode_runtime_seconds" not in self._last_saved_snapshot
            or "mode_energy_kwh" not in self._last_saved_snapshot
        ):
            self._stats_last_persist = now - 901
            self.hass.async_create_task(self._async_persist_runtime())

    async def _sync_notifications(self, status: dict[str, Any]) -> None:
        is_hungarian = (self.hass.config.language or "en").lower().startswith("hu")
        title = "Hibrid fűtésvezérlő" if is_hungarian else "Hybrid Heating Controller"
        desired: dict[str, str] = {}
        if status["sensor_fault"]:
            desired["sensor_fault"] = (
                "A puffertartály vagy a visszatérő ág hőmérséklet-érzékelője nem érhető el."
                if is_hungarian
                else "The buffer or return-water temperature sensor is unavailable."
            )
        if status["buffer_overheat"]:
            desired["buffer_overheat"] = (
                f"Puffertúlmelegedés-védelem aktív ({status['buffer_temp']} °C)."
                if is_hungarian
                else f"Buffer overheat protection is active ({status['buffer_temp']} °C)."
            )
        if status.get("fire_reminder_active"):
            desired["fire_reminder"] = (
                f"Ideje begyújtani: a puffer {status['buffer_temp']} °C, kint {status['outdoor_temp']} °C."
                if is_hungarian
                else f"Time to light the boiler: buffer is {status['buffer_temp']} °C, outdoor is {status['outdoor_temp']} °C."
            )
        unavailable = [
            device["friendly_name"]
            for device in status["devices"].values()
            if device["hvac_mode"] in ("unknown", "unavailable")
        ]
        if unavailable:
            desired["unavailable_devices"] = (
                ("Nem elérhető fűtőeszközök: " if is_hungarian else "Unavailable heating devices: ")
                + ", ".join(unavailable)
            )
        sensor_issues = [
            device["friendly_name"]
            for device in status["devices"].values()
            if device["room_sensor_fault"] or device["window_sensor_fault"]
        ]
        if sensor_issues:
            desired["room_sensor_fault"] = (
                (
                    "Helyiségi hőmérő vagy ablak-/ajtóérzékelő nem érhető el: "
                    if is_hungarian
                    else "Room temperature or window/door sensor unavailable: "
                )
                + ", ".join(sensor_issues)
            )

        for key, message in desired.items():
            if self._active_notifications.get(key) != message:
                persistent_notification.async_create(
                    self.hass,
                    message,
                    title=title,
                    notification_id=f"{DOMAIN}_{self.entry_id}_{key}",
                )
                self._active_notifications[key] = message
        notification_keys = {
            "sensor_fault",
            "buffer_overheat",
            "fire_reminder",
            "unavailable_devices",
            "room_sensor_fault",
        }
        stale = set(self._active_notifications) - set(desired)
        if not self._notifications_initialized:
            stale.update(notification_keys - set(desired))
            self._notifications_initialized = True
        for key in stale:
            persistent_notification.async_dismiss(self.hass, f"{DOMAIN}_{self.entry_id}_{key}")
            self._active_notifications.pop(key, None)
