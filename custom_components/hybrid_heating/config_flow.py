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
    }
    return vol.Schema({
        vol.Optional(CONF_HAS_BUFFER, default=subs[CONF_HAS_BUFFER]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_FANCOILS, default=subs[CONF_HAS_FANCOILS]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_ACS, default=subs[CONF_HAS_ACS]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_PV, default=subs[CONF_HAS_PV]): selector.BooleanSelector(),
        vol.Optional(CONF_HAS_BATTERY, default=subs[CONF_HAS_BATTERY]): selector.BooleanSelector(),
    })


def _build_entities_schema(defaults: dict, subs: dict[str, bool]) -> vol.Schema:
    fields: dict = {}

    if subs.get(CONF_HAS_BUFFER):
        fields.update(_opt_entity(
            CONF_BUFFER_TEMP, defaults,
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature"),
        ))
        fields.update(_opt_entity(
            CONF_RETURN_TEMP, defaults,
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature"),
        ))
        fields.update(_opt_entity(
            CONF_PUMP_SWITCH, defaults,
            selector.EntitySelectorConfig(domain=["switch", "input_boolean"]),
        ))
    elif subs.get(CONF_HAS_FANCOILS):
        fields.update(_opt_entity(
            CONF_RETURN_TEMP, defaults,
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature"),
        ))
        fields.update(_opt_entity(
            CONF_PUMP_SWITCH, defaults,
            selector.EntitySelectorConfig(domain=["switch", "input_boolean"]),
        ))

    if subs.get(CONF_HAS_FANCOILS):
        fields.update(_opt_entity(
            CONF_FANCOILS, defaults,
            selector.EntitySelectorConfig(domain="climate", multiple=True),
        ))

    if subs.get(CONF_HAS_ACS):
        fields.update(_opt_entity(
            CONF_ACS, defaults,
            selector.EntitySelectorConfig(domain="climate", multiple=True),
        ))

    if subs.get(CONF_HAS_PV):
        fields.update(_opt_entity(
            CONF_PV_POWER, defaults,
            selector.EntitySelectorConfig(domain="sensor", device_class="power"),
        ))
        fields.update(_opt_entity(
            CONF_LOAD_POWER, defaults,
            selector.EntitySelectorConfig(domain="sensor", device_class="power"),
        ))

    if subs.get(CONF_HAS_BATTERY):
        fields.update(_opt_entity(
            CONF_BATTERY_SOC, defaults,
            selector.EntitySelectorConfig(domain="sensor", device_class="battery"),
        ))

    fields.update(_opt_entity(
        CONF_INDOOR_TEMP, defaults,
        selector.EntitySelectorConfig(domain="sensor", device_class="temperature"),
    ))
    fields.update(_opt_entity(
        CONF_OUTDOOR_TEMP, defaults,
        selector.EntitySelectorConfig(
            filter=[
                selector.EntityFilterSelectorConfig(domain="sensor", device_class="temperature"),
                selector.EntityFilterSelectorConfig(domain="weather"),
            ]
        ),
    ))
    fields.update(_opt_entity(
        CONF_PRESENCE_ENTITY, defaults,
        selector.EntitySelectorConfig(domain=["zone", "person", "binary_sensor", "input_boolean"]),
    ))
    fields.update(_opt_entity(
        CONF_LEGACY_AUTOMATIONS, defaults,
        selector.EntitySelectorConfig(domain="automation", multiple=True),
    ))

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

    # General settings
    fields[vol.Required(CONF_FROST_TEMP, default=defaults.get(CONF_FROST_TEMP, DEFAULT_FROST_TEMP))] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=16.0, max=22.0, step=0.5, unit_of_measurement="°C", mode="slider")
    )
    fields[vol.Required(
        CONF_MANUAL_OVERRIDE_MIN,
        default=_clamp_int(defaults.get(CONF_MANUAL_OVERRIDE_MIN, DEFAULT_MANUAL_OVERRIDE_MIN), 0, 480, DEFAULT_MANUAL_OVERRIDE_MIN),
    )] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=0, max=480, step=15, unit_of_measurement="min", mode="slider")
    )
    fields[vol.Required(
        CONF_WINDOW_DELAY_SEC,
        default=_clamp_int(defaults.get(CONF_WINDOW_DELAY_SEC, DEFAULT_WINDOW_OPEN_DELAY_SEC), 0, 600, DEFAULT_WINDOW_OPEN_DELAY_SEC),
    )] = selector.NumberSelector(
        selector.NumberSelectorConfig(min=0, max=600, step=5, unit_of_measurement="s", mode="slider")
    )
    fields[vol.Required(
        CONF_WINDOW_CLOSE_DELAY_SEC,
        default=_clamp_int(defaults.get(CONF_WINDOW_CLOSE_DELAY_SEC, DEFAULT_WINDOW_CLOSE_DELAY_SEC), 0, 600, DEFAULT_WINDOW_CLOSE_DELAY_SEC),
    )] = selector.NumberSelector(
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
    single_keys = [
        CONF_BUFFER_TEMP, CONF_RETURN_TEMP, CONF_PUMP_SWITCH,
        CONF_PV_POWER, CONF_LOAD_POWER, CONF_BATTERY_SOC,
        CONF_INDOOR_TEMP, CONF_OUTDOOR_TEMP, CONF_PRESENCE_ENTITY,
    ]
    for k in single_keys:
        if k in user_input:
            merged[k] = user_input[k]
        elif (
            k in (CONF_INDOOR_TEMP, CONF_OUTDOOR_TEMP, CONF_PRESENCE_ENTITY)
            or (k == CONF_BUFFER_TEMP and subs.get(CONF_HAS_BUFFER))
            or (k in (CONF_RETURN_TEMP, CONF_PUMP_SWITCH) and (subs.get(CONF_HAS_BUFFER) or subs.get(CONF_HAS_FANCOILS)))
            or (k in (CONF_PV_POWER, CONF_LOAD_POWER) and subs.get(CONF_HAS_PV))
            or (k == CONF_BATTERY_SOC and subs.get(CONF_HAS_BATTERY))
        ):
            merged[k] = None

    merged[CONF_FANCOILS] = list(user_input.get(CONF_FANCOILS, [])) if subs.get(CONF_HAS_FANCOILS) else []
    merged[CONF_ACS] = list(user_input.get(CONF_ACS, [])) if subs.get(CONF_HAS_ACS) else []
    merged[CONF_LEGACY_AUTOMATIONS] = list(user_input.get(CONF_LEGACY_AUTOMATIONS, []))
    return merged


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
            if subs.get(CONF_HAS_BATTERY) and float(user_input[CONF_SOC_STOP]) >= float(user_input[CONF_SOC_START]):
                errors[CONF_SOC_STOP] = "soc_stop_must_be_lower"
            elif float(user_input[CONF_FROST_TEMP]) < 16.0:
                errors[CONF_FROST_TEMP] = "frost_min_16"
            else:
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
            if subs.get(CONF_HAS_BATTERY) and float(user_input[CONF_SOC_STOP]) >= float(user_input[CONF_SOC_START]):
                errors[CONF_SOC_STOP] = "soc_stop_must_be_lower"
            elif float(user_input[CONF_FROST_TEMP]) < 16.0:
                errors[CONF_FROST_TEMP] = "frost_min_16"
            else:
                merged = {**self._pending, **user_input}
                return self.async_create_entry(title="", data=merged)
        return self.async_show_form(
            step_id="params",
            data_schema=_build_params_schema(user_input or self._pending, subs),
            errors=errors,
        )
