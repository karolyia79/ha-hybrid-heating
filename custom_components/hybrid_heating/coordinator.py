"""Main state machine coordinator for Hybrid Heating Controller."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import math
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import *
from .schedule import ScheduleManager

_LOGGER = logging.getLogger(__name__)


def build_device_info(entry_id: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name="Hybrid Heating Controller",
        manufacturer="karolyia79",
        model="Hybrid Heating Controller",
        sw_version=VERSION,
    )


def _safe_float(value: Any, default: float | None = 0.0) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return result if math.isfinite(result) else default


class HybridHeatingCoordinator(DataUpdateCoordinator):
    """Coordinates buffer, pump, fancoils, ACs, PV/battery, frost, window & Auto-Away."""

    def __init__(self, hass: HomeAssistant, entry_id: str, config: dict[str, Any]):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=30),
        )
        self.entry_id = entry_id
        self.cfg = config
        self.schedule = ScheduleManager(
            hass,
            entry_id,
            list(config.get(CONF_FANCOILS, [])),
            list(config.get(CONF_ACS, [])),
            config.get(CONF_HEAT_SOURCE_SWITCH),
        )
        self._state_store = Store(hass, STORAGE_VERSION, f"{DOMAIN}_runtime_{entry_id}")

        # Persistent switches & runtime flags
        self.automation_enabled: bool = True
        self.auto_away_enabled: bool = True
        self.active_template_id: str | None = None
        self._battery_can_discharge: bool = False
        self._away_active: bool = False
        self._away_suppressed_date: str | None = None
        self._buffer_min_since_stop: float | None = None
        self._last_pump_run_ts: float = time.time()

        # Volatile runtime state
        self._pure_pv_active: bool = False
        self._pure_pv_stage: int = 0
        self._battery_heating_active: bool = False
        self._buffer_overheat: bool = False
        self._summer_standby: bool = False
        self._min_temp_active: bool = False
        self._antiseize_started_at: float | None = None
        self._away_applied_at: float | None = None

        # Cloud filter timers
        self._pv_on_since: float | None = None
        self._pv_off_since: float | None = None

        # Per-device tracking
        self._frost_active: dict[str, bool] = {}
        self._window_open_since: dict[str, float] = {}
        self._window_paused: dict[str, bool] = {}
        self._ac_last_on_ts: dict[str, float] = {}
        self._ac_last_off_ts: dict[str, float] = {}
        self._last_applied_key: dict[str, str] = {}
        self._fancoil_group_ready: bool = False
        self._boiler_sensor_warning_logged: bool = False

        self.current_mode: str = MODE_STANDBY
        self._last_saved_snapshot: dict[str, Any] = {}

    async def async_initialize(self) -> None:
        await self.schedule.async_load()
        saved = await self._state_store.async_load()
        if isinstance(saved, dict):
            self.automation_enabled = bool(saved.get("automation_enabled", True))
            self.auto_away_enabled = bool(saved.get("auto_away_enabled", True))
            template_id = saved.get("active_template_id")
            if template_id and template_id in self.schedule.data.get("templates", {}):
                self.active_template_id = str(template_id)
            else:
                self.active_template_id = None
            self._battery_can_discharge = bool(saved.get("battery_can_discharge", False))
            self._away_active = bool(saved.get("away_active", False))
            self._away_suppressed_date = saved.get("away_suppressed_date")
            bmin = saved.get("buffer_min_since_stop")
            self._buffer_min_since_stop = float(bmin) if bmin is not None else None
            lp = saved.get("last_pump_run_ts")
            if lp is not None:
                self._last_pump_run_ts = float(lp)
            self._last_saved_snapshot = dict(saved)

    async def _async_persist_runtime(self) -> None:
        snapshot = {
            "automation_enabled": self.automation_enabled,
            "auto_away_enabled": self.auto_away_enabled,
            "active_template_id": self.active_template_id,
            "battery_can_discharge": self._battery_can_discharge,
            "away_active": self._away_active,
            "away_suppressed_date": self._away_suppressed_date,
            "buffer_min_since_stop": self._buffer_min_since_stop,
            "last_pump_run_ts": round(self._last_pump_run_ts, 0),
        }
        if snapshot != self._last_saved_snapshot:
            self._last_saved_snapshot = snapshot
            await self._state_store.async_save(snapshot)

    def clear_away_for_today(self) -> None:
        today_str = dt_util.now().date().isoformat()
        self._away_active = False
        self._away_applied_at = None
        self._away_suppressed_date = today_str
        for ac in self.cfg.get(CONF_ACS, []):
            self._last_applied_key.pop(ac, None)

    def reset_applied_keys(self) -> None:
        self._last_applied_key.clear()

    def set_active_template(self, template_id: str | None) -> bool:
        if template_id is not None and template_id not in self.schedule.data.get("templates", {}):
            return False
        self.active_template_id = template_id
        self.reset_applied_keys()
        return True

    def sync_active_template(self) -> None:
        if (
            self.active_template_id is not None
            and self.active_template_id not in self.schedule.data.get("templates", {})
        ):
            self.active_template_id = None
            self.reset_applied_keys()

    def _get_float(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unknown", "unavailable", "none", ""):
            return None
        try:
            result = float(state.state)
        except (TypeError, ValueError, OverflowError):
            return None
        return result if math.isfinite(result) else None

    def _read_weather_temp(self, entity_id: str) -> float | None:
        state = self.hass.states.get(entity_id)
        if not state or state.state in ("unknown", "unavailable", "none", ""):
            return None
        val = state.attributes.get("temperature")
        if val is None:
            return None
        try:
            result = float(val)
        except (TypeError, ValueError, OverflowError):
            return None
        return result if math.isfinite(result) else None

    def _get_outdoor_temp(self) -> tuple[float | None, str | None]:
        """Reads outdoor temp from configured sensor/weather, falling back to weather.forecast_home."""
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

        # Automatic fallback #1: weather.forecast_home
        val = self._read_weather_temp(DEFAULT_WEATHER_FALLBACK)
        if val is not None:
            return val, DEFAULT_WEATHER_FALLBACK

        # Automatic fallback #2: any available weather.* entity with temperature attribute
        for st in self.hass.states.async_all("weather"):
            val = self._read_weather_temp(st.entity_id)
            if val is not None:
                return val, st.entity_id

        return None, None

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

    def _get_device_temperature(self, entity_id: str) -> float | None:
        dcfg = self.schedule.get_device_config(entity_id)
        if dcfg.get("temperature_source") == "room":
            temp = self._get_float(dcfg.get("room_temp_sensor"))
            if temp is not None:
                return temp

        state = self.hass.states.get(entity_id)
        if not state:
            return None
        return _safe_float(state.attributes.get("current_temperature"), None)

    async def _set_switch(self, entity_id: str | None, turn_on: bool) -> None:
        if not entity_id:
            return
        state = self.hass.states.get(entity_id)
        if not state:
            return
        is_on = state.state == "on"
        if turn_on and not is_on:
            await self.hass.services.async_call("homeassistant", "turn_on", {"entity_id": entity_id})
        elif not turn_on and is_on:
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
                cur_temp_float = _safe_float(cur_temp, None)
                if cur_temp_float is None or abs(cur_temp_float - desired_temp) >= 0.1:
                    await self.hass.services.async_call(
                        "climate",
                        "set_temperature",
                        {"entity_id": entity_id, "temperature": desired_temp},
                    )

        self._last_applied_key[entity_id] = command_key
        return turned_on

    def _update_window_states(self, all_devices: list[str], now: float, delay_sec: float) -> None:
        for dev_id in all_devices:
            dcfg = self.schedule.get_device_config(dev_id)
            window_sensors = dcfg.get("window_sensors", [])
            if not window_sensors:
                self._window_open_since.pop(dev_id, None)
                self._window_paused[dev_id] = False
                continue
            available_states = [
                self.hass.states.get(sensor_id)
                for sensor_id in window_sensors
            ]
            valid_states = [
                state for state in available_states
                if state is not None and state.state not in ("unknown", "unavailable")
            ]
            if not valid_states:
                self._window_open_since.pop(dev_id, None)
                self._window_paused[dev_id] = False
                continue
            is_open = any(state.state == "on" for state in valid_states)
            if is_open:
                if dev_id not in self._window_open_since:
                    self._window_open_since[dev_id] = now
                self._window_paused[dev_id] = (now - self._window_open_since[dev_id]) >= delay_sec
            else:
                self._window_open_since.pop(dev_id, None)
                self._window_paused[dev_id] = False

    def _update_frost_states(self, all_devices: list[str], frost_temp: float) -> dict[str, dict[str, Any]]:
        info: dict[str, dict[str, Any]] = {}
        for dev_id in all_devices:
            dcfg = self.schedule.get_device_config(dev_id)
            sensor_id = dcfg.get("room_temp_sensor")
            temp = self._get_device_temperature(dev_id)
            was_frost = self._frost_active.get(dev_id, False)

            if temp is None:
                self._frost_active[dev_id] = False
                source_fault = (
                    dcfg.get("temperature_source") == "room"
                    or dev_id in self.schedule.fancoils
                    or dev_id in self.schedule.acs
                )
                info[dev_id] = {
                    "sensor": sensor_id,
                    "temp": None,
                    "frost": False,
                    "fault": source_fault,
                }
                continue

            if not was_frost and temp < frost_temp:
                self._frost_active[dev_id] = True
            elif was_frost and temp >= (frost_temp + 0.8):
                self._frost_active[dev_id] = False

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
            temp_float = _safe_float(temp, None)
            if temp_float is not None and temp_float > (away_target + 0.5):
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

    async def _async_update_data(self) -> dict[str, Any]:
        now = time.monotonic()
        now_ts = time.time()
        now_local = dt_util.now()
        today_str = now_local.date().isoformat()

        fancoils: list[str] = list(self.cfg.get(CONF_FANCOILS, []))
        acs: list[str] = self.schedule.get_ordered_acs()
        climate_devices = fancoils + acs
        boiler_switch: str | None = self.cfg.get(CONF_HEAT_SOURCE_SWITCH)
        all_devices = climate_devices + ([boiler_switch] if boiler_switch else [])
        pump_id: str | None = self.cfg.get(CONF_PUMP_SWITCH)
        buffer_control_configured = bool(
            self.cfg.get(CONF_BUFFER_TEMP) or self.cfg.get(CONF_RETURN_TEMP)
        )

        buffer_temp = self._get_float(self.cfg.get(CONF_BUFFER_TEMP))
        return_temp = self._get_float(self.cfg.get(CONF_RETURN_TEMP))
        indoor_temp = self._get_float(self.cfg.get(CONF_INDOOR_TEMP))
        outdoor_temp, outdoor_temp_source = self._get_outdoor_temp()
        pv_watts = self._get_float(self.cfg.get(CONF_PV_POWER)) or 0.0
        load_watts = self._get_float(self.cfg.get(CONF_LOAD_POWER)) or 0.0
        soc = self._get_float(self.cfg.get(CONF_BATTERY_SOC)) or 0.0

        frost_temp = max(16.0, _safe_float(self.cfg.get(CONF_FROST_TEMP), DEFAULT_FROST_TEMP))
        window_delay = max(0.0, _safe_float(self.cfg.get(CONF_WINDOW_DELAY_SEC), DEFAULT_WINDOW_DELAY_SEC))
        summer_cutoff = _safe_float(self.cfg.get(CONF_SUMMER_CUTOFF), DEFAULT_SUMMER_CUTOFF)

        slots = {
            dev: self.schedule.resolve_device_slot(
                dev,
                now_local,
                manual_template_id=self.active_template_id,
            )
            for dev in all_devices
        }
        frost_info = self._update_frost_states(all_devices, frost_temp)
        self._update_window_states(all_devices, now, window_delay)

        cycle_week, cycle_day = self.schedule.get_cycle_position(now_local.date())
        active_special = self.schedule.get_active_special(now_local)

        pump_state = self.hass.states.get(pump_id) if pump_id else None
        pump_currently_on = pump_state is not None and pump_state.state == "on"
        if pump_currently_on:
            self._last_pump_run_ts = now_ts

        if not self.automation_enabled:
            self.current_mode = MODE_PAUSED
            await self._set_switch(pump_id, False)
            for dev in all_devices:
                if dev == boiler_switch:
                    await self._set_switch(boiler_switch, False)
                else:
                    await self._apply_climate(
                        dev,
                        "off",
                        None,
                        "automation_paused_hard_off",
                        force=True,
                        respect_cooling=True,
                    )
            await self._async_persist_runtime()
            return self._build_status(
                slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
                pv_watts, load_watts, soc, 0.0, 0.0, False, False,
                cycle_week, cycle_day, active_special, sensor_fault=False,
                outdoor_temp_source=outdoor_temp_source,
            )

        buffer_sensor_fault = buffer_control_configured and (
            not self.cfg.get(CONF_BUFFER_TEMP)
            or not self.cfg.get(CONF_RETURN_TEMP)
            or not pump_id
            or buffer_temp is None
            or return_temp is None
        )
        if buffer_sensor_fault:
            _LOGGER.warning("Configured buffer system sensors or pump are unavailable; switching heating outputs off.")
            self.current_mode = MODE_SENSOR_FAULT
            await self._set_switch(pump_id, False)
            for dev in all_devices:
                if dev == boiler_switch:
                    await self._set_switch(boiler_switch, False)
                else:
                    await self._apply_climate(dev, "off", None, "sensor_fault_hard_off", force=True, respect_cooling=True)
            pump_running = False
            await self._async_persist_runtime()
            return self._build_status(
                slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
                pv_watts, load_watts, soc, 0.0, 0.0, False, False,
                cycle_week, cycle_day, active_special, sensor_fault=True,
                outdoor_temp_source=outdoor_temp_source,
            )

        if outdoor_temp is not None:
            if not self._summer_standby and outdoor_temp >= summer_cutoff:
                self._summer_standby = True
            elif self._summer_standby and outdoor_temp <= (summer_cutoff - 1.5):
                self._summer_standby = False

        antiseize_enabled = bool(self.cfg.get(CONF_PUMP_ANTISEIZE, True))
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
            and buffer_control_configured
            and pump_id
            and not pump_currently_on
            and (now_ts - self._last_pump_run_ts) >= (7 * 86400)
            and now_local.hour == 12
        ):
            _LOGGER.info("Starting weekly 2-minute pump anti-seize exercise.")
            self._antiseize_started_at = now
            await self._set_switch(pump_id, True)
            pump_currently_on = True

        if self._summer_standby:
            self.current_mode = MODE_SUMMER_STANDBY
            await self._set_switch(pump_id, False)
            for dev in all_devices:
                if dev == boiler_switch:
                    await self._set_switch(boiler_switch, False)
                else:
                    await self._apply_climate(dev, "off", None, "summer_standby_hard_off", force=True, respect_cooling=True)
            pump_running = False
            await self._async_persist_runtime()
            return self._build_status(
                slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
                pv_watts, load_watts, soc, 0.0, 0.0, False, False,
                cycle_week, cycle_day, active_special, sensor_fault=False,
                outdoor_temp_source=outdoor_temp_source,
            )

        buf_min = _safe_float(self.cfg.get(CONF_BUFFER_MIN), DEFAULT_BUFFER_MIN)
        buf_max_safety = _safe_float(self.cfg.get(CONF_BUFFER_MAX_SAFETY), DEFAULT_BUFFER_MAX_SAFETY)
        ret_min = _safe_float(self.cfg.get(CONF_RETURN_MIN), DEFAULT_RETURN_MIN)

        pv_cov_pct = max(1.0, _safe_float(self.cfg.get(CONF_PV_COVERAGE_PCT), DEFAULT_PV_COVERAGE_PCT))
        ac_unit_watts = max(1.0, _safe_float(self.cfg.get(CONF_AC_UNIT_WATTS), DEFAULT_AC_UNIT_WATTS))
        pv_start_delay = max(0.0, _safe_float(self.cfg.get(CONF_PV_START_DELAY), DEFAULT_PV_START_DELAY))
        pv_stop_delay = max(0.0, _safe_float(self.cfg.get(CONF_PV_STOP_DELAY), DEFAULT_PV_STOP_DELAY))
        ac_stagger_sec = max(0.0, _safe_float(self.cfg.get(CONF_AC_STAGGER_SEC), DEFAULT_AC_STAGGER_SEC))
        soc_start = _safe_float(self.cfg.get(CONF_SOC_START), DEFAULT_SOC_START)
        soc_stop = _safe_float(self.cfg.get(CONF_SOC_STOP), DEFAULT_SOC_STOP)
        solar_pauses_fancoil = bool(self.cfg.get(CONF_SOLAR_PAUSES_FANCOIL, True))

        outdoor_bivalent = _safe_float(self.cfg.get(CONF_OUTDOOR_BIVALENT), DEFAULT_OUTDOOR_BIVALENT)
        indoor_min_temp = _safe_float(self.cfg.get(CONF_INDOOR_MIN_TEMP), DEFAULT_INDOOR_MIN_TEMP)
        away_start_hour = max(0, min(23, int(_safe_float(self.cfg.get(CONF_AWAY_START_HOUR), DEFAULT_AWAY_START_HOUR))))
        away_delta_t = max(0.0, _safe_float(self.cfg.get(CONF_AWAY_BUFFER_DELTA), DEFAULT_AWAY_BUFFER_DELTA))
        ac_away_target = _safe_float(self.cfg.get(CONF_AC_AWAY_TARGET), DEFAULT_AC_AWAY_TARGET)
        away_only_below_biv = bool(self.cfg.get(CONF_AWAY_ONLY_BELOW_BIVALENT, False))

        min_run_sec = max(0.0, _safe_float(self.cfg.get(CONF_AC_MIN_RUN_MIN), DEFAULT_AC_MIN_RUN_MIN)) * 60.0
        min_off_sec = max(0.0, _safe_float(self.cfg.get(CONF_AC_MIN_OFF_MIN), DEFAULT_AC_MIN_OFF_MIN)) * 60.0

        # 0/A. Buffer overheat protection
        if buffer_control_configured and buffer_temp is not None and buffer_temp >= buf_max_safety:
            self._buffer_overheat = True
        elif not buffer_control_configured or (
            buffer_temp is not None and buffer_temp <= (buf_max_safety - 4.0)
        ):
            self._buffer_overheat = False

        # 1. Battery discharge hysteresis (35% -> 30%)
        if soc >= soc_start:
            self._battery_can_discharge = True
        elif soc <= soc_stop:
            self._battery_can_discharge = False

        scheduled_acs = [
            ac for ac in acs
            if slots[ac]["on"]
            and not self._is_climate_in_cooling(ac)
            and not self._window_paused.get(ac, False)
        ]
        solar_features_enabled = bool(
            (self.cfg.get(CONF_PV_POWER) and self.cfg.get(CONF_LOAD_POWER))
            or self.cfg.get(CONF_BATTERY_SOC)
        )

        # 2. Direct PV staged mode (ignores SOC)
        supported_ac_count, current_pv_pct = self._compute_pv_stage_capacity(
            scheduled_acs, pv_watts, load_watts, pv_cov_pct, ac_unit_watts
        )

        if not self._pure_pv_active:
            if supported_ac_count > 0:
                if self._pv_on_since is None:
                    self._pv_on_since = now
                elif (now - self._pv_on_since) >= pv_start_delay:
                    self._pure_pv_active = True
                    self._pure_pv_stage = supported_ac_count
                    self._pv_off_since = None
            else:
                self._pv_on_since = None
        else:
            if supported_ac_count > 0:
                self._pv_off_since = None
                self._pure_pv_stage = supported_ac_count
            else:
                if self._pv_off_since is None:
                    self._pv_off_since = now
                elif (now - self._pv_off_since) >= pv_stop_delay:
                    self._pure_pv_active = False
                    self._pure_pv_stage = 0
                    self._pv_on_since = None

        # 3. Auto-Away
        any_vacation = any(slots[d]["is_vacation"] for d in all_devices)
        fancoil_was_running = (
            buffer_control_configured
            and pump_currently_on
            and return_temp is not None
            and (return_temp >= ret_min or self._buffer_overheat)
        )
        buffer_delta_t = 0.0
        someone_home = self._is_someone_home()
        is_mild_outside = (outdoor_temp is None) or (outdoor_temp >= outdoor_bivalent)

        if not buffer_control_configured:
            self._away_active = False
            self._away_applied_at = None
            self._buffer_min_since_stop = None
        elif fancoil_was_running:
            self._buffer_min_since_stop = None
            if self._away_active or now_local.hour >= away_start_hour:
                self.clear_away_for_today()
        else:
            if self._buffer_min_since_stop is None:
                self._buffer_min_since_stop = buffer_temp
            elif buffer_temp < self._buffer_min_since_stop:
                self._buffer_min_since_stop = buffer_temp

            buffer_delta_t = round(buffer_temp - self._buffer_min_since_stop, 2)

            if buffer_delta_t >= away_delta_t:
                self.clear_away_for_today()
            elif self._detect_manual_away_override(acs, ac_away_target, now):
                self.clear_away_for_today()
            elif someone_home is True:
                if self._away_active:
                    self._away_active = False
                    self._away_applied_at = None
            elif (
                self.auto_away_enabled
                and not self._away_active
                and not self._pure_pv_active
                and not any_vacation
                and now_local.hour >= away_start_hour
                and self._away_suppressed_date != today_str
                and (not away_only_below_biv or not is_mild_outside)
            ):
                self._away_active = True
                self._away_applied_at = now

        if not self.auto_away_enabled and self._away_active:
            self._away_active = False
            self._away_applied_at = None

        # 4. Battery discharge heating
        self._battery_heating_active = (
            (not self._pure_pv_active)
            and self._battery_can_discharge
            and (soc > soc_stop)
            and (not self._away_active)
            and (not any_vacation)
            and (not self._buffer_overheat)
            and (len(scheduled_acs) > 0)
        )

        solar_priority_active = (
            (self._pure_pv_active or self._battery_heating_active)
            and (not self._buffer_overheat)
        )

        # 5. Buffer + Pump + Fancoil
        any_fc_frost = any(frost_info[fc]["frost"] for fc in fancoils)
        pause_fancoil_for_solar = (
            buffer_control_configured
            and solar_priority_active
            and solar_pauses_fancoil
            and not any_fc_frost
        )

        pump_running = pump_currently_on
        if buffer_control_configured and self._antiseize_started_at is None:
            if self._buffer_overheat:
                await self._set_switch(pump_id, True)
                pump_running = True
            elif pause_fancoil_for_solar or buffer_temp < buf_min:
                await self._set_switch(pump_id, False)
                pump_running = False
            elif buffer_temp >= (buf_min + 1.5):
                await self._set_switch(pump_id, True)
                pump_running = True

        fancoil_water_ready = not buffer_control_configured or (
            pump_running and (return_temp >= ret_min or self._buffer_overheat)
        )
        any_fancoil_heating = False

        if not fancoil_water_ready:
            self._fancoil_group_ready = False
            for fc in fancoils:
                await self._apply_climate(fc, "off", None, "fc_hard_off", force=True, respect_cooling=False)
        else:
            just_became_ready = not self._fancoil_group_ready
            self._fancoil_group_ready = True

            for fc in fancoils:
                slot = slots[fc]
                is_frost = frost_info[fc]["frost"]
                win_paused = self._window_paused.get(fc, False)

                if self._buffer_overheat:
                    target = max(slot["temp"], 24.0)
                    await self._apply_climate(fc, "heat", target, "fc_overheat", force=True, respect_cooling=False)
                    any_fancoil_heating = True
                elif is_frost:
                    await self._apply_climate(fc, "heat", frost_temp, f"fc_frost:{frost_temp}", force=True, respect_cooling=False)
                    any_fancoil_heating = True
                elif win_paused:
                    await self._apply_climate(fc, "off", None, "fc_window_off", force=True, respect_cooling=False)
                elif slot["on"]:
                    source_temp = self._get_device_temperature(fc)
                    reached_room_target = (
                        self.schedule.get_device_config(fc).get("temperature_source") == "room"
                        and source_temp is not None
                        and source_temp >= slot["temp"]
                    )
                    if reached_room_target:
                        await self._apply_climate(
                            fc, "off", None, f"fc_room_target:{slot['slot_key']}",
                            force=just_became_ready, respect_cooling=False
                        )
                    else:
                        cmd_key = f"fc_sched:{slot['slot_key']}"
                        await self._apply_climate(
                            fc, "heat", slot["temp"], cmd_key, force=just_became_ready, respect_cooling=False
                        )
                        any_fancoil_heating = True
                else:
                    await self._apply_climate(fc, "off", None, f"fc_sched_off:{slot['slot_key']}", force=just_became_ready, respect_cooling=False)

        # 6. AC execution
        ac_mode_group = MODE_STANDBY
        allowed_pv_acs: set[str] = set()

        if self._buffer_overheat:
            ac_mode_group = MODE_BUFFER_OVERHEAT
            self._min_temp_active = False
        elif self._pure_pv_active:
            ac_mode_group = MODE_PURE_PV
            self._min_temp_active = False
            allowed_pv_acs = set(scheduled_acs[: max(1, self._pure_pv_stage)])
        elif self._battery_heating_active:
            ac_mode_group = MODE_BATTERY
            self._min_temp_active = False
        elif fancoil_water_ready and any_fancoil_heating:
            ac_mode_group = (
                MODE_FANCOIL if buffer_control_configured else MODE_SCHEDULED_CLIMATE
            )
            self._min_temp_active = False
        elif any_vacation or self._away_active:
            ac_mode_group = MODE_AWAY_ECO
            self._min_temp_active = False
        else:
            if not solar_features_enabled or is_mild_outside:
                ac_mode_group = MODE_BIVALENT_COMFORT
                self._min_temp_active = False
            else:
                if indoor_temp is not None:
                    if not self._min_temp_active and indoor_temp < indoor_min_temp:
                        self._min_temp_active = True
                    elif self._min_temp_active and indoor_temp >= (indoor_min_temp + 0.8):
                        self._min_temp_active = False
                ac_mode_group = MODE_MIN_TEMP_FALLBACK if self._min_temp_active else MODE_STANDBY

        any_ac_frost = False
        turned_on_count = 0

        for ac in acs:
            if self._is_climate_in_cooling(ac):
                continue

            slot = slots[ac]
            is_frost = frost_info[ac]["frost"]
            win_paused = self._window_paused.get(ac, False)

            ac_room_sensor = self.schedule.get_device_config(ac).get("room_temp_sensor")
            fc_handles_same_room_frost = (
                is_frost
                and fancoil_water_ready
                and bool(ac_room_sensor)
                and any(
                    self.schedule.get_device_config(fc).get("room_temp_sensor") == ac_room_sensor
                    for fc in fancoils
                )
            )

            want_on = False
            target_temp: float | None = None
            cmd_key = ""
            safety_bypass = False

            if self._buffer_overheat:
                want_on = False
                cmd_key = "ac_overheat_off"
                safety_bypass = True
            elif is_frost and not fc_handles_same_room_frost:
                want_on = True
                target_temp = frost_temp
                cmd_key = f"ac_frost:{frost_temp}"
                safety_bypass = True
                any_ac_frost = True
            elif win_paused:
                want_on = False
                cmd_key = "ac_window_off"
            elif ac_mode_group == MODE_PURE_PV:
                if ac in allowed_pv_acs:
                    want_on = True
                    target_temp = slot["temp"]
                    cmd_key = f"ac_pv:{slot['slot_key']}"
                else:
                    want_on = False
                    cmd_key = f"ac_pv_off:{slot['slot_key']}"
            elif ac_mode_group in (MODE_BATTERY, MODE_BIVALENT_COMFORT, MODE_MIN_TEMP_FALLBACK):
                if slot["on"]:
                    want_on = True
                    target_temp = slot["temp"]
                    cmd_key = f"ac_{ac_mode_group}:{slot['slot_key']}"
                else:
                    want_on = False
                    cmd_key = f"ac_sched_off:{slot['slot_key']}"
            elif ac_mode_group == MODE_AWAY_ECO:
                if slot["is_vacation"]:
                    want_on = slot["on"]
                    target_temp = slot["temp"]
                    cmd_key = f"ac_vac:{slot['slot_key']}"
                elif slot["on"]:
                    want_on = True
                    target_temp = min(slot["temp"], ac_away_target)
                    cmd_key = f"ac_away:{target_temp}:{slot['slot_key']}"
                else:
                    want_on = False
                    cmd_key = f"ac_away_off:{slot['slot_key']}"
            else:
                want_on = False
                cmd_key = f"ac_standby_off:{ac_mode_group}"

            if (
                want_on
                and not safety_bypass
                and self.schedule.get_device_config(ac).get("temperature_source") == "room"
            ):
                room_temp = self._get_device_temperature(ac)
                if room_temp is not None and target_temp is not None and room_temp >= target_temp:
                    want_on = False
                    cmd_key = f"ac_room_target:{target_temp}:{slot['slot_key']}"

            if not safety_bypass and not self._can_ac_change_state(ac, want_on, now, min_run_sec, min_off_sec):
                continue

            cur_st = self.hass.states.get(ac)
            was_heating = cur_st is not None and cur_st.state == "heat"
            if want_on and not was_heating and turned_on_count > 0 and ac_stagger_sec > 0:
                await asyncio.sleep(ac_stagger_sec)

            did_turn_on = await self._apply_climate(
                ac,
                "heat" if want_on else "off",
                target_temp,
                cmd_key,
                force=safety_bypass,
                respect_cooling=True,
            )

            if did_turn_on:
                self._ac_last_on_ts[ac] = time.monotonic()
                turned_on_count += 1
            elif not want_on and was_heating:
                self._ac_last_off_ts[ac] = time.monotonic()

        boiler_demand = False
        if boiler_switch:
            boiler_slot = slots[boiler_switch]
            boiler_temp = self._get_device_temperature(boiler_switch)
            boiler_frost = frost_info[boiler_switch]["frost"]
            boiler_state = self.hass.states.get(boiler_switch)
            boiler_is_on = boiler_state is not None and boiler_state.state == "on"
            target_temp = boiler_slot["temp"]
            below_target = (
                boiler_temp is not None
                and boiler_temp < (target_temp if boiler_is_on else target_temp - 0.3)
            )
            boiler_demand = bool(
                boiler_slot["enabled"]
                and not self._buffer_overheat
                and (
                    boiler_frost
                    or (
                        boiler_slot["on"]
                        and not self._window_paused.get(boiler_switch, False)
                        and below_target
                    )
                )
            )
            if boiler_temp is None:
                if not self._boiler_sensor_warning_logged:
                    _LOGGER.warning(
                        "Heat source switch %s has no available room temperature sensor; "
                        "keeping it off until a sensor is configured.",
                        boiler_switch,
                    )
                    self._boiler_sensor_warning_logged = True
            else:
                self._boiler_sensor_warning_logged = False
            await self._set_switch(boiler_switch, boiler_demand)

        if not buffer_control_configured and pump_id:
            pump_demand = boiler_demand or any_fancoil_heating
            await self._set_switch(pump_id, pump_demand)
            pump_running = pump_demand

        if boiler_demand and not climate_devices and ac_mode_group in (
            MODE_STANDBY,
            MODE_BIVALENT_COMFORT,
        ):
            self.current_mode = MODE_SCHEDULED_CLIMATE
        elif any_ac_frost and ac_mode_group == MODE_STANDBY:
            self.current_mode = MODE_FROST_ONLY
        else:
            self.current_mode = ac_mode_group

        await self._async_persist_runtime()

        return self._build_status(
            slots, frost_info, buffer_temp, return_temp, indoor_temp, outdoor_temp,
            pv_watts, load_watts, soc, current_pv_pct, buffer_delta_t,
            pump_running, any_fancoil_heating, cycle_week, cycle_day, active_special,
            sensor_fault=False,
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
    ) -> dict[str, Any]:
        devices_live = {}
        for dev_id, slot in slots.items():
            st = self.hass.states.get(dev_id)
            devices_live[dev_id] = {
                "friendly_name": st.attributes.get("friendly_name", dev_id) if st else dev_id,
                "type": self.schedule.get_device_config(dev_id).get("type", "unknown"),
                "hvac_mode": st.state if st else "unavailable",
                "current_target": st.attributes.get("temperature") if st else None,
                "temperature_source": self.schedule.get_device_config(dev_id).get(
                    "temperature_source", "thermostat"
                ),
                "device_temperature": self._get_device_temperature(dev_id),
                "enabled": slot["enabled"],
                "scheduled_on": slot["on"],
                "scheduled_temp": slot["temp"],
                "source": slot["source"],
                "frost_active": frost_info.get(dev_id, {}).get("frost", False),
                "room_temp": frost_info.get(dev_id, {}).get("temp"),
                "room_sensor_fault": frost_info.get(dev_id, {}).get("fault", False),
                "window_paused": self._window_paused.get(dev_id, False),
                "cooling_protected": self._is_climate_in_cooling(dev_id),
            }

        return {
            "mode": self.current_mode,
            "automation_enabled": self.automation_enabled,
            "auto_away_enabled": self.auto_away_enabled,
            "away_active": self._away_active,
            "pure_pv_active": self._pure_pv_active,
            "pure_pv_stage": self._pure_pv_stage,
            "battery_can_discharge": self._battery_can_discharge,
            "battery_heating_active": self._battery_heating_active,
            "buffer_overheat": self._buffer_overheat,
            "summer_standby": self._summer_standby,
            "sensor_fault": sensor_fault,
            "pump_running": pump_running,
            "fancoil_active": fancoil_active,
            "frost_any_active": any(v.get("frost") for v in frost_info.values()),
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
            "buffer_min_since_stop": self._buffer_min_since_stop,
            "cycle_week": cycle_week,
            "cycle_day": cycle_day,
            "active_special": active_special["name"] if active_special else None,
            "active_template_id": self.active_template_id,
            "active_template_name": (
                self.schedule.data.get("templates", {})
                .get(self.active_template_id, {})
                .get("name")
                if self.active_template_id
                else None
            ),
            "devices": devices_live,
        }
