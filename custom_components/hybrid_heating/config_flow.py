"""Config and Options Flow for Hybrid Heating Controller."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from .const import *


def _buffer_config_is_partial(data: dict) -> bool:
    has_buffer_sensor = bool(data.get(CONF_BUFFER_TEMP))
    has_return_sensor = bool(data.get(CONF_RETURN_TEMP))
    has_pump = bool(data.get(CONF_PUMP_SWITCH))
    return has_buffer_sensor != has_return_sensor or (has_buffer_sensor and not has_pump)


def _has_heating_device(data: dict) -> bool:
    return bool(
        data.get(CONF_FANCOILS)
        or data.get(CONF_ACS)
        or data.get(CONF_HEAT_SOURCE_SWITCH)
    )


def _heat_source_and_pump_are_distinct(data: dict) -> bool:
    heat_source = data.get(CONF_HEAT_SOURCE_SWITCH)
    pump = data.get(CONF_PUMP_SWITCH)
    return not heat_source or not pump or heat_source != pump


def _build_entities_schema(defaults: dict) -> vol.Schema:
    return vol.Schema({
        vol.Optional(CONF_BUFFER_TEMP, description={"suggested_value": defaults.get(CONF_BUFFER_TEMP)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
        ),
        vol.Optional(CONF_RETURN_TEMP, description={"suggested_value": defaults.get(CONF_RETURN_TEMP)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
        ),
        vol.Optional(CONF_INDOOR_TEMP, description={"suggested_value": defaults.get(CONF_INDOOR_TEMP)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
        ),
        vol.Optional(
            CONF_OUTDOOR_TEMP,
            description={"suggested_value": defaults.get(CONF_OUTDOOR_TEMP)},
        ): selector.EntitySelector(
            selector.EntitySelectorConfig(
                filter=[
                    selector.EntityFilterSelectorConfig(domain="sensor", device_class="temperature"),
                    selector.EntityFilterSelectorConfig(domain="weather"),
                ]
            )
        ),
        vol.Optional(CONF_PUMP_SWITCH, description={"suggested_value": defaults.get(CONF_PUMP_SWITCH)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
        ),
        vol.Optional(CONF_FANCOILS, default=defaults.get(CONF_FANCOILS, [])): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="climate", multiple=True)
        ),
        vol.Optional(CONF_ACS, default=defaults.get(CONF_ACS, [])): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="climate", multiple=True)
        ),
        vol.Optional(CONF_HEAT_SOURCE_SWITCH, description={"suggested_value": defaults.get(CONF_HEAT_SOURCE_SWITCH)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
        ),
        vol.Optional(CONF_PV_POWER, description={"suggested_value": defaults.get(CONF_PV_POWER)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="power")
        ),
        vol.Optional(CONF_LOAD_POWER, description={"suggested_value": defaults.get(CONF_LOAD_POWER)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="power")
        ),
        vol.Optional(CONF_BATTERY_SOC, description={"suggested_value": defaults.get(CONF_BATTERY_SOC)}): selector.EntitySelector(
            selector.EntitySelectorConfig(domain="sensor", device_class="battery")
        ),
        vol.Optional(
            CONF_PRESENCE_ENTITY,
            description={"suggested_value": defaults.get(CONF_PRESENCE_ENTITY)},
        ): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=["zone", "person", "binary_sensor", "input_boolean"])
        ),
    })


def _build_params_schema(defaults: dict) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_BUFFER_MIN, default=defaults.get(CONF_BUFFER_MIN, DEFAULT_BUFFER_MIN)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=25, max=65, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_BUFFER_MAX_SAFETY, default=defaults.get(CONF_BUFFER_MAX_SAFETY, DEFAULT_BUFFER_MAX_SAFETY)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=60, max=95, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_RETURN_MIN, default=defaults.get(CONF_RETURN_MIN, DEFAULT_RETURN_MIN)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=20, max=50, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_PV_COVERAGE_PCT, default=defaults.get(CONF_PV_COVERAGE_PCT, DEFAULT_PV_COVERAGE_PCT)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=40, max=150, step=5, unit_of_measurement="%", mode="box")
        ),
        vol.Required(CONF_AC_UNIT_WATTS, default=defaults.get(CONF_AC_UNIT_WATTS, DEFAULT_AC_UNIT_WATTS)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=200, max=3500, step=50, unit_of_measurement="W", mode="box")
        ),
        vol.Required(CONF_PV_START_DELAY, default=defaults.get(CONF_PV_START_DELAY, DEFAULT_PV_START_DELAY)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=30, max=900, step=30, unit_of_measurement="s", mode="box")
        ),
        vol.Required(CONF_PV_STOP_DELAY, default=defaults.get(CONF_PV_STOP_DELAY, DEFAULT_PV_STOP_DELAY)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=60, max=1800, step=30, unit_of_measurement="s", mode="box")
        ),
        vol.Required(CONF_AC_STAGGER_SEC, default=defaults.get(CONF_AC_STAGGER_SEC, DEFAULT_AC_STAGGER_SEC)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=30, step=1, unit_of_measurement="s", mode="box")
        ),
        vol.Required(CONF_SOC_START, default=defaults.get(CONF_SOC_START, DEFAULT_SOC_START)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=20, max=98, step=1, unit_of_measurement="%", mode="box")
        ),
        vol.Required(CONF_SOC_STOP, default=defaults.get(CONF_SOC_STOP, DEFAULT_SOC_STOP)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=10, max=90, step=1, unit_of_measurement="%", mode="box")
        ),
        vol.Required(CONF_SOLAR_PAUSES_FANCOIL, default=defaults.get(CONF_SOLAR_PAUSES_FANCOIL, True)): selector.BooleanSelector(),
        vol.Required(CONF_OUTDOOR_BIVALENT, default=defaults.get(CONF_OUTDOOR_BIVALENT, DEFAULT_OUTDOOR_BIVALENT)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=-15, max=15, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_INDOOR_MIN_TEMP, default=defaults.get(CONF_INDOOR_MIN_TEMP, DEFAULT_INDOOR_MIN_TEMP)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=16, max=25, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_AWAY_START_HOUR, default=defaults.get(CONF_AWAY_START_HOUR, DEFAULT_AWAY_START_HOUR)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=12, max=23, step=1, unit_of_measurement="h", mode="box")
        ),
        vol.Required(CONF_AWAY_BUFFER_DELTA, default=defaults.get(CONF_AWAY_BUFFER_DELTA, DEFAULT_AWAY_BUFFER_DELTA)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0.5, max=10.0, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_AC_AWAY_TARGET, default=defaults.get(CONF_AC_AWAY_TARGET, DEFAULT_AC_AWAY_TARGET)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=16, max=22, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_AWAY_ONLY_BELOW_BIVALENT, default=defaults.get(CONF_AWAY_ONLY_BELOW_BIVALENT, False)): selector.BooleanSelector(),
        vol.Required(CONF_FROST_TEMP, default=defaults.get(CONF_FROST_TEMP, DEFAULT_FROST_TEMP)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=16.0, max=22.0, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_AC_MIN_RUN_MIN, default=defaults.get(CONF_AC_MIN_RUN_MIN, DEFAULT_AC_MIN_RUN_MIN)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=60, step=1, unit_of_measurement="min", mode="box")
        ),
        vol.Required(CONF_AC_MIN_OFF_MIN, default=defaults.get(CONF_AC_MIN_OFF_MIN, DEFAULT_AC_MIN_OFF_MIN)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=60, step=1, unit_of_measurement="min", mode="box")
        ),
        vol.Required(CONF_SUMMER_CUTOFF, default=defaults.get(CONF_SUMMER_CUTOFF, DEFAULT_SUMMER_CUTOFF)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=12, max=28, step=0.5, unit_of_measurement="°C", mode="box")
        ),
        vol.Required(CONF_PUMP_ANTISEIZE, default=defaults.get(CONF_PUMP_ANTISEIZE, True)): selector.BooleanSelector(),
        vol.Required(CONF_WINDOW_DELAY_SEC, default=defaults.get(CONF_WINDOW_DELAY_SEC, DEFAULT_WINDOW_DELAY_SEC)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=15, max=600, step=15, unit_of_measurement="s", mode="box")
        ),
        vol.Required(CONF_ENABLE_DIAGNOSTICS, default=defaults.get(CONF_ENABLE_DIAGNOSTICS, False)): selector.BooleanSelector(),
    })


class HybridHeatingConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Two-step config flow: 1) Entities, 2) Parameters."""

    VERSION = 1

    def __init__(self):
        self._data: dict = {}

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            candidate = {**self._data, **user_input}
            if _buffer_config_is_partial(candidate):
                return self.async_show_form(
                    step_id="user",
                    data_schema=_build_entities_schema(candidate),
                    errors={"base": "buffer_group_incomplete"},
                )
            if not _has_heating_device(candidate):
                return self.async_show_form(
                    step_id="user",
                    data_schema=_build_entities_schema(candidate),
                    errors={"base": "heating_device_required"},
                )
            if not _heat_source_and_pump_are_distinct(candidate):
                return self.async_show_form(
                    step_id="user",
                    data_schema=_build_entities_schema(candidate),
                    errors={"base": "switches_must_be_different"},
                )
            self._data = candidate
            self._data.setdefault(CONF_FANCOILS, [])
            self._data.setdefault(CONF_ACS, [])
            return await self.async_step_params()
        return self.async_show_form(step_id="user", data_schema=_build_entities_schema({}))

    async def async_step_params(self, user_input=None):
        errors = {}
        if user_input is not None:
            if float(user_input[CONF_SOC_STOP]) >= float(user_input[CONF_SOC_START]):
                errors[CONF_SOC_STOP] = "soc_stop_must_be_lower"
            elif float(user_input[CONF_BUFFER_MIN]) >= float(user_input[CONF_BUFFER_MAX_SAFETY]):
                errors[CONF_BUFFER_MIN] = "buffer_min_must_be_lower"
            elif float(user_input[CONF_FROST_TEMP]) < 16.0:
                errors[CONF_FROST_TEMP] = "frost_min_16"
            else:
                self._data.update(user_input)
                return self.async_create_entry(title="Hybrid Heating Controller", data=self._data)
        return self.async_show_form(
            step_id="params",
            data_schema=_build_params_schema(user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return HybridHeatingOptionsFlow()


class HybridHeatingOptionsFlow(config_entries.OptionsFlow):
    """Two-step options flow so both entities and parameters can be updated live."""

    def __init__(self):
        self._pending: dict = {}

    async def async_step_init(self, user_input=None):
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            self._pending = {
                CONF_OUTDOOR_TEMP: None,
                CONF_PRESENCE_ENTITY: None,
                CONF_BUFFER_TEMP: None,
                CONF_RETURN_TEMP: None,
                CONF_INDOOR_TEMP: None,
                CONF_PUMP_SWITCH: None,
                CONF_FANCOILS: [],
                CONF_ACS: [],
                CONF_HEAT_SOURCE_SWITCH: None,
                CONF_PV_POWER: None,
                CONF_LOAD_POWER: None,
                CONF_BATTERY_SOC: None,
                **user_input,
            }
            if _buffer_config_is_partial(self._pending):
                return self.async_show_form(
                    step_id="init",
                    data_schema=_build_entities_schema({**current, **self._pending}),
                    errors={"base": "buffer_group_incomplete"},
                )
            if not _has_heating_device(self._pending):
                return self.async_show_form(
                    step_id="init",
                    data_schema=_build_entities_schema({**current, **self._pending}),
                    errors={"base": "heating_device_required"},
                )
            if not _heat_source_and_pump_are_distinct(self._pending):
                return self.async_show_form(
                    step_id="init",
                    data_schema=_build_entities_schema({**current, **self._pending}),
                    errors={"base": "switches_must_be_different"},
                )
            return await self.async_step_params()
        return self.async_show_form(step_id="init", data_schema=_build_entities_schema(current))

    async def async_step_params(self, user_input=None):
        current = {**self.config_entry.data, **self.config_entry.options}
        errors = {}
        if user_input is not None:
            if float(user_input[CONF_SOC_STOP]) >= float(user_input[CONF_SOC_START]):
                errors[CONF_SOC_STOP] = "soc_stop_must_be_lower"
            elif float(user_input[CONF_BUFFER_MIN]) >= float(user_input[CONF_BUFFER_MAX_SAFETY]):
                errors[CONF_BUFFER_MIN] = "buffer_min_must_be_lower"
            elif float(user_input[CONF_FROST_TEMP]) < 16.0:
                errors[CONF_FROST_TEMP] = "frost_min_16"
            else:
                merged = {**self._pending, **user_input}
                return self.async_create_entry(title="", data=merged)
        return self.async_show_form(
            step_id="params",
            data_schema=_build_params_schema(user_input or current),
            errors=errors,
        )
