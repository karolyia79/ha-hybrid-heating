"""Modular 3-step Config and Options Flow for Hybrid Heating Controller."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from .const import *


def _opt_entity(key: str, defaults: dict, cfg_obj: selector.EntitySelectorConfig):
    val = defaults.get(key)
    if val not in (None, "", []):
        return {vol.Optional(key, description={"suggested_value": val}): selector.EntitySelector(cfg_obj)}
    return {vol.Optional(key): selector.EntitySelector(cfg_obj)}


def _build_subsystems_schema(defaults: dict) -> vol.Schema:
    subs = infer_subsystems(defaults) if defaults else {
        CONF_HAS_BUFFER: True,
        CONF_HAS_FANCOILS: True,
        CONF_HAS_ACS: True,
        CONF_HAS_PV: False,
        CONF_HAS_BATTERY: False,
        CONF_HAS_SOLAR_THERMAL: False,
        CONF_HAS_A2W: False,
        CONF_HAS_GAS: False,
    }
    return vol.Schema({
        vol.Optional(CONF_HAS_BUFFER, default=subs[CONF_HAS_BUFFER]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_FANCOILS, default=subs[CONF_HAS_FANCOILS]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_ACS, default=subs[CONF_HAS_ACS]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_PV, default=subs[CONF_HAS_PV]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_BATTERY, default=subs[CONF_HAS_BATTERY]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_SOLAR_THERMAL, default=subs[CONF_HAS_SOLAR_THERMAL]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_A2W, default=subs[CONF_HAS_A2W]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_GAS, default=subs[CONF_HAS_GAS]): selector.BooleanSelector(),
    })


def _build_entities_schema(defaults: dict, subs: dict[str, bool]) -> vol.Schema:
    fields: dict = {}

    if subs.get(CONF_HAS_BUFFER):
        fields.update(_opt_entity(CONF_BUFFER_TEMP, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_RETURN_TEMP, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_PUMP_SWITCH, defaults, selector.EntitySelectorConfig(domain=["switch", "input_boolean"])))
    elif subs.get(CONF_HAS_FANCOILS):
        fields.update(_opt_entity(CONF_RETURN_TEMP, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_PUMP_SWITCH, defaults, selector.EntitySelectorConfig(domain=["switch", "input_boolean"])))

    if subs.get(CONF_HAS_FANCOILS):
        fields.update(_opt_entity(CONF_FANCOILS, defaults, selector.EntitySelectorConfig(domain="climate", multiple=True)))

    if subs.get(CONF_HAS_ACS):
        fields.update(_opt_entity(CONF_ACS, defaults, selector.EntitySelectorConfig(domain="climate", multiple=True)))

    if subs.get(CONF_HAS_SOLAR_THERMAL):
        fields[vol.Required(CONF_SOLAR_THERMAL_COUPLING, default=defaults.get(CONF_SOLAR_THERMAL_COUPLING, DEFAULT_SOLAR_THERMAL_COUPLING))] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=COUPLING_MODES, translation_key="coupling_mode")
        )
        fields.update(_opt_entity(CONF_SOLAR_THERMAL_FLOW, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_SOLAR_THERMAL_RETURN, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_SOLAR_THERMAL_PUMP, defaults, selector.EntitySelectorConfig(domain=["switch", "input_boolean"])))
        fields.update(_opt_entity(CONF_SOLAR_THERMAL_BUFFER, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))

    if subs.get(CONF_HAS_A2W):
        fields[vol.Required(CONF_A2W_COUPLING, default=defaults.get(CONF_A2W_COUPLING, DEFAULT_A2W_COUPLING))] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=COUPLING_MODES, translation_key="coupling_mode")
        )
        fields.update(_opt_entity(CONF_A2W_CLIMATE, defaults, selector.EntitySelectorConfig(domain="climate")))
        fields.update(_opt_entity(CONF_A2W_SWITCH, defaults, selector.EntitySelectorConfig(domain=["switch", "input_boolean", "valve"])))
        fields.update(_opt_entity(CONF_A2W_FLOW, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_A2W_RETURN, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_A2W_BUFFER, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_A2W_POWER, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="power")))

    if subs.get(CONF_HAS_GAS):
        fields[vol.Required(CONF_GAS_COUPLING, default=defaults.get(CONF_GAS_COUPLING, DEFAULT_GAS_COUPLING))] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=COUPLING_MODES, translation_key="coupling_mode")
        )
        fields.update(_opt_entity(CONF_GAS_CLIMATE, defaults, selector.EntitySelectorConfig(domain="climate")))
        fields.update(_opt_entity(CONF_GAS_SWITCH, defaults, selector.EntitySelectorConfig(domain=["switch", "input_boolean", "valve"])))
        fields.update(_opt_entity(CONF_GAS_FLOW, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_GAS_RETURN, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
        fields.update(_opt_entity(CONF_GAS_BUFFER, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))

    if subs.get(CONF_HAS_PV):
        fields.update(_opt_entity(CONF_PV_POWER, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="power")))
        fields.update(_opt_entity(CONF_LOAD_POWER, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="power")))

    if subs.get(CONF_HAS_BATTERY):
        fields.update(_opt_entity(CONF_BATTERY_SOC, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="battery")))
        fields.update(_opt_entity(CONF_BATTERY_POWER, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="power")))

    fields.update(_opt_entity(CONF_INDOOR_TEMP, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="temperature")))
    fields.update(_opt_entity(CONF_INDOOR_HUMIDITY, defaults, selector.EntitySelectorConfig(domain="sensor", device_class="humidity")))
    fields.update(_opt_entity(
        CONF_OUTDOOR_TEMP, defaults,
        selector.EntitySelectorConfig(
            filter=[
                selector.EntityFilterSelectorConfig(domain="sensor", device_class="temperature"),
                selector.EntityFilterSelectorConfig(domain="weather"),
            ]
        ),
    ))
    fields.update(_opt_entity(CONF_PRESENCE_ENTITY, defaults, selector.EntitySelectorConfig(domain=["zone", "person", "binary_sensor", "input_boolean"])))
    fields.update(_opt_entity(CONF_LEGACY_AUTOMATIONS, defaults, selector.EntitySelectorConfig(domain="automation", multiple=True)))

    return vol.Schema(fields)


def _clamp_int(val, lo: int, hi: int, default: int) -> int:
    try:
        return min(hi, max(lo, int(float(val))))
    except (TypeError, ValueError):
        return default


def _build_params_schema(defaults: dict, subs: dict[str, bool]) -> vol.Schema:
    fields: dict = {}

    if subs.get(CONF_HAS_BUFFER):
        fields[vol.Required(CONF_BUFFER_MIN, default=defaults.get(CONF_BUFFER_MIN, DEFAULT_BUFFER_MIN))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=25, max=65, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_BUFFER_MAX_SAFETY, default=defaults.get(CONF_BUFFER_MAX_SAFETY, DEFAULT_BUFFER_MAX_SAFETY))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=60, max=95, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_FIRE_REMINDER_ENABLED, default=defaults.get(CONF_FIRE_REMINDER_ENABLED, True))] = selector.BooleanSelector()
        fields[vol.Required(CONF_FIRE_REMINDER_BUFFER_TEMP, default=defaults.get(CONF_FIRE_REMINDER_BUFFER_TEMP, DEFAULT_FIRE_REMINDER_BUFFER_TEMP))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=35, max=65, step=1.0, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_FIRE_REMINDER_START_HOUR, default=defaults.get(CONF_FIRE_REMINDER_START_HOUR, DEFAULT_FIRE_REMINDER_START_HOUR))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=23, step=1, unit_of_measurement="h", mode="slider")
        )
        fields[vol.Required(CONF_FIRE_REMINDER_END_HOUR, default=defaults.get(CONF_FIRE_REMINDER_END_HOUR, DEFAULT_FIRE_REMINDER_END_HOUR))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=23, step=1, unit_of_measurement="h", mode="slider")
        )
        fields[vol.Required(CONF_FIRE_REMINDER_MUTE_SOLAR, default=defaults.get(CONF_FIRE_REMINDER_MUTE_SOLAR, DEFAULT_FIRE_REMINDER_MUTE_SOLAR))] = selector.BooleanSelector()
        fields[vol.Required(CONF_FIRE_REMINDER_DYING_FIRE, default=defaults.get(CONF_FIRE_REMINDER_DYING_FIRE, DEFAULT_FIRE_REMINDER_DYING_FIRE))] = selector.BooleanSelector()

    if subs.get(CONF_HAS_BUFFER) or subs.get(CONF_HAS_FANCOILS):
        fields[vol.Required(CONF_RETURN_MIN, default=defaults.get(CONF_RETURN_MIN, DEFAULT_RETURN_MIN))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=20, max=50, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_PUMP_AUTO_SHUTOFF, default=defaults.get(CONF_PUMP_AUTO_SHUTOFF, DEFAULT_PUMP_AUTO_SHUTOFF))] = selector.BooleanSelector()
        fields[vol.Required(CONF_PUMP_ANTISEIZE, default=defaults.get(CONF_PUMP_ANTISEIZE, True))] = selector.BooleanSelector()

    if subs.get(CONF_HAS_SOLAR_THERMAL):
        fields[vol.Required(CONF_SOLAR_THERMAL_START_DELTA, default=defaults.get(CONF_SOLAR_THERMAL_START_DELTA, DEFAULT_SOLAR_THERMAL_START_DELTA))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=2.0, max=20.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_SOLAR_THERMAL_STOP_DELTA, default=defaults.get(CONF_SOLAR_THERMAL_STOP_DELTA, DEFAULT_SOLAR_THERMAL_STOP_DELTA))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.5, max=10.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_SOLAR_THERMAL_MAX_TEMP, default=defaults.get(CONF_SOLAR_THERMAL_MAX_TEMP, DEFAULT_SOLAR_THERMAL_MAX_TEMP))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=50.0, max=95.0, step=1.0, unit_of_measurement="°C", mode="slider")
        )

    if subs.get(CONF_HAS_A2W):
        fields[vol.Required(CONF_A2W_BIVALENT, default=defaults.get(CONF_A2W_BIVALENT, DEFAULT_A2W_BIVALENT))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=-20.0, max=10.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_A2W_BUFFER_TARGET, default=defaults.get(CONF_A2W_BUFFER_TARGET, DEFAULT_A2W_BUFFER_TARGET))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=30.0, max=60.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_A2W_PV_BOOST_DELTA, default=defaults.get(CONF_A2W_PV_BOOST_DELTA, DEFAULT_A2W_PV_BOOST_DELTA))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.0, max=15.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_A2W_COOLING_ENABLED, default=defaults.get(CONF_A2W_COOLING_ENABLED, DEFAULT_A2W_COOLING_ENABLED))] = selector.BooleanSelector()
        fields[vol.Required(CONF_A2W_COOL_MIN_FLOW, default=defaults.get(CONF_A2W_COOL_MIN_FLOW, DEFAULT_A2W_COOL_MIN_FLOW))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=7.0, max=22.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_A2W_DEW_POINT_MARGIN, default=defaults.get(CONF_A2W_DEW_POINT_MARGIN, DEFAULT_A2W_DEW_POINT_MARGIN))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.5, max=6.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )

    if subs.get(CONF_HAS_GAS):
        fields[vol.Required(CONF_GAS_BUFFER_MIN, default=defaults.get(CONF_GAS_BUFFER_MIN, DEFAULT_GAS_BUFFER_MIN))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=30.0, max=70.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_GAS_BUFFER_MAX, default=defaults.get(CONF_GAS_BUFFER_MAX, DEFAULT_GAS_BUFFER_MAX))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=35.0, max=80.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )

    heat_source_count = sum(bool(subs.get(k)) for k in (CONF_HAS_BUFFER, CONF_HAS_A2W, CONF_HAS_ACS, CONF_HAS_GAS))
    if heat_source_count >= 2:
        fields[vol.Required(CONF_PRIORITY_MILD, default=defaults.get(CONF_PRIORITY_MILD, DEFAULT_PRIORITY_MILD))] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=PRIO_MILD_OPTIONS, translation_key="priority_mild")
        )
        fields[vol.Required(CONF_PRIORITY_COLD, default=defaults.get(CONF_PRIORITY_COLD, DEFAULT_PRIORITY_COLD))] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=PRIO_COLD_OPTIONS, translation_key="priority_cold")
        )

    if subs.get(CONF_HAS_PV):
        fields[vol.Required(CONF_PV_COVERAGE_PCT, default=defaults.get(CONF_PV_COVERAGE_PCT, DEFAULT_PV_COVERAGE_PCT))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=40, max=150, step=5, unit_of_measurement="%", mode="slider")
        )
        fields[vol.Required(CONF_AC_UNIT_WATTS, default=defaults.get(CONF_AC_UNIT_WATTS, DEFAULT_AC_UNIT_WATTS))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=200, max=3500, step=50, unit_of_measurement="W", mode="slider")
        )
        fields[vol.Required(CONF_PV_START_DELAY, default=defaults.get(CONF_PV_START_DELAY, DEFAULT_PV_START_DELAY))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=30, max=900, step=30, unit_of_measurement="s", mode="slider")
        )
        fields[vol.Required(CONF_PV_STOP_DELAY, default=defaults.get(CONF_PV_STOP_DELAY, DEFAULT_PV_STOP_DELAY))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=60, max=1800, step=30, unit_of_measurement="s", mode="slider")
        )

    if subs.get(CONF_HAS_BATTERY):
        fields[vol.Required(CONF_SOC_START, default=defaults.get(CONF_SOC_START, DEFAULT_SOC_START))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=20, max=98, step=1, unit_of_measurement="%", mode="slider")
        )
        fields[vol.Required(CONF_SOC_STOP, default=defaults.get(CONF_SOC_STOP, DEFAULT_SOC_STOP))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=10, max=90, step=1, unit_of_measurement="%", mode="slider")
        )

    if (subs.get(CONF_HAS_PV) or subs.get(CONF_HAS_BATTERY)) and (subs.get(CONF_HAS_BUFFER) or subs.get(CONF_HAS_FANCOILS)):
        fields[vol.Required(CONF_SOLAR_PAUSES_FANCOIL, default=defaults.get(CONF_SOLAR_PAUSES_FANCOIL, True))] = selector.BooleanSelector()
        fields[vol.Required(CONF_BUFFER_PRIORITY_OVER_BATTERY, default=defaults.get(CONF_BUFFER_PRIORITY_OVER_BATTERY, DEFAULT_BUFFER_PRIORITY_OVER_BATTERY))] = selector.BooleanSelector()
        fields[vol.Required(CONF_PV_ALLOW_PARTIAL_STAGING, default=defaults.get(CONF_PV_ALLOW_PARTIAL_STAGING, DEFAULT_PV_ALLOW_PARTIAL_STAGING))] = selector.BooleanSelector()
        fields[vol.Required(CONF_PV_WAIT_BATTERY_RECHARGE, default=defaults.get(CONF_PV_WAIT_BATTERY_RECHARGE, DEFAULT_PV_WAIT_BATTERY_RECHARGE))] = selector.BooleanSelector()
        fields[vol.Required(CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED, default=defaults.get(CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED, DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED))] = selector.BooleanSelector()
        fields[vol.Required(CONF_SOLAR_PAUSE_MIN_OUTDOOR_TEMP, default=defaults.get(CONF_SOLAR_PAUSE_MIN_OUTDOOR_TEMP, DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_TEMP))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=-20.0, max=10.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )

    if subs.get(CONF_HAS_ACS):
        fields[vol.Required(CONF_AC_STAGGER_SEC, default=defaults.get(CONF_AC_STAGGER_SEC, DEFAULT_AC_STAGGER_SEC))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=30, step=1, unit_of_measurement="s", mode="slider")
        )
        fields[vol.Required(CONF_OUTDOOR_BIVALENT, default=defaults.get(CONF_OUTDOOR_BIVALENT, DEFAULT_OUTDOOR_BIVALENT))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=-15, max=15, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_INDOOR_MIN_TEMP, default=defaults.get(CONF_INDOOR_MIN_TEMP, DEFAULT_INDOOR_MIN_TEMP))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=16, max=25, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_AC_MIN_RUN_MIN, default=defaults.get(CONF_AC_MIN_RUN_MIN, DEFAULT_AC_MIN_RUN_MIN))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=60, step=1, unit_of_measurement="min", mode="slider")
        )
        fields[vol.Required(CONF_AC_MIN_OFF_MIN, default=defaults.get(CONF_AC_MIN_OFF_MIN, DEFAULT_AC_MIN_OFF_MIN))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=60, step=1, unit_of_measurement="min", mode="slider")
        )
        fields[vol.Required(CONF_DYNAMIC_AC_CALIBRATION, default=defaults.get(CONF_DYNAMIC_AC_CALIBRATION, False))] = selector.BooleanSelector()
        fields[vol.Required(CONF_DYNAMIC_AC_CALIB_MODE, default=defaults.get(CONF_DYNAMIC_AC_CALIB_MODE, DEFAULT_DYNAMIC_AC_CALIB_MODE))] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=CALIB_MODES, translation_key="dynamic_ac_calib_mode")
        )
        fields[vol.Required(CONF_DYNAMIC_AC_CALIB_INTERVAL_MIN, default=_clamp_int(defaults.get(CONF_DYNAMIC_AC_CALIB_INTERVAL_MIN, DEFAULT_DYNAMIC_AC_CALIB_INTERVAL_MIN), 1, 60, DEFAULT_DYNAMIC_AC_CALIB_INTERVAL_MIN))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=1, max=60, step=1, unit_of_measurement="min", mode="slider")
        )
        fields[vol.Required(CONF_NIGHT_FAN_ENABLED, default=defaults.get(CONF_NIGHT_FAN_ENABLED, False))] = selector.BooleanSelector()
        fields[vol.Required(CONF_AWAY_START_HOUR, default=defaults.get(CONF_AWAY_START_HOUR, DEFAULT_AWAY_START_HOUR))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=12, max=23, step=1, unit_of_measurement="h", mode="slider")
        )
        if subs.get(CONF_HAS_BUFFER):
            fields[vol.Required(CONF_AWAY_BUFFER_DELTA, default=defaults.get(CONF_AWAY_BUFFER_DELTA, DEFAULT_AWAY_BUFFER_DELTA))] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=0.5, max=10.0, step=0.5, unit_of_measurement="°C", mode="slider")
            )
        fields[vol.Required(CONF_AC_AWAY_TARGET, default=defaults.get(CONF_AC_AWAY_TARGET, DEFAULT_AC_AWAY_TARGET))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=16, max=22, step=0.5, unit_of_measurement="°C", mode="slider")
        )
        fields[vol.Required(CONF_AWAY_ONLY_BELOW_BIVALENT, default=defaults.get(CONF_AWAY_ONLY_BELOW_BIVALENT, False))] = selector.BooleanSelector()

    if subs.get(CONF_HAS_ACS) or subs.get(CONF_HAS_A2W):
        fields[vol.Required(CONF_AUTO_SUMMER_COOLING, default=defaults.get(CONF_AUTO_SUMMER_COOLING, DEFAULT_AUTO_SUMMER_COOLING))] = selector.BooleanSelector()
        fields[vol.Required(CONF_COOLING_OUTDOOR_START, default=defaults.get(CONF_COOLING_OUTDOOR_START, DEFAULT_COOLING_OUTDOOR_START))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=18.0, max=35.0, step=0.5, unit_of_measurement="°C", mode="slider")
        )

    fields[vol.Required(CONF_FROST_TEMP, default=defaults.get(CONF_FROST_TEMP, DEFAULT_FROST_TEMP))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=16.0, max=22.0, step=0.5, unit_of_measurement="°C", mode="slider")
    )
    fields[vol.Required(CONF_MANUAL_OVERRIDE_MIN, default=_clamp_int(defaults.get(CONF_MANUAL_OVERRIDE_MIN, DEFAULT_MANUAL_OVERRIDE_MIN), 0, 480, DEFAULT_MANUAL_OVERRIDE_MIN))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=0, max=480, step=15, unit_of_measurement="min", mode="slider")
    )
    fields[vol.Required(CONF_STARTUP_GRACE_SEC, default=_clamp_int(defaults.get(CONF_STARTUP_GRACE_SEC, DEFAULT_STARTUP_GRACE_SEC), 0, 600, DEFAULT_STARTUP_GRACE_SEC))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=0, max=600, step=15, unit_of_measurement="s", mode="slider")
    )
    fields[vol.Required(CONF_CLEAR_OVERRIDES_ON_RESTART, default=defaults.get(CONF_CLEAR_OVERRIDES_ON_RESTART, DEFAULT_CLEAR_OVERRIDES_ON_RESTART))] = selector.BooleanSelector()
    fields[vol.Required(CONF_OVERRIDE_MIN_TEMP, default=defaults.get(CONF_OVERRIDE_MIN_TEMP, DEFAULT_OVERRIDE_MIN_TEMP))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=16.0, max=22.0, step=0.5, unit_of_measurement="°C", mode="slider")
    )
    fields[vol.Required(CONF_OVERRIDE_MAX_TEMP, default=defaults.get(CONF_OVERRIDE_MAX_TEMP, DEFAULT_OVERRIDE_MAX_TEMP))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=20.0, max=30.0, step=0.5, unit_of_measurement="°C", mode="slider")
    )
    fields[vol.Required(CONF_WINDOW_DELAY_SEC, default=_clamp_int(defaults.get(CONF_WINDOW_DELAY_SEC, DEFAULT_WINDOW_OPEN_DELAY_SEC), 0, 600, DEFAULT_WINDOW_OPEN_DELAY_SEC))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=0, max=600, step=5, unit_of_measurement="s", mode="slider")
    )
    fields[vol.Required(CONF_WINDOW_CLOSE_DELAY_SEC, default=_clamp_int(defaults.get(CONF_WINDOW_CLOSE_DELAY_SEC, DEFAULT_WINDOW_CLOSE_DELAY_SEC), 0, 600, DEFAULT_WINDOW_CLOSE_DELAY_SEC))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=0, max=600, step=5, unit_of_measurement="s", mode="slider")
    )
    fields[vol.Required(CONF_SUMMER_CUTOFF, default=defaults.get(CONF_SUMMER_CUTOFF, DEFAULT_SUMMER_CUTOFF))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=12, max=28, step=0.5, unit_of_measurement="°C", mode="slider")
    )
    fields[vol.Required(CONF_RESTORE_LEGACY_ON_PAUSE, default=defaults.get(CONF_RESTORE_LEGACY_ON_PAUSE, True))] = selector.BooleanSelector()
    fields[vol.Required(CONF_PAUSE_BEHAVIOR, default=defaults.get(CONF_PAUSE_BEHAVIOR, PAUSE_BEHAVIOR_ONLY))] = selector.SelectSelector(
        selector.SelectSelectorConfig(options=PAUSE_BEHAVIORS, translation_key="pause_behavior")
    )
    fields[vol.Required(CONF_DRY_RUN, default=defaults.get(CONF_DRY_RUN, False))] = selector.BooleanSelector()
    fields[vol.Required(CONF_ENABLE_DIAGNOSTICS, default=defaults.get(CONF_ENABLE_DIAGNOSTICS, False))] = selector.BooleanSelector()

    return vol.Schema(fields)


def _merge_entity_step(base: dict, user_input: dict, subs: dict[str, bool]) -> dict:
    merged = dict(base)
    always_opt = [CONF_INDOOR_TEMP, CONF_INDOOR_HUMIDITY, CONF_OUTDOOR_TEMP, CONF_PRESENCE_ENTITY]
    cond_map = {
        CONF_BUFFER_TEMP: subs.get(CONF_HAS_BUFFER),
        CONF_RETURN_TEMP: subs.get(CONF_HAS_BUFFER) or subs.get(CONF_HAS_FANCOILS),
        CONF_PUMP_SWITCH: subs.get(CONF_HAS_BUFFER) or subs.get(CONF_HAS_FANCOILS),
        CONF_PV_POWER: subs.get(CONF_HAS_PV),
        CONF_LOAD_POWER: subs.get(CONF_HAS_PV),
        CONF_BATTERY_SOC: subs.get(CONF_HAS_BATTERY),
        CONF_BATTERY_POWER: subs.get(CONF_HAS_BATTERY),
        CONF_SOLAR_THERMAL_FLOW: subs.get(CONF_HAS_SOLAR_THERMAL),
        CONF_SOLAR_THERMAL_RETURN: subs.get(CONF_HAS_SOLAR_THERMAL),
        CONF_SOLAR_THERMAL_PUMP: subs.get(CONF_HAS_SOLAR_THERMAL),
        CONF_SOLAR_THERMAL_BUFFER: subs.get(CONF_HAS_SOLAR_THERMAL),
        CONF_A2W_CLIMATE: subs.get(CONF_HAS_A2W),
        CONF_A2W_SWITCH: subs.get(CONF_HAS_A2W),
        CONF_A2W_FLOW: subs.get(CONF_HAS_A2W),
        CONF_A2W_RETURN: subs.get(CONF_HAS_A2W),
        CONF_A2W_BUFFER: subs.get(CONF_HAS_A2W),
        CONF_A2W_POWER: subs.get(CONF_HAS_A2W),
        CONF_GAS_CLIMATE: subs.get(CONF_HAS_GAS),
        CONF_GAS_SWITCH: subs.get(CONF_HAS_GAS),
        CONF_GAS_FLOW: subs.get(CONF_HAS_GAS),
        CONF_GAS_RETURN: subs.get(CONF_HAS_GAS),
        CONF_GAS_BUFFER: subs.get(CONF_HAS_GAS),
    }

    for k in always_opt:
        merged[k] = user_input.get(k)

    for k, active in cond_map.items():
        if k in user_input:
            merged[k] = user_input[k]
        elif active:
            merged[k] = None

    for k in (CONF_SOLAR_THERMAL_COUPLING, CONF_A2W_COUPLING, CONF_GAS_COUPLING):
        if k in user_input:
            merged[k] = user_input[k]

    merged[CONF_FANCOILS] = list(user_input.get(CONF_FANCOILS, [])) if subs.get(CONF_HAS_FANCOILS) else []
    merged[CONF_ACS] = list(user_input.get(CONF_ACS, [])) if subs.get(CONF_HAS_ACS) else []
    merged[CONF_LEGACY_AUTOMATIONS] = list(user_input.get(CONF_LEGACY_AUTOMATIONS, []))
    return merged


def _validate_params(user_input: dict, subs: dict[str, bool]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if subs.get(CONF_HAS_BATTERY) and float(user_input[CONF_SOC_STOP]) >= float(user_input[CONF_SOC_START]):
        errors[CONF_SOC_STOP] = "soc_stop_must_be_lower"
    if subs.get(CONF_HAS_SOLAR_THERMAL) and float(user_input[CONF_SOLAR_THERMAL_STOP_DELTA]) >= float(user_input[CONF_SOLAR_THERMAL_START_DELTA]):
        errors[CONF_SOLAR_THERMAL_STOP_DELTA] = "solar_stop_must_be_lower"
    if subs.get(CONF_HAS_GAS) and float(user_input[CONF_GAS_BUFFER_MIN]) >= float(user_input[CONF_GAS_BUFFER_MAX]):
        errors[CONF_GAS_BUFFER_MIN] = "gas_min_must_be_lower"
    if float(user_input[CONF_FROST_TEMP]) < 16.0:
        errors[CONF_FROST_TEMP] = "frost_min_16"
    if float(user_input[CONF_OVERRIDE_MIN_TEMP]) >= float(user_input[CONF_OVERRIDE_MAX_TEMP]):
        errors[CONF_OVERRIDE_MIN_TEMP] = "override_min_must_be_lower"
    return errors


class HybridHeatingConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Three-step modular config flow: 1) Subsystems, 2) Entities, 3) Parameters."""

    VERSION = 1

    def __init__(self):
        self._data: dict = {}

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        return await self.async_step_subsystems(user_input)

    async def async_step_subsystems(self, user_input=None):
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_entities()
        return self.async_show_form(step_id="subsystems", data_schema=_build_subsystems_schema({}))

    async def async_step_entities(self, user_input=None):
        subs = infer_subsystems(self._data)
        if user_input is not None:
            self._data = _merge_entity_step(self._data, user_input, subs)
            return await self.async_step_params()
        return self.async_show_form(step_id="entities", data_schema=_build_entities_schema(self._data, subs))

    async def async_step_params(self, user_input=None):
        subs = infer_subsystems(self._data)
        errors = {}
        if user_input is not None:
            errors = _validate_params(user_input, subs)
            if not errors:
                self._data.update(user_input)
                return self.async_create_entry(title="Hybrid Heating Controller", data=self._data)
        return self.async_show_form(
            step_id="params",
            data_schema=_build_params_schema(user_input or self._data, subs),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return HybridHeatingOptionsFlow()


class HybridHeatingOptionsFlow(config_entries.OptionsFlow):
    """Three-step options flow matching the setup wizard."""

    def __init__(self):
        self._pending: dict = {}

    async def async_step_init(self, user_input=None):
        return await self.async_step_subsystems(user_input)

    async def async_step_subsystems(self, user_input=None):
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            self._pending = {**current, **user_input}
            return await self.async_step_entities()
        return self.async_show_form(step_id="subsystems", data_schema=_build_subsystems_schema(current))

    async def async_step_entities(self, user_input=None):
        subs = infer_subsystems(self._pending)
        if user_input is not None:
            self._pending = _merge_entity_step(self._pending, user_input, subs)
            return await self.async_step_params()
        return self.async_show_form(step_id="entities", data_schema=_build_entities_schema(self._pending, subs))

    async def async_step_params(self, user_input=None):
        subs = infer_subsystems(self._pending)
        errors = {}
        if user_input is not None:
            errors = _validate_params(user_input, subs)
            if not errors:
                merged = {**self._pending, **user_input}
                return self.async_create_entry(title="", data=merged)
        return self.async_show_form(
            step_id="params",
            data_schema=_build_params_schema(user_input or self._pending, subs),
            errors=errors,
        )
