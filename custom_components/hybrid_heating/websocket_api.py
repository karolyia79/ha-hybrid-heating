"""WebSocket API for the Hybrid Heating sidebar panel (v1.6.0)."""

from __future__ import annotations

import base64
import copy
import re

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .analytics import (
    build_backup_zip_bytes,
    extract_analytics_from_zip_bytes,
    inspect_backup_zip_bytes,
)
from .const import *
from .coordinator import HybridHeatingCoordinator


def _get_coordinator(hass: HomeAssistant, entry_id: str | None = None) -> HybridHeatingCoordinator | None:
    entries = hass.data.get(DOMAIN, {}).get("coordinators", {})
    if entry_id and entry_id in entries:
        return entries[entry_id]
    if entries:
        return next(iter(entries.values()))
    return None


@callback
def async_register_websocket_api(hass: HomeAssistant) -> None:
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("ws_registered"):
        return
    websocket_api.async_register_command(hass, ws_get_state)
    websocket_api.async_register_command(hass, ws_get_card_state)
    websocket_api.async_register_command(hass, ws_save_schedule)
    websocket_api.async_register_command(hass, ws_save_config)
    websocket_api.async_register_command(hass, ws_export_backup)
    websocket_api.async_register_command(hass, ws_inspect_backup_zip)
    websocket_api.async_register_command(hass, ws_restore_backup)
    websocket_api.async_register_command(hass, ws_analytics_query)
    websocket_api.async_register_command(hass, ws_analytics_maintenance)
    websocket_api.async_register_command(hass, ws_ai_ml_status)
    websocket_api.async_register_command(hass, ws_ai_ml_reviews)
    websocket_api.async_register_command(hass, ws_ai_ml_resolve)
    websocket_api.async_register_command(hass, ws_ai_ml_action)
    websocket_api.async_register_command(hass, ws_action)
    domain_data["ws_registered"] = True


def _collect_entity_pickers(hass: HomeAssistant) -> dict[str, list[dict[str, str]]]:
    temp_sensors, humidity_sensors, outdoor_entities = [], [], []
    power_sensors, pv_forecast_sensors, battery_sensors, switch_entities = [], [], [], []
    circuit_control_entities, climate_entities = [], []
    presence_entities, window_sensors, automations = [], [], []
    heater_entities, stage_entities, gas_indicator_entities = [], [], []

    for st in hass.states.async_all():
        dc = st.attributes.get("device_class")
        fname = st.attributes.get("friendly_name", st.entity_id)
        item = {"entity_id": st.entity_id, "name": fname}

        if st.domain == "sensor":
            if dc == "temperature":
                temp_sensors.append(item)
                outdoor_entities.append(item)
                gas_indicator_entities.append(item)
            elif dc == "humidity":
                humidity_sensors.append(item)
            elif dc == "power":
                power_sensors.append(item)
                pv_forecast_sensors.append(item)
            elif dc == "energy":
                pv_forecast_sensors.append(item)
            elif dc == "battery":
                battery_sensors.append(item)
        elif st.domain == "weather":
            outdoor_entities.append(item)
        elif st.domain == "climate":
            climate_entities.append(item)
            circuit_control_entities.append(item)
            heater_entities.append(item)
        elif st.domain == "automation":
            automations.append(item)
        elif st.domain in ("switch", "input_boolean"):
            switch_entities.append(item)
            circuit_control_entities.append(item)
            heater_entities.append(item)
            stage_entities.append(item)
            if st.domain == "input_boolean":
                presence_entities.append(item)
        elif st.domain in ("select", "input_select"):
            stage_entities.append(item)
        elif st.domain in ("valve", "cover", "number", "input_number"):
            circuit_control_entities.append(item)
            if st.domain in ("number", "input_number"):
                stage_entities.append(item)
            if st.domain == "valve":
                switch_entities.append(item)
        elif st.domain in ("zone", "person"):
            presence_entities.append(item)
        elif st.domain == "binary_sensor":
            presence_entities.append(item)
            gas_indicator_entities.append(item)
            if dc in ("window", "door", "opening", None):
                window_sensors.append(item)

    for lst in (
        temp_sensors, humidity_sensors, outdoor_entities, power_sensors, pv_forecast_sensors, battery_sensors,
        switch_entities, circuit_control_entities, climate_entities,
        presence_entities, window_sensors, automations,
        heater_entities, stage_entities, gas_indicator_entities,
    ):
        lst.sort(key=lambda x: x["name"].lower())

    return {
        "available_temp_sensors": temp_sensors,
        "available_humidity_sensors": humidity_sensors,
        "available_outdoor_entities": outdoor_entities,
        "available_power_sensors": power_sensors,
        "available_pv_forecast_sensors": pv_forecast_sensors,
        "available_battery_sensors": battery_sensors,
        "available_switch_entities": switch_entities,
        "available_circuit_control_entities": circuit_control_entities,
        "available_climate_entities": climate_entities,
        "available_presence_entities": presence_entities,
        "available_window_sensors": window_sensors,
        "available_automations": automations,
        "available_heater_entities": heater_entities,
        "available_stage_entities": stage_entities,
        "available_gas_indicator_entities": gas_indicator_entities,
    }


def _build_config_defaults() -> dict:
    return {
        CONF_BUFFER_MIN: DEFAULT_BUFFER_MIN,
        CONF_BUFFER_MAX_SAFETY: DEFAULT_BUFFER_MAX_SAFETY,
        CONF_RETURN_MIN: DEFAULT_RETURN_MIN,
        CONF_PUMP_AUTO_SHUTOFF: DEFAULT_PUMP_AUTO_SHUTOFF,
        CONF_PUMP_ECO_ENABLED: DEFAULT_PUMP_ECO_ENABLED,
        CONF_PUMP_ECO_MODE: DEFAULT_PUMP_ECO_MODE,
        CONF_PUMP_ECO_PREHEAT_MIN: DEFAULT_PUMP_ECO_PREHEAT_MIN,
        CONF_PUMP_ECO_MIN_RUN_MIN: DEFAULT_PUMP_ECO_MIN_RUN_MIN,
        CONF_PUMP_ECO_MIN_OFF_MIN: DEFAULT_PUMP_ECO_MIN_OFF_MIN,
        CONF_PUMP_ECO_OVERRUN_MIN: DEFAULT_PUMP_ECO_OVERRUN_MIN,
        CONF_BUFFER_VOLUME_LITERS: DEFAULT_BUFFER_VOLUME_LITERS,
        CONF_PUMP_ECO_IDLE_LOSS_KW: DEFAULT_PUMP_ECO_IDLE_LOSS_KW,
        CONF_ANALYTICS_RETENTION_DAYS: DEFAULT_ANALYTICS_RETENTION_DAYS,
        CONF_DIRECT_ELECTRIC_UNIT_WATTS: DEFAULT_DIRECT_ELECTRIC_UNIT_WATTS,
        CONF_DIRECT_ELECTRIC_ALLOW_BATTERY: DEFAULT_DIRECT_ELECTRIC_ALLOW_BATTERY,
        CONF_DIRECT_ELECTRIC_PV_DUMP: DEFAULT_DIRECT_ELECTRIC_PV_DUMP,
        CONF_DIRECT_ELECTRIC_MIN_SWITCH_SEC: DEFAULT_DIRECT_ELECTRIC_MIN_SWITCH_SEC,
        CONF_GAS_CONVECTOR_HEAT_THRESHOLD: DEFAULT_GAS_CONVECTOR_HEAT_THRESHOLD,
        CONF_GAS_CONVECTOR_MIN_SWITCH_SEC: DEFAULT_GAS_CONVECTOR_MIN_SWITCH_SEC,
        CONF_PUMP_COLD_START_MARGIN: DEFAULT_PUMP_COLD_START_MARGIN,
        CONF_SOURCE_FAULT_TIMEOUT_MIN: DEFAULT_SOURCE_FAULT_TIMEOUT_MIN,
        CONF_SOURCE_MIN_DWELL_MIN: DEFAULT_SOURCE_MIN_DWELL_MIN,
        CONF_PV_COVERAGE_PCT: DEFAULT_PV_COVERAGE_PCT,
        CONF_AC_UNIT_WATTS: DEFAULT_AC_UNIT_WATTS,
        CONF_PV_START_DELAY: DEFAULT_PV_START_DELAY,
        CONF_PV_STOP_DELAY: DEFAULT_PV_STOP_DELAY,
        CONF_SOC_START: DEFAULT_SOC_START,
        CONF_SOC_STOP: DEFAULT_SOC_STOP,
        CONF_BATTERY_POWER_INVERT: DEFAULT_BATTERY_POWER_INVERT,
        CONF_DC_INVERTER_BETA_ENABLED: DEFAULT_DC_INVERTER_BETA_ENABLED,
        CONF_DC_INVERTER_COMPRESSOR_TYPE: DEFAULT_DC_INVERTER_COMPRESSOR_TYPE,
        CONF_DC_INVERTER_SHOW_POWER_FLOW: DEFAULT_DC_INVERTER_SHOW_POWER_FLOW,
        CONF_DC_INVERTER_SHOW_WATTS: DEFAULT_DC_INVERTER_SHOW_WATTS,
        CONF_DC_INVERTER_SHOW_PCT: DEFAULT_DC_INVERTER_SHOW_PCT,
        CONF_DC_INVERTER_MANUAL_BASELINE_W: DEFAULT_DC_INVERTER_MANUAL_BASELINE_W,
        CONF_DC_INVERTER_ROLLING_WINDOW_H: DEFAULT_DC_INVERTER_ROLLING_WINDOW_H,
        CONF_DC_INVERTER_SAMPLING_MODE: DEFAULT_DC_INVERTER_SAMPLING_MODE,
        CONF_DC_INVERTER_OPT_DYNAMIC_PV: DEFAULT_DC_INVERTER_OPT_DYNAMIC_PV,
        CONF_DC_INVERTER_OPT_PROACTIVE_OFFSET: DEFAULT_DC_INVERTER_OPT_PROACTIVE_OFFSET,
        CONF_DC_INVERTER_OPT_SATURATION_BIVALENT: DEFAULT_DC_INVERTER_OPT_SATURATION_BIVALENT,
        CONF_DC_INVERTER_OPT_COP_ZONE: DEFAULT_DC_INVERTER_OPT_COP_ZONE,
        CONF_DC_INVERTER_OPT_DEFROST_GUARD: DEFAULT_DC_INVERTER_OPT_DEFROST_GUARD,
        CONF_DC_INVERTER_OPT_BATTERY_ANALYTICS: DEFAULT_DC_INVERTER_OPT_BATTERY_ANALYTICS,
        CONF_BATTERY_CAPACITY_KWH: DEFAULT_BATTERY_CAPACITY_KWH,
        CONF_SOLAR_PAUSES_FANCOIL: True,
        CONF_BUFFER_PRIORITY_OVER_BATTERY: DEFAULT_BUFFER_PRIORITY_OVER_BATTERY,
        CONF_PV_ALLOW_PARTIAL_STAGING: DEFAULT_PV_ALLOW_PARTIAL_STAGING,
        CONF_PV_WAIT_BATTERY_RECHARGE: DEFAULT_PV_WAIT_BATTERY_RECHARGE,
        CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED: DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED,
        CONF_SOLAR_PAUSE_MIN_OUTDOOR_TEMP: DEFAULT_SOLAR_PAUSE_MIN_OUTDOOR_TEMP,
        CONF_AC_STAGGER_SEC: DEFAULT_AC_STAGGER_SEC,
        CONF_OUTDOOR_BIVALENT: DEFAULT_OUTDOOR_BIVALENT,
        CONF_INDOOR_MIN_TEMP: DEFAULT_INDOOR_MIN_TEMP,
        CONF_AC_MIN_RUN_MIN: DEFAULT_AC_MIN_RUN_MIN,
        CONF_AC_MIN_OFF_MIN: DEFAULT_AC_MIN_OFF_MIN,
        CONF_AWAY_START_HOUR: DEFAULT_AWAY_START_HOUR,
        CONF_AWAY_BUFFER_DELTA: DEFAULT_AWAY_BUFFER_DELTA,
        CONF_AC_AWAY_TARGET: DEFAULT_AC_AWAY_TARGET,
        CONF_AWAY_ONLY_BELOW_BIVALENT: False,
        CONF_FROST_TEMP: DEFAULT_FROST_TEMP,
        CONF_SUMMER_CUTOFF: DEFAULT_SUMMER_CUTOFF,
        CONF_MANUAL_OVERRIDE_MIN: DEFAULT_MANUAL_OVERRIDE_MIN,
        CONF_WINDOW_DELAY_SEC: DEFAULT_WINDOW_OPEN_DELAY_SEC,
        CONF_WINDOW_CLOSE_DELAY_SEC: DEFAULT_WINDOW_CLOSE_DELAY_SEC,
        CONF_STARTUP_GRACE_SEC: DEFAULT_STARTUP_GRACE_SEC,
        CONF_CLEAR_OVERRIDES_ON_RESTART: DEFAULT_CLEAR_OVERRIDES_ON_RESTART,
        CONF_OVERRIDE_MIN_TEMP: DEFAULT_OVERRIDE_MIN_TEMP,
        CONF_OVERRIDE_MAX_TEMP: DEFAULT_OVERRIDE_MAX_TEMP,
        CONF_KIDS_CONTROL_ENABLED: DEFAULT_KIDS_CONTROL_ENABLED,
        CONF_KIDS_MIN_TEMP: DEFAULT_KIDS_MIN_TEMP,
        CONF_KIDS_MAX_TEMP: DEFAULT_KIDS_MAX_TEMP,
        CONF_KIDS_PIN: DEFAULT_KIDS_PIN,
        CONF_KIDS_PIN_UNLOCK_MIN: DEFAULT_KIDS_PIN_UNLOCK_MIN,
        CONF_ENABLE_DIAGNOSTICS: False,
        CONF_PUMP_ANTISEIZE: True,
        CONF_DYNAMIC_AC_CALIBRATION: False,
        CONF_DYNAMIC_AC_CALIB_MODE: DEFAULT_DYNAMIC_AC_CALIB_MODE,
        CONF_DYNAMIC_AC_CALIB_INTERVAL_MIN: DEFAULT_DYNAMIC_AC_CALIB_INTERVAL_MIN,
        CONF_NIGHT_FAN_ENABLED: False,
        CONF_NIGHT_FAN_START_HOUR: DEFAULT_NIGHT_FAN_START_HOUR,
        CONF_NIGHT_FAN_END_HOUR: DEFAULT_NIGHT_FAN_END_HOUR,
        CONF_NIGHT_FAN_MODE: DEFAULT_NIGHT_FAN_MODE,
        CONF_DAY_FAN_MODE: DEFAULT_DAY_FAN_MODE,
        CONF_BOOST_MINUTES: DEFAULT_BOOST_MINUTES,
        CONF_BOOST_DELTA_TEMP: DEFAULT_BOOST_DELTA_TEMP,
        CONF_BOOST_COOL_DELTA_TEMP: DEFAULT_BOOST_COOL_DELTA_TEMP,
        CONF_BOOST_DUAL_SOURCE: DEFAULT_BOOST_DUAL_SOURCE,
        CONF_FIRE_REMINDER_ENABLED: True,
        CONF_FIRE_REMINDER_BUFFER_TEMP: DEFAULT_FIRE_REMINDER_BUFFER_TEMP,
        CONF_FIRE_REMINDER_START_HOUR: DEFAULT_FIRE_REMINDER_START_HOUR,
        CONF_FIRE_REMINDER_END_HOUR: DEFAULT_FIRE_REMINDER_END_HOUR,
        CONF_FIRE_REMINDER_MUTE_SOLAR: True,
        CONF_FIRE_REMINDER_DYING_FIRE: True,
        CONF_RESTORE_LEGACY_ON_PAUSE: True,
        CONF_PAUSE_BEHAVIOR: PAUSE_BEHAVIOR_ONLY,
        CONF_DRY_RUN: False,
        CONF_SOLAR_THERMAL_COUPLING: DEFAULT_SOLAR_THERMAL_COUPLING,
        CONF_SOLAR_THERMAL_START_DELTA: DEFAULT_SOLAR_THERMAL_START_DELTA,
        CONF_SOLAR_THERMAL_STOP_DELTA: DEFAULT_SOLAR_THERMAL_STOP_DELTA,
        CONF_SOLAR_THERMAL_MAX_TEMP: DEFAULT_SOLAR_THERMAL_MAX_TEMP,
        CONF_A2W_COUPLING: DEFAULT_A2W_COUPLING,
        CONF_A2W_BIVALENT: DEFAULT_A2W_BIVALENT,
        CONF_A2W_BUFFER_TARGET: DEFAULT_A2W_BUFFER_TARGET,
        CONF_A2W_PV_BOOST_DELTA: DEFAULT_A2W_PV_BOOST_DELTA,
        CONF_A2W_COOLING_ENABLED: DEFAULT_A2W_COOLING_ENABLED,
        CONF_A2W_COOL_MIN_FLOW: DEFAULT_A2W_COOL_MIN_FLOW,
        CONF_A2W_DEW_POINT_MARGIN: DEFAULT_A2W_DEW_POINT_MARGIN,
        CONF_GAS_COUPLING: DEFAULT_GAS_COUPLING,
        CONF_GAS_BUFFER_MIN: DEFAULT_GAS_BUFFER_MIN,
        CONF_GAS_BUFFER_MAX: DEFAULT_GAS_BUFFER_MAX,
        CONF_PRIORITY_MILD: DEFAULT_PRIORITY_MILD,
        CONF_PRIORITY_COLD: DEFAULT_PRIORITY_COLD,
        CONF_AUTO_SUMMER_COOLING: DEFAULT_AUTO_SUMMER_COOLING,
        CONF_COOLING_OUTDOOR_START: DEFAULT_COOLING_OUTDOOR_START,
        CONF_OPTIMAL_START_ENABLED: DEFAULT_OPTIMAL_START_ENABLED,
        CONF_OPTIMAL_START_MAX_LEAD_MIN: DEFAULT_OPTIMAL_START_MAX_LEAD_MIN,
        CONF_OPTIMAL_STOP_ENABLED: DEFAULT_OPTIMAL_STOP_ENABLED,
        CONF_OPTIMAL_STOP_MAX_LEAD_MIN: DEFAULT_OPTIMAL_STOP_MAX_LEAD_MIN,
        CONF_PASSIVE_SOLAR_GAIN_GUARD: DEFAULT_PASSIVE_SOLAR_GAIN_GUARD,
        CONF_FORECAST_SOLAR_WAIT_ENABLED: DEFAULT_FORECAST_SOLAR_WAIT_ENABLED,
        CONF_FORECAST_SOLAR_WAIT_WATTS: DEFAULT_FORECAST_SOLAR_WAIT_WATTS,
        CONF_FORECAST_SOLAR_WAIT_DELTA: DEFAULT_FORECAST_SOLAR_WAIT_DELTA,
        CONF_FORECAST_PREHEAT_ENABLED: DEFAULT_FORECAST_PREHEAT_ENABLED,
        CONF_FORECAST_PREHEAT_COLD_TEMP: DEFAULT_FORECAST_PREHEAT_COLD_TEMP,
        CONF_FORECAST_PREHEAT_DELTA: DEFAULT_FORECAST_PREHEAT_DELTA,
        CONF_WEATHER_COMP_ENABLED: DEFAULT_WEATHER_COMP_ENABLED,
        CONF_WC_OUTDOOR_HIGH: DEFAULT_WC_OUTDOOR_HIGH,
        CONF_WC_FLOW_LOW: DEFAULT_WC_FLOW_LOW,
        CONF_WC_OUTDOOR_LOW: DEFAULT_WC_OUTDOOR_LOW,
        CONF_WC_FLOW_HIGH: DEFAULT_WC_FLOW_HIGH,
        CONF_WC_ROOM_FEEDBACK_GAIN: DEFAULT_WC_ROOM_FEEDBACK_GAIN,
        CONF_ML_COLLECTOR_ENABLED: DEFAULT_ML_COLLECTOR_ENABLED,
        CONF_ML_SAMPLE_INTERVAL_SEC: DEFAULT_ML_SAMPLE_INTERVAL_SEC,
        CONF_ML_RETENTION_DAYS: DEFAULT_ML_RETENTION_DAYS,
        CONF_AI_ML_LINK_ENABLED: DEFAULT_AI_ML_LINK_ENABLED,
        CONF_AI_ML_BRIDGE_MODE: DEFAULT_AI_ML_BRIDGE_MODE,
        CONF_AI_ML_REQUIRE_REVIEW: DEFAULT_AI_ML_REQUIRE_REVIEW,
        CONF_AI_ML_NOTIFY_REVIEW: DEFAULT_AI_ML_NOTIFY_REVIEW,
        CONF_AI_ML_PROVIDER: DEFAULT_AI_ML_PROVIDER,
        CONF_AI_ML_ENDPOINT_URL: DEFAULT_AI_ML_ENDPOINT_URL,
        CONF_AI_ML_MODEL: DEFAULT_AI_ML_MODEL,
        CONF_AI_ML_API_KEY: DEFAULT_AI_ML_API_KEY,
        CONF_AI_ML_POLL_INTERVAL_MIN: DEFAULT_AI_ML_POLL_INTERVAL_MIN,
    }


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/get_state",
    vol.Optional("entry_id"): str,
})
@callback
def ws_get_state(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return

    cfg_out = {**coord.cfg, **infer_subsystems(coord.cfg)}
    if str(cfg_out.get(CONF_AI_ML_API_KEY) or "").strip():
        cfg_out[CONF_AI_ML_API_KEY] = AI_ML_API_KEY_MASK
    connection.send_result(msg["id"], {
        "entry_id": coord.entry_id,
        "version": VERSION,
        "release_info": RELEASE_INFO,
        "system_presets": SYSTEM_PRESETS,
        "config_defaults": _build_config_defaults(),
        "static_url": STATIC_URL_PATH,
        "status": coord.data or {},
        "schedule": coord.schedule.get_snapshot(),
        "config": cfg_out,
        **_collect_entity_pickers(hass),
    })


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/get_card_state",
    vol.Optional("entry_id"): str,
})
@callback
def ws_get_card_state(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Lightweight status payload optimized for the Lovelace Dashboard Card."""
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return

    connection.send_result(msg["id"], {
        "entry_id": coord.entry_id,
        "version": VERSION,
        "panel_url": f"/{PANEL_URL_PATH}",
        "boost_delta_temp": float(coord.cfg.get(CONF_BOOST_DELTA_TEMP, DEFAULT_BOOST_DELTA_TEMP)),
        "boost_cool_delta_temp": float(coord.cfg.get(CONF_BOOST_COOL_DELTA_TEMP, DEFAULT_BOOST_COOL_DELTA_TEMP)),
        "override_min_temp": float(coord.cfg.get(CONF_OVERRIDE_MIN_TEMP, DEFAULT_OVERRIDE_MIN_TEMP)),
        "override_max_temp": float(coord.cfg.get(CONF_OVERRIDE_MAX_TEMP, DEFAULT_OVERRIDE_MAX_TEMP)),
        "schedule_templates": coord.schedule.get_template_select_options(),
        "selected_schedule_template": coord.schedule.get_selected_template_option(),
        "active_season": coord.schedule.active_season,
        "status": coord.data or {},
    })


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/save_schedule",
    vol.Optional("entry_id"): str,
    vol.Required("schedule"): dict,
})
@websocket_api.async_response
async def ws_save_schedule(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return

    old_room_sig = [(r["id"], r["name"]) for r in coord.schedule.get_rooms()]
    saved = await coord.schedule.async_save(msg["schedule"])
    new_room_sig = [(r["id"], r["name"]) for r in coord.schedule.get_rooms()]
    coord.reset_applied_keys()
    await coord.async_request_refresh()

    reloaded = False
    if old_room_sig != new_room_sig:
        hass.async_create_task(hass.config_entries.async_reload(coord.entry_id))
        reloaded = True

    connection.send_result(msg["id"], {
        "schedule": saved,
        "status": coord.data or {},
        "reloaded_rooms": reloaded,
    })


def _sanitize_config_payload(current: dict, raw: dict) -> tuple[dict, str | None]:
    out = dict(current)

    bool_keys = [
        CONF_HAS_BUFFER, CONF_HAS_FANCOILS, CONF_HAS_ACS, CONF_HAS_PV, CONF_HAS_BATTERY,
        CONF_HAS_SOLAR_THERMAL, CONF_HAS_A2W, CONF_HAS_GAS, CONF_HAS_DIRECT_ELECTRIC, CONF_HAS_GAS_CONVECTOR,
        CONF_DIRECT_ELECTRIC_ALLOW_BATTERY, CONF_DIRECT_ELECTRIC_PV_DUMP, CONF_BATTERY_POWER_INVERT,
        CONF_DC_INVERTER_BETA_ENABLED, CONF_DC_INVERTER_SHOW_POWER_FLOW, CONF_DC_INVERTER_SHOW_WATTS, CONF_DC_INVERTER_SHOW_PCT,
        CONF_DC_INVERTER_OPT_DYNAMIC_PV, CONF_DC_INVERTER_OPT_PROACTIVE_OFFSET, CONF_DC_INVERTER_OPT_SATURATION_BIVALENT,
        CONF_DC_INVERTER_OPT_COP_ZONE, CONF_DC_INVERTER_OPT_DEFROST_GUARD, CONF_DC_INVERTER_OPT_BATTERY_ANALYTICS,
        CONF_PUMP_AUTO_SHUTOFF, CONF_PUMP_ECO_ENABLED, CONF_KIDS_CONTROL_ENABLED, CONF_SOLAR_PAUSES_FANCOIL, CONF_BUFFER_PRIORITY_OVER_BATTERY, CONF_PV_ALLOW_PARTIAL_STAGING, CONF_PV_WAIT_BATTERY_RECHARGE, CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED,
        CONF_AWAY_ONLY_BELOW_BIVALENT, CONF_PUMP_ANTISEIZE, CONF_ENABLE_DIAGNOSTICS,
        CONF_RESTORE_LEGACY_ON_PAUSE, CONF_DRY_RUN, CONF_DYNAMIC_AC_CALIBRATION,
        CONF_NIGHT_FAN_ENABLED, CONF_BOOST_DUAL_SOURCE, CONF_FIRE_REMINDER_ENABLED,
        CONF_FIRE_REMINDER_MUTE_SOLAR, CONF_FIRE_REMINDER_DYING_FIRE,
        CONF_A2W_COOLING_ENABLED, CONF_AUTO_SUMMER_COOLING, CONF_CLEAR_OVERRIDES_ON_RESTART,
        CONF_OPTIMAL_START_ENABLED, CONF_OPTIMAL_STOP_ENABLED, CONF_PASSIVE_SOLAR_GAIN_GUARD,
        CONF_FORECAST_SOLAR_WAIT_ENABLED, CONF_FORECAST_PREHEAT_ENABLED, CONF_WEATHER_COMP_ENABLED,
        CONF_ML_COLLECTOR_ENABLED, CONF_AI_ML_LINK_ENABLED, CONF_AI_ML_REQUIRE_REVIEW, CONF_AI_ML_NOTIFY_REVIEW,
    ]
    for k in bool_keys:
        if k in raw:
            out[k] = bool(raw[k])

    opt_str_keys = [
        CONF_BUFFER_TEMP, CONF_FLOW_TEMP, CONF_RETURN_TEMP, CONF_INDOOR_TEMP, CONF_INDOOR_HUMIDITY, CONF_OUTDOOR_TEMP,
        CONF_PUMP_SWITCH, CONF_PV_POWER, CONF_LOAD_POWER, CONF_BATTERY_SOC, CONF_BATTERY_POWER,
        CONF_PRESENCE_ENTITY, CONF_NIGHT_FAN_MODE, CONF_DAY_FAN_MODE,
        CONF_SOLAR_THERMAL_FLOW, CONF_SOLAR_THERMAL_RETURN, CONF_SOLAR_THERMAL_PUMP, CONF_SOLAR_THERMAL_BUFFER,
        CONF_A2W_CLIMATE, CONF_A2W_SWITCH, CONF_A2W_FLOW, CONF_A2W_RETURN, CONF_A2W_POWER, CONF_A2W_BUFFER,
        CONF_GAS_CLIMATE, CONF_GAS_SWITCH, CONF_GAS_FLOW, CONF_GAS_RETURN, CONF_GAS_BUFFER,
        CONF_PV_FORECAST_SENSOR,
    ]
    for k in opt_str_keys:
        if k in raw:
            val = raw[k]
            out[k] = str(val).strip() if val else None

    if CONF_PAUSE_BEHAVIOR in raw and raw[CONF_PAUSE_BEHAVIOR] in PAUSE_BEHAVIORS:
        out[CONF_PAUSE_BEHAVIOR] = raw[CONF_PAUSE_BEHAVIOR]
    for ck in (CONF_SOLAR_THERMAL_COUPLING, CONF_A2W_COUPLING, CONF_GAS_COUPLING):
        if ck in raw and raw[ck] in COUPLING_MODES:
            out[ck] = raw[ck]
    if CONF_PRIORITY_MILD in raw and raw[CONF_PRIORITY_MILD] in PRIO_MILD_OPTIONS:
        out[CONF_PRIORITY_MILD] = raw[CONF_PRIORITY_MILD]
    if CONF_PRIORITY_COLD in raw and raw[CONF_PRIORITY_COLD] in PRIO_COLD_OPTIONS:
        out[CONF_PRIORITY_COLD] = raw[CONF_PRIORITY_COLD]
    if CONF_DYNAMIC_AC_CALIB_MODE in raw and raw[CONF_DYNAMIC_AC_CALIB_MODE] in CALIB_MODES:
        out[CONF_DYNAMIC_AC_CALIB_MODE] = raw[CONF_DYNAMIC_AC_CALIB_MODE]
    if CONF_PUMP_ECO_MODE in raw and raw[CONF_PUMP_ECO_MODE] in PUMP_ECO_MODES:
        out[CONF_PUMP_ECO_MODE] = raw[CONF_PUMP_ECO_MODE]
    if CONF_DC_INVERTER_COMPRESSOR_TYPE in raw and raw[CONF_DC_INVERTER_COMPRESSOR_TYPE] in DC_INVERTER_COMPRESSOR_TYPES:
        out[CONF_DC_INVERTER_COMPRESSOR_TYPE] = raw[CONF_DC_INVERTER_COMPRESSOR_TYPE]
    if CONF_DC_INVERTER_SAMPLING_MODE in raw and raw[CONF_DC_INVERTER_SAMPLING_MODE] in DC_INVERTER_SAMPLING_MODES:
        out[CONF_DC_INVERTER_SAMPLING_MODE] = raw[CONF_DC_INVERTER_SAMPLING_MODE]
    if CONF_DC_INVERTER_ROLLING_WINDOW_H in raw:
        try:
            rwh = int(raw[CONF_DC_INVERTER_ROLLING_WINDOW_H])
            if rwh in DC_INVERTER_ROLLING_WINDOWS:
                out[CONF_DC_INVERTER_ROLLING_WINDOW_H] = rwh
        except (TypeError, ValueError):
            pass
    if CONF_ML_SAMPLE_INTERVAL_SEC in raw:
        try:
            ms = int(raw[CONF_ML_SAMPLE_INTERVAL_SEC])
            if ms in ML_SAMPLE_INTERVALS:
                out[CONF_ML_SAMPLE_INTERVAL_SEC] = ms
        except (TypeError, ValueError):
            pass
    if CONF_AI_ML_BRIDGE_MODE in raw and raw[CONF_AI_ML_BRIDGE_MODE] in AI_ML_BRIDGE_MODES:
        out[CONF_AI_ML_BRIDGE_MODE] = raw[CONF_AI_ML_BRIDGE_MODE]
    if CONF_AI_ML_PROVIDER in raw and raw[CONF_AI_ML_PROVIDER] in AI_ML_PROVIDERS:
        out[CONF_AI_ML_PROVIDER] = raw[CONF_AI_ML_PROVIDER]
    if CONF_AI_ML_ENDPOINT_URL in raw:
        ep = str(raw[CONF_AI_ML_ENDPOINT_URL] or "").strip()
        if ep and not (ep.startswith("http://") or ep.startswith("https://")):
            return out, "AI endpoint URL must start with http:// or https://"
        out[CONF_AI_ML_ENDPOINT_URL] = ep[:240]
    if CONF_AI_ML_MODEL in raw:
        out[CONF_AI_ML_MODEL] = str(raw[CONF_AI_ML_MODEL] or "").strip()[:120]
    if CONF_AI_ML_API_KEY in raw:
        raw_key = str(raw[CONF_AI_ML_API_KEY] or "").strip()
        if raw_key != AI_ML_API_KEY_MASK:
            out[CONF_AI_ML_API_KEY] = raw_key[:256]

    for k in (CONF_FANCOILS, CONF_ACS, CONF_DIRECT_ELECTRICS, CONF_GAS_CONVECTORS, CONF_LEGACY_AUTOMATIONS):
        if k in raw:
            val = raw[k]
            out[k] = list(dict.fromkeys(str(x) for x in val if x)) if isinstance(val, list) else []

    float_bounds = {
        CONF_BUFFER_MIN: (25.0, 65.0),
        CONF_BUFFER_MAX_SAFETY: (60.0, 95.0),
        CONF_RETURN_MIN: (20.0, 50.0),
        CONF_PV_COVERAGE_PCT: (40.0, 150.0),
        CONF_AC_UNIT_WATTS: (200.0, 3500.0),
        CONF_DC_INVERTER_MANUAL_BASELINE_W: (0.0, 10000.0),
        CONF_BATTERY_CAPACITY_KWH: (1.0, 200.0),
        CONF_SOC_START: (20.0, 98.0),
        CONF_SOC_STOP: (10.0, 90.0),
        CONF_OUTDOOR_BIVALENT: (-15.0, 15.0),
        CONF_SOLAR_PAUSE_MIN_OUTDOOR_TEMP: (-20.0, 10.0),
        CONF_INDOOR_MIN_TEMP: (16.0, 25.0),
        CONF_AWAY_BUFFER_DELTA: (0.5, 10.0),
        CONF_AC_AWAY_TARGET: (16.0, 22.0),
        CONF_FROST_TEMP: (16.0, 22.0),
        CONF_SUMMER_CUTOFF: (12.0, 28.0),
        CONF_BOOST_DELTA_TEMP: (0.5, 5.0),
        CONF_BOOST_COOL_DELTA_TEMP: (0.5, 5.0),
        CONF_KIDS_MIN_TEMP: (16.0, 24.0),
        CONF_KIDS_MAX_TEMP: (18.0, 26.0),
        CONF_FIRE_REMINDER_BUFFER_TEMP: (35.0, 65.0),
        CONF_SOLAR_THERMAL_START_DELTA: (2.0, 20.0),
        CONF_SOLAR_THERMAL_STOP_DELTA: (0.5, 10.0),
        CONF_SOLAR_THERMAL_MAX_TEMP: (50.0, 95.0),
        CONF_A2W_BIVALENT: (-20.0, 10.0),
        CONF_A2W_BUFFER_TARGET: (30.0, 60.0),
        CONF_A2W_PV_BOOST_DELTA: (0.0, 15.0),
        CONF_A2W_COOL_MIN_FLOW: (7.0, 22.0),
        CONF_A2W_DEW_POINT_MARGIN: (0.5, 6.0),
        CONF_GAS_BUFFER_MIN: (30.0, 70.0),
        CONF_GAS_BUFFER_MAX: (35.0, 80.0),
        CONF_COOLING_OUTDOOR_START: (18.0, 35.0),
        CONF_OVERRIDE_MIN_TEMP: (16.0, 22.0),
        CONF_OVERRIDE_MAX_TEMP: (20.0, 30.0),
        CONF_FORECAST_SOLAR_WAIT_WATTS: (300.0, 15000.0),
        CONF_FORECAST_SOLAR_WAIT_DELTA: (0.2, 2.0),
        CONF_FORECAST_PREHEAT_COLD_TEMP: (-20.0, 10.0),
        CONF_FORECAST_PREHEAT_DELTA: (0.5, 2.0),
        CONF_WC_OUTDOOR_HIGH: (5.0, 25.0),
        CONF_WC_FLOW_LOW: (20.0, 50.0),
        CONF_WC_OUTDOOR_LOW: (-25.0, 5.0),
        CONF_WC_FLOW_HIGH: (30.0, 75.0),
        CONF_WC_ROOM_FEEDBACK_GAIN: (0.0, 4.0),
        CONF_PUMP_COLD_START_MARGIN: (0.0, 10.0),
        CONF_PUMP_ECO_IDLE_LOSS_KW: (0.0, 15.0),
        CONF_DIRECT_ELECTRIC_UNIT_WATTS: (100.0, 15000.0),
        CONF_GAS_CONVECTOR_HEAT_THRESHOLD: (25.0, 90.0),
    }
    for k, (lo, hi) in float_bounds.items():
        if k in raw and raw[k] not in (None, ""):
            try:
                v = float(raw[k])
            except (TypeError, ValueError):
                return out, f"Invalid number for {k}"
            if k == CONF_FROST_TEMP and v < 16.0:
                return out, "frost_min_16"
            out[k] = min(hi, max(lo, v))

    int_bounds = {
        CONF_PV_START_DELAY: (30, 900),
        CONF_PV_STOP_DELAY: (60, 1800),
        CONF_AC_STAGGER_SEC: (0, 30),
        CONF_AWAY_START_HOUR: (12, 23),
        CONF_AC_MIN_RUN_MIN: (0, 60),
        CONF_AC_MIN_OFF_MIN: (0, 60),
        CONF_WINDOW_DELAY_SEC: (0, 600),
        CONF_WINDOW_CLOSE_DELAY_SEC: (0, 600),
        CONF_MANUAL_OVERRIDE_MIN: (0, 480),
        CONF_STARTUP_GRACE_SEC: (0, 600),
        CONF_NIGHT_FAN_START_HOUR: (0, 23),
        CONF_NIGHT_FAN_END_HOUR: (0, 23),
        CONF_DYNAMIC_AC_CALIB_INTERVAL_MIN: (1, 60),
        CONF_BOOST_MINUTES: (10, 240),
        CONF_FIRE_REMINDER_START_HOUR: (0, 23),
        CONF_FIRE_REMINDER_END_HOUR: (0, 23),
        CONF_PUMP_ECO_PREHEAT_MIN: (1, 60),
        CONF_PUMP_ECO_MIN_RUN_MIN: (2, 60),
        CONF_PUMP_ECO_MIN_OFF_MIN: (2, 60),
        CONF_PUMP_ECO_OVERRUN_MIN: (0, 15),
        CONF_BUFFER_VOLUME_LITERS: (0, 5000),
        CONF_KIDS_PIN_UNLOCK_MIN: (1, 120),
        CONF_OPTIMAL_START_MAX_LEAD_MIN: (10, 180),
        CONF_OPTIMAL_STOP_MAX_LEAD_MIN: (5, 120),
        CONF_SOURCE_FAULT_TIMEOUT_MIN: (0, 45),
        CONF_SOURCE_MIN_DWELL_MIN: (0, 60),
        CONF_ANALYTICS_RETENTION_DAYS: (0, 3650),
        CONF_DIRECT_ELECTRIC_MIN_SWITCH_SEC: (0, 600),
        CONF_GAS_CONVECTOR_MIN_SWITCH_SEC: (0, 900),
        CONF_ML_RETENTION_DAYS: (7, 3650),
        CONF_AI_ML_POLL_INTERVAL_MIN: (10, 1440),
    }
    for k, (lo, hi) in int_bounds.items():
        if k in raw and raw[k] not in (None, ""):
            try:
                v = int(round(float(raw[k])))
            except (TypeError, ValueError):
                return out, f"Invalid integer for {k}"
            out[k] = min(hi, max(lo, v))

    if CONF_KIDS_PIN in raw:
        raw_pin = str(raw[CONF_KIDS_PIN] or "").strip()
        if not raw_pin:
            out[CONF_KIDS_PIN] = ""
        else:
            digits = re.sub(r"\D", "", raw_pin)
            if digits != raw_pin or not (4 <= len(digits) <= 8):
                return out, "Kids PIN must be 4–8 digits (or leave empty to disable)"
            out[CONF_KIDS_PIN] = digits

    k_min = float(out.get(CONF_KIDS_MIN_TEMP, DEFAULT_KIDS_MIN_TEMP))
    k_max = float(out.get(CONF_KIDS_MAX_TEMP, DEFAULT_KIDS_MAX_TEMP))
    if k_max < k_min + 0.5:
        out[CONF_KIDS_MAX_TEMP] = min(26.0, round((k_min + 0.5) * 2) / 2)

    subs = infer_subsystems(out)
    if subs[CONF_HAS_BATTERY]:
        if float(out.get(CONF_SOC_STOP, DEFAULT_SOC_STOP)) >= float(out.get(CONF_SOC_START, DEFAULT_SOC_START)):
            return out, "soc_stop_must_be_lower"
    if subs[CONF_HAS_SOLAR_THERMAL]:
        if float(out.get(CONF_SOLAR_THERMAL_STOP_DELTA, DEFAULT_SOLAR_THERMAL_STOP_DELTA)) >= float(out.get(CONF_SOLAR_THERMAL_START_DELTA, DEFAULT_SOLAR_THERMAL_START_DELTA)):
            return out, "solar_stop_must_be_lower"
    if subs[CONF_HAS_GAS]:
        if float(out.get(CONF_GAS_BUFFER_MIN, DEFAULT_GAS_BUFFER_MIN)) >= float(out.get(CONF_GAS_BUFFER_MAX, DEFAULT_GAS_BUFFER_MAX)):
            return out, "gas_min_must_be_lower"
    if float(out.get(CONF_OVERRIDE_MIN_TEMP, DEFAULT_OVERRIDE_MIN_TEMP)) >= float(out.get(CONF_OVERRIDE_MAX_TEMP, DEFAULT_OVERRIDE_MAX_TEMP)):
        return out, "override_min_must_be_lower"

    return out, None


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/save_config",
    vol.Optional("entry_id"): str,
    vol.Required("config"): dict,
})
@websocket_api.async_response
async def ws_save_config(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return

    entry = hass.config_entries.async_get_entry(coord.entry_id)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "ConfigEntry not found")
        return

    current = {**entry.data, **entry.options}
    updated, err = _sanitize_config_payload(current, msg["config"])
    if err:
        connection.send_error(msg["id"], "invalid_config", err)
        return

    # Update in-memory coord.cfg immediately so any get_state before HA finishes async_reload
    # never hands back stale values (prevents Settings/SCADA drawer rollback bug!).
    coord.cfg.update(updated)
    if CONF_DC_INVERTER_ROLLING_WINDOW_H in updated:
        coord.analytics.set_dc_beta_rolling_window_hours(int(updated[CONF_DC_INVERTER_ROLLING_WINDOW_H]))
    hass.config_entries.async_update_entry(entry, options=updated)
    connection.send_result(msg["id"], {"ok": True, "config": updated})




BACKUP_SUBSYSTEM_KEYS = frozenset({
    CONF_HAS_BUFFER,
    CONF_HAS_FANCOILS,
    CONF_HAS_ACS,
    CONF_HAS_PV,
    CONF_HAS_BATTERY,
    CONF_HAS_SOLAR_THERMAL,
    CONF_HAS_A2W,
    CONF_HAS_GAS,
    CONF_HAS_DIRECT_ELECTRIC,
    CONF_HAS_GAS_CONVECTOR,
})

BACKUP_SINGLE_ENTITY_KEYS = frozenset({
    CONF_BUFFER_TEMP,
    CONF_FLOW_TEMP,
    CONF_RETURN_TEMP,
    CONF_INDOOR_TEMP,
    CONF_INDOOR_HUMIDITY,
    CONF_OUTDOOR_TEMP,
    CONF_PUMP_SWITCH,
    CONF_PV_POWER,
    CONF_LOAD_POWER,
    CONF_BATTERY_SOC,
    CONF_BATTERY_POWER,
    CONF_PRESENCE_ENTITY,
    CONF_SOLAR_THERMAL_FLOW,
    CONF_SOLAR_THERMAL_RETURN,
    CONF_SOLAR_THERMAL_PUMP,
    CONF_SOLAR_THERMAL_BUFFER,
    CONF_A2W_CLIMATE,
    CONF_A2W_SWITCH,
    CONF_A2W_FLOW,
    CONF_A2W_RETURN,
    CONF_A2W_POWER,
    CONF_A2W_BUFFER,
    CONF_GAS_CLIMATE,
    CONF_GAS_SWITCH,
    CONF_GAS_FLOW,
    CONF_GAS_RETURN,
    CONF_GAS_BUFFER,
    CONF_PV_FORECAST_SENSOR,
})

BACKUP_LIST_ENTITY_KEYS = frozenset({
    CONF_FANCOILS,
    CONF_ACS,
    CONF_DIRECT_ELECTRICS,
    CONF_GAS_CONVECTORS,
    CONF_LEGACY_AUTOMATIONS,
})

BACKUP_ALL_ENTITY_AND_SUB_KEYS = BACKUP_SUBSYSTEM_KEYS | BACKUP_SINGLE_ENTITY_KEYS | BACKUP_LIST_ENTITY_KEYS

DEVICE_SETTING_KEYS = (
    "enabled",
    "priority",
    "temp_offset",
    "hysteresis_on",
    "hysteresis_off",
    "can_cool",
    "can_trigger_pump",
    "room_temp_sensor",
    "window_sensors",
    "mirror_thermostats",
    "emitter_type",
    "power_watts",
    "power_stages",
    "power_stage_entity",
    "power_sensor",
    "frost_only",
    "frost_behavior",
    "use_custom_schedule",
    "isolation_valve",
    "isolation_valve_delay_sec",
)


def _collect_backup_entity_labels(hass: HomeAssistant, cfg: dict, sched: dict, runtime: dict) -> dict[str, str]:
    """Captures friendly_name for every entity referenced in a backup for easy future remapping."""
    eids: set[str] = set()
    for k in BACKUP_SINGLE_ENTITY_KEYS:
        v = cfg.get(k)
        if isinstance(v, str) and v.strip():
            eids.add(v.strip())
    for k in BACKUP_LIST_ENTITY_KEYS:
        v = cfg.get(k)
        if isinstance(v, list):
            for x in v:
                if isinstance(x, str) and x.strip():
                    eids.add(x.strip())

    profiles = sched.get("profiles") if isinstance(sched.get("profiles"), dict) else {}
    for prof in profiles.values():
        if not isinstance(prof, dict):
            continue
        devs = prof.get("devices") if isinstance(prof.get("devices"), dict) else {}
        for dev_id, dev_cfg in devs.items():
            eids.add(str(dev_id))
            if isinstance(dev_cfg, dict):
                for dk_e in ("room_temp_sensor", "isolation_valve"):
                    dv_e = dev_cfg.get(dk_e)
                    if isinstance(dv_e, str) and dv_e.strip():
                        eids.add(dv_e.strip())
                for lst_k in ("window_sensors", "mirror_thermostats"):
                    for x in dev_cfg.get(lst_k) or []:
                        if isinstance(x, str) and x.strip():
                            eids.add(x.strip())

    for rm in sched.get("rooms") or []:
        if not isinstance(rm, dict):
            continue
        for k in ("room_temp_sensor", "room_humidity_sensor", "presence_sensor"):
            v = rm.get(k)
            if isinstance(v, str) and v.strip():
                eids.add(v.strip())
        for lst_k in ("devices", "hybrid_mirror_thermostats", "wall_thermostats"):
            for x in rm.get(lst_k) or []:
                if isinstance(x, str) and x.strip():
                    eids.add(x.strip())

    for circ in sched.get("heating_circuits") or []:
        if not isinstance(circ, dict):
            continue
        for k in ("control_entity", "flow_temp_sensor", "return_temp_sensor"):
            v = circ.get(k)
            if isinstance(v, str) and v.strip():
                eids.add(v.strip())
        for x in circ.get("devices") or []:
            if isinstance(x, str) and x.strip():
                eids.add(x.strip())

    for eid in (runtime.get("dynamic_offsets") or {}).keys():
        if isinstance(eid, str) and eid.strip():
            eids.add(eid.strip())

    labels: dict[str, str] = {}
    for eid in sorted(eids):
        st = hass.states.get(eid)
        if st is not None:
            labels[eid] = str(st.attributes.get("friendly_name") or eid)
    return labels


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/export_backup",
    vol.Optional("entry_id"): str,
    vol.Optional("format", default="json"): vol.In(["json", "zip"]),
    vol.Optional("include_analytics", default=True): bool,
})
@websocket_api.async_response
async def ws_export_backup(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Exports a complete, portable configuration backup as JSON or unified ZIP (+ analytics.db snapshot)."""
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return

    from homeassistant.util import dt as dt_util

    cfg_out = {**coord.cfg, **infer_subsystems(coord.cfg)}
    cfg_out[CONF_AI_ML_API_KEY] = ""
    sched_out = coord.schedule.get_snapshot()
    runtime_out = coord.export_runtime_backup()
    labels = _collect_backup_entity_labels(hass, cfg_out, sched_out, runtime_out)

    now_dt = dt_util.now()
    backup = {
        "format": "hybrid_heating_full_backup",
        "schema_version": 1,
        "app_version": VERSION,
        "exported_at": now_dt.isoformat(),
        "config": cfg_out,
        "schedule": sched_out,
        "runtime": runtime_out,
        "entity_labels": labels,
    }

    if msg.get("format") == "zip":
        include_analytics = bool(msg.get("include_analytics", True))
        db_bytes: bytes | None = None
        if include_analytics and hasattr(coord, "analytics") and coord.analytics is not None:
            try:
                db_bytes = await coord.analytics.async_export_snapshot_bytes()
            except Exception as err:
                connection.send_error(msg["id"], "analytics_backup_failed", str(err))
                return
        zip_bytes = build_backup_zip_bytes(backup, db_bytes)
        today_str = now_dt.strftime("%Y-%m-%d")
        connection.send_result(msg["id"], {
            "format": "zip",
            "filename": f"hybrid-heating-backup-v{VERSION}-{today_str}.zip",
            "zip_base64": base64.b64encode(zip_bytes).decode("ascii"),
            "has_analytics": db_bytes is not None,
            "analytics_bytes": len(db_bytes) if db_bytes is not None else 0,
            "zip_bytes": len(zip_bytes),
        })
        return

    connection.send_result(msg["id"], {"backup": backup})


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/inspect_backup_zip",
    vol.Optional("entry_id"): str,
    vol.Required("zip_base64"): str,
})
@websocket_api.async_response
async def ws_inspect_backup_zip(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Securely inspects an uploaded ZIP backup (config.json + optional validated analytics.db)."""
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return
    try:
        zip_bytes = base64.b64decode(msg["zip_base64"], validate=True)
    except Exception as err:
        connection.send_error(msg["id"], "invalid_zip", f"Invalid base64 payload: {err}")
        return

    try:
        executor = getattr(hass, "async_add_executor_job", None)
        if callable(executor):
            info = await executor(inspect_backup_zip_bytes, zip_bytes)
        else:
            info = inspect_backup_zip_bytes(zip_bytes)
    except Exception as err:
        connection.send_error(msg["id"], "invalid_zip", str(err))
        return

    connection.send_result(msg["id"], info)


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/restore_backup",
    vol.Optional("entry_id"): str,
    vol.Required("backup"): dict,
    vol.Required("options"): dict,
    vol.Optional("device_mapping"): dict,
    vol.Optional("entity_mapping"): dict,
    vol.Optional("analytics_zip_base64"): str,
})
@websocket_api.async_response
async def ws_restore_backup(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Selectively restores config parameters, subsystems, entities, schedules, rooms, circuits & runtime with entity remapping."""
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return

    entry = hass.config_entries.async_get_entry(coord.entry_id)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "ConfigEntry not found")
        return

    raw_backup = msg["backup"]
    opts = msg.get("options") or {}
    restore_parameters = bool(opts.get("restore_parameters", False))
    restore_subsystems = bool(opts.get("restore_subsystems", False))
    restore_system_entities = bool(opts.get("restore_system_entities", False))
    restore_schedules = bool(opts.get("restore_schedules", False))
    restore_device_settings = bool(opts.get("restore_device_settings", False))
    restore_rooms_circuits = bool(opts.get("restore_rooms_circuits", False))
    restore_runtime_tuning = bool(opts.get("restore_runtime_tuning", False))
    restore_analytics_db = bool(opts.get("restore_analytics_db", False))

    raw_dmap = msg.get("device_mapping") if isinstance(msg.get("device_mapping"), dict) else {}
    device_mapping: dict[str, str] = {str(k).strip(): str(v or "").strip() for k, v in raw_dmap.items() if str(k).strip()}

    raw_emap = msg.get("entity_mapping") if isinstance(msg.get("entity_mapping"), dict) else {}
    entity_mapping: dict[str, str] = {str(k).strip(): str(v or "").strip() for k, v in raw_emap.items() if str(k).strip()}

    backup_cfg = raw_backup.get("config") if isinstance(raw_backup.get("config"), dict) else None
    backup_runtime = raw_backup.get("runtime") if isinstance(raw_backup.get("runtime"), dict) else None
    if isinstance(raw_backup.get("schedule"), dict):
        backup_sched = raw_backup["schedule"]
    elif isinstance(raw_backup.get("profiles"), dict) or isinstance(raw_backup.get("devices"), dict):
        # Backward compatibility: legacy schedule-only backup JSON
        backup_sched = raw_backup
    else:
        backup_sched = None

    def _resolve_device(old_id: str) -> str | None:
        s = str(old_id or "").strip()
        if not s:
            return None
        if s in device_mapping:
            mapped = device_mapping[s]
            return mapped if mapped else None
        return s

    def _resolve_aux_entity(old_id: str | None, current_val: str | None = None) -> str | None:
        s = str(old_id or "").strip()
        if not s:
            return None
        if s in entity_mapping:
            mapped = entity_mapping[s]
            if mapped == "__keep__":
                return current_val
            return mapped if mapped else None
        return s

    def _resolve_aux_list(old_list: list | None) -> list[str]:
        if not isinstance(old_list, list):
            return []
        res: list[str] = []
        for item in old_list:
            resolved = _resolve_aux_entity(str(item))
            if resolved and resolved not in res:
                res.append(resolved)
        return res

    restored_sections: list[str] = []
    remapped_devices = sum(1 for k, v in device_mapping.items() if v and v != k)
    remapped_entities = sum(1 for k, v in entity_mapping.items() if v and v not in (k, "__keep__"))

    # 1) Build updated ConfigEntry options (if any config category selected)
    current_cfg = {**entry.data, **entry.options}
    cfg_patch: dict = {}
    config_changed = False

    if backup_cfg is not None:
        if restore_subsystems:
            for k in BACKUP_SUBSYSTEM_KEYS:
                if k in backup_cfg:
                    cfg_patch[k] = bool(backup_cfg[k])
            restored_sections.append("subsystems")

        if restore_parameters:
            for k, v in backup_cfg.items():
                if k not in BACKUP_ALL_ENTITY_AND_SUB_KEYS:
                    cfg_patch[k] = copy.deepcopy(v)
            restored_sections.append("parameters")

        if restore_system_entities:
            for k in BACKUP_SINGLE_ENTITY_KEYS:
                if k in backup_cfg:
                    cfg_patch[k] = _resolve_aux_entity(backup_cfg.get(k), current_cfg.get(k))
            for k in (CONF_FANCOILS, CONF_ACS):
                if k in backup_cfg and isinstance(backup_cfg[k], list):
                    mapped_devs: list[str] = []
                    for dev_id in backup_cfg[k]:
                        rdev = _resolve_device(str(dev_id))
                        if rdev and rdev not in mapped_devs:
                            mapped_devs.append(rdev)
                    cfg_patch[k] = mapped_devs
            if CONF_LEGACY_AUTOMATIONS in backup_cfg and isinstance(backup_cfg[CONF_LEGACY_AUTOMATIONS], list):
                cfg_patch[CONF_LEGACY_AUTOMATIONS] = _resolve_aux_list(backup_cfg[CONF_LEGACY_AUTOMATIONS])
            restored_sections.append("system_entities")

    updated_cfg = dict(current_cfg)
    if cfg_patch:
        updated_cfg, err = _sanitize_config_payload(current_cfg, cfg_patch)
        if err:
            connection.send_error(msg["id"], "invalid_config", err)
            return
        config_changed = True

    # Determine effective fancoil/AC lists BEFORE saving schedule so _normalize() preserves remapped/restored devices!
    target_fancoils = list(updated_cfg.get(CONF_FANCOILS, coord.schedule.fancoils))
    target_acs = list(updated_cfg.get(CONF_ACS, coord.schedule.acs))
    valid_target_devices = set(target_fancoils) | set(target_acs)

    # 2) Build merged schedule snapshot
    schedule_changed = False
    old_room_sig = [(r["id"], r["name"]) for r in coord.schedule.get_rooms()]
    merged_sched = coord.schedule.get_snapshot()

    if backup_sched is not None and (restore_schedules or restore_device_settings or restore_rooms_circuits):
        backup_profiles = backup_sched.get("profiles")
        if not isinstance(backup_profiles, dict):
            # Legacy flat schedule format
            backup_profiles = {
                SEASON_WINTER: backup_sched,
                SEASON_SUMMER: backup_sched,
            }

        if restore_schedules:
            if backup_sched.get("active_season") in SEASONS:
                merged_sched["active_season"] = backup_sched["active_season"]
            if "selected_template_id" in backup_sched:
                merged_sched["selected_template_id"] = backup_sched.get("selected_template_id")

        if restore_schedules or restore_device_settings:
            cur_profiles = merged_sched.get("profiles") or {}
            for season in SEASONS:
                b_prof = backup_profiles.get(season)
                if not isinstance(b_prof, dict):
                    continue
                c_prof = copy.deepcopy(cur_profiles.get(season) or {})
                c_devs = c_prof.get("devices") if isinstance(c_prof.get("devices"), dict) else {}

                if restore_schedules:
                    if "cycle_weeks" in b_prof:
                        c_prof["cycle_weeks"] = b_prof["cycle_weeks"]
                    if "cycle_start_monday" in b_prof:
                        c_prof["cycle_start_monday"] = b_prof["cycle_start_monday"]
                    if isinstance(b_prof.get("master_weeks"), dict):
                        c_prof["master_weeks"] = copy.deepcopy(b_prof["master_weeks"])
                    if isinstance(b_prof.get("special_days"), list):
                        c_prof["special_days"] = copy.deepcopy(b_prof["special_days"])
                    # Remap templates per device
                    if isinstance(b_prof.get("templates"), dict):
                        new_templates: dict = {}
                        for tid, tpl in b_prof["templates"].items():
                            if not isinstance(tpl, dict):
                                continue
                            b_tdevs = tpl.get("devices") if isinstance(tpl.get("devices"), dict) else {}
                            mapped_tdevs: dict = {}
                            for old_dev, hrs in b_tdevs.items():
                                new_dev = _resolve_device(old_dev)
                                if new_dev and new_dev in valid_target_devices:
                                    mapped_tdevs[new_dev] = copy.deepcopy(hrs)
                            new_templates[str(tid)] = {
                                "name": str(tpl.get("name", tid)),
                                "devices": mapped_tdevs,
                            }
                        c_prof["templates"] = new_templates

                b_devs = b_prof.get("devices") if isinstance(b_prof.get("devices"), dict) else {}
                for old_dev, b_dev_cfg in b_devs.items():
                    if not isinstance(b_dev_cfg, dict):
                        continue
                    new_dev = _resolve_device(old_dev)
                    if not new_dev or new_dev not in valid_target_devices:
                        continue
                    target_entry = copy.deepcopy(c_devs.get(new_dev) or {})
                    if restore_schedules and isinstance(b_dev_cfg.get("weeks"), dict):
                        target_entry["weeks"] = copy.deepcopy(b_dev_cfg["weeks"])
                    if restore_device_settings:
                        for dk in DEVICE_SETTING_KEYS:
                            if dk not in b_dev_cfg:
                                continue
                            if dk in ("room_temp_sensor", "isolation_valve"):
                                target_entry[dk] = _resolve_aux_entity(
                                    b_dev_cfg.get(dk), target_entry.get(dk)
                                ) or ""
                            elif dk in ("window_sensors", "mirror_thermostats"):
                                target_entry[dk] = _resolve_aux_list(b_dev_cfg.get(dk))
                            else:
                                target_entry[dk] = copy.deepcopy(b_dev_cfg[dk])
                    c_devs[new_dev] = target_entry

                c_prof["devices"] = c_devs
                cur_profiles[season] = c_prof

            merged_sched["profiles"] = cur_profiles
            active_s = merged_sched.get("active_season", SEASON_WINTER)
            if active_s in cur_profiles:
                merged_sched.update(copy.deepcopy(cur_profiles[active_s]))
            schedule_changed = True
            if restore_schedules:
                restored_sections.append("schedules")
            if restore_device_settings:
                restored_sections.append("device_settings")

        if restore_rooms_circuits:
            if isinstance(backup_sched.get("rooms"), list):
                remapped_rooms = []
                for rm in backup_sched["rooms"]:
                    if not isinstance(rm, dict):
                        continue
                    nrm = copy.deepcopy(rm)
                    r_devs: list[str] = []
                    for d in rm.get("devices") or []:
                        rd = _resolve_device(str(d))
                        if rd and rd in valid_target_devices and rd not in r_devs:
                            r_devs.append(rd)
                    nrm["devices"] = r_devs
                    nrm["room_temp_sensor"] = _resolve_aux_entity(rm.get("room_temp_sensor")) or ""
                    nrm["room_humidity_sensor"] = _resolve_aux_entity(rm.get("room_humidity_sensor")) or ""
                    nrm["presence_sensor"] = _resolve_aux_entity(rm.get("presence_sensor")) or ""
                    nrm["hybrid_mirror_thermostats"] = _resolve_aux_list(rm.get("hybrid_mirror_thermostats"))
                    nrm["wall_thermostats"] = _resolve_aux_list(rm.get("wall_thermostats"))
                    remapped_rooms.append(nrm)
                merged_sched["rooms"] = remapped_rooms

            if isinstance(backup_sched.get("passive_gas_convectors"), list):
                new_pg = []
                for pg in backup_sched["passive_gas_convectors"]:
                    if not isinstance(pg, dict):
                        continue
                    pg_copy = copy.deepcopy(pg)
                    if pg_copy.get("indicator_entity"):
                        pg_copy["indicator_entity"] = _resolve_aux_entity(pg_copy["indicator_entity"], "") or ""
                    new_pg.append(pg_copy)
                merged_sched["passive_gas_convectors"] = new_pg
            if isinstance(backup_sched.get("heating_circuits"), list):
                remapped_circuits = []
                for circ in backup_sched["heating_circuits"]:
                    if not isinstance(circ, dict):
                        continue
                    nc = copy.deepcopy(circ)
                    c_devs: list[str] = []
                    for d in circ.get("devices") or []:
                        rd = _resolve_device(str(d))
                        if rd and rd in valid_target_devices and rd not in c_devs:
                            c_devs.append(rd)
                    nc["devices"] = c_devs
                    nc["control_entity"] = _resolve_aux_entity(circ.get("control_entity")) or ""
                    nc["flow_temp_sensor"] = _resolve_aux_entity(circ.get("flow_temp_sensor")) or ""
                    nc["return_temp_sensor"] = _resolve_aux_entity(circ.get("return_temp_sensor")) or ""
                    remapped_circuits.append(nc)
                merged_sched["heating_circuits"] = remapped_circuits

            schedule_changed = True
            restored_sections.append("rooms_circuits")

    # Apply target device lists before persisting schedule so newly restored devices aren't stripped
    if schedule_changed:
        coord.schedule.fancoils = target_fancoils
        coord.schedule.acs = target_acs
        saved_sched = await coord.schedule.async_save(merged_sched)
    else:
        saved_sched = coord.schedule.get_snapshot()

    # 3) Apply runtime learned tuning (if selected)
    if restore_runtime_tuning and backup_runtime is not None:
        await coord.async_restore_runtime_backup(backup_runtime, device_mapping=device_mapping)
        restored_sections.append("runtime_tuning")

    # 3b) Optionally restore analytics SQLite database from ZIP package
    analytics_restored_info = None
    if restore_analytics_db and msg.get("analytics_zip_base64") and hasattr(coord, "analytics") and coord.analytics is not None:
        try:
            zip_bytes = base64.b64decode(msg["analytics_zip_base64"], validate=True)
            executor = getattr(hass, "async_add_executor_job", None)
            if callable(executor):
                db_bytes = await executor(extract_analytics_from_zip_bytes, zip_bytes)
            else:
                db_bytes = extract_analytics_from_zip_bytes(zip_bytes)
            if not db_bytes:
                connection.send_error(msg["id"], "invalid_analytics_db", "ZIP archive does not contain analytics.db")
                return
            an_res = await coord.analytics.async_restore_from_bytes(db_bytes)
            analytics_restored_info = an_res.get("restored_info")
            restored_sections.append("analytics_db")
        except Exception as err:
            connection.send_error(msg["id"], "invalid_analytics_db", f"Analytics DB restore failed: {err}")
            return

    # 4) Persist ConfigEntry options (triggers HA async reload) or refresh coordinator
    reloaded = False
    if config_changed:
        coord.cfg.update(updated_cfg)
        hass.config_entries.async_update_entry(entry, options=updated_cfg)
        reloaded = True
    else:
        new_room_sig = [(r["id"], r["name"]) for r in coord.schedule.get_rooms()]
        coord.reset_applied_keys()
        await coord.async_request_refresh()
        if old_room_sig != new_room_sig:
            hass.async_create_task(hass.config_entries.async_reload(coord.entry_id))
            reloaded = True

    connection.send_result(msg["id"], {
        "ok": True,
        "restored_sections": restored_sections,
        "analytics_restored_info": analytics_restored_info,
        "remapped_devices": remapped_devices,
        "remapped_entities": remapped_entities,
        "reloaded": reloaded,
        "config": updated_cfg,
        "schedule": saved_sched,
        "status": coord.data or {},
    })


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/action",
    vol.Optional("entry_id"): str,
    vol.Optional("lang"): str,
    vol.Optional("entity_id"): str,
    vol.Optional("room_id"): str,
    vol.Optional("temp"): vol.Coerce(float),
    vol.Optional("hvac_mode"): vol.In(["heat", "cool", "off"]),
    vol.Optional("control_mode"): vol.In(CONTROL_MODES),
    vol.Optional("pause_mode"): vol.In(PAUSE_BEHAVIORS),
    vol.Optional("restore_legacy"): bool,
    vol.Optional("learning_mode"): vol.In(["cycle", "template"]),
    vol.Optional("duration_days"): vol.Coerce(int),
    vol.Optional("target_season"): vol.In(["winter", "summer"]),
    vol.Optional("template_name"): str,
    vol.Optional("template_option"): str,
    vol.Optional("season"): vol.In(["winter", "summer"]),
    vol.Optional("enabled"): bool,
    vol.Optional("eco_mode"): vol.In(PUMP_ECO_MODES),
    vol.Optional("preheat_min"): vol.Coerce(int),
    vol.Optional("source"): str,
    vol.Optional("pin"): str,
    vol.Optional("min_temp"): vol.Coerce(float),
    vol.Optional("max_temp"): vol.Coerce(float),
    vol.Optional("merge_only_sampled"): bool,
    vol.Optional("preset_id"): str,
    vol.Optional("stage_watts"): vol.Coerce(int),
    vol.Optional("clear_hourly"): bool,
    vol.Required("action"): vol.In([
        "toggle_automation",
        "set_control_mode",
        "pause_with_mode",
        "toggle_auto_away",
        "toggle_dry_run",
        "clear_away_today",
        "clear_manual_override",
        "clear_room_override",
        "set_room_override",
        "set_device_override",
        "select_schedule_template",
        "set_season_profile",
        "start_boost",
        "cancel_boost",
        "start_room_boost",
        "cancel_room_boost",
        "set_pump_eco",
        "reset_pump_eco_learning",
        "set_kids_control",
        "unlock_kids_pin",
        "lock_kids_pin",
        "clear_decision_log",
        "reset_dynamic_calibration",
        "learning_start",
        "learning_stop",
        "learning_apply",
        "learning_discard",
        "force_refresh",
        "add_hu_holidays",
        "apply_preset",
        "reset_source_faults",
        "reset_dc_inverter_beta",
        "set_dc_inverter_beta_baseline",
    ]),
})
@websocket_api.async_response
async def ws_action(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return

    act = msg["action"]
    extra = {}
    if act == "toggle_automation":
        if coord.automation_enabled:
            pm = coord.cfg.get(CONF_PAUSE_BEHAVIOR, PAUSE_BEHAVIOR_ONLY)
            await coord.async_pause_with_mode(pm)
        else:
            await coord.async_set_control_mode(CONTROL_MODE_AUTO)
    elif act == "set_control_mode":
        new_cm = msg.get("control_mode", CONTROL_MODE_AUTO)
        if new_cm == CONTROL_MODE_PAUSED:
            pm = coord.cfg.get(CONF_PAUSE_BEHAVIOR, PAUSE_BEHAVIOR_ONLY)
            await coord.async_pause_with_mode(pm)
        else:
            await coord.async_set_control_mode(new_cm)
    elif act == "pause_with_mode":
        await coord.async_pause_with_mode(
            msg.get("pause_mode", PAUSE_BEHAVIOR_ONLY),
            restore_legacy=msg.get("restore_legacy"),
        )
    elif act == "toggle_auto_away":
        coord.auto_away_enabled = not coord.auto_away_enabled
        if not coord.auto_away_enabled:
            coord.clear_away_for_today()
    elif act == "toggle_dry_run":
        new_dry = not bool(coord.cfg.get(CONF_DRY_RUN, False))
        coord.cfg[CONF_DRY_RUN] = new_dry
        entry = hass.config_entries.async_get_entry(coord.entry_id)
        if entry is not None:
            merged = {**entry.data, **entry.options, CONF_DRY_RUN: new_dry}
            hass.config_entries.async_update_entry(entry, options=merged)
        coord._log_decision("dry_run_toggled", {"state": "ON" if new_dry else "OFF"})
        extra["dry_run"] = new_dry
    elif act == "clear_away_today":
        coord.clear_away_for_today()
    elif act == "clear_manual_override":
        coord.clear_manual_override(entity_id=msg.get("entity_id"))
    elif act == "clear_room_override":
        coord.clear_manual_override(room_id=msg.get("room_id"))
    elif act == "set_room_override":
        rid = msg.get("room_id")
        if not rid:
            connection.send_error(msg["id"], "invalid_format", "room_id is required")
            return
        src = str(msg.get("source") or "dashboard_card")
        is_cool = bool((coord.data or {}).get("cooling_mode_active", False))
        mode_str = msg.get("hvac_mode") or ("cool" if is_cool else "heat")
        temp_val = msg.get("temp")
        eff_temp = float(temp_val) if (temp_val is not None and mode_str != "off") else None
        if src == "kids":
            if not coord.is_kids_control_allowed():
                connection.send_error(msg["id"], "kids_locked", "Kids card control is currently locked by parent")
                return
            if eff_temp is not None:
                k_lo = float(coord.cfg.get(CONF_KIDS_MIN_TEMP, DEFAULT_KIDS_MIN_TEMP))
                k_hi = float(coord.cfg.get(CONF_KIDS_MAX_TEMP, DEFAULT_KIDS_MAX_TEMP))
                eff_temp = round(max(k_lo, min(k_hi, eff_temp)) * 2) / 2
        coord.set_room_manual_override(
            rid,
            mode=mode_str,
            temp=eff_temp,
            source="kids_card" if src == "kids" else "dashboard_card",
        )
        await coord._async_persist_runtime()
    elif act == "set_device_override":
        eid = msg.get("entity_id")
        if not eid:
            connection.send_error(msg["id"], "invalid_format", "entity_id is required")
            return
        is_cool = bool((coord.data or {}).get("cooling_mode_active", False))
        mode_str = msg.get("hvac_mode") or ("cool" if is_cool else "heat")
        temp_val = msg.get("temp")
        coord.set_device_manual_override(
            eid,
            mode=mode_str,
            temp=float(temp_val) if (temp_val is not None and mode_str != "off") else None,
            source="dashboard_card",
            stage_watts=int(msg["stage_watts"]) if msg.get("stage_watts") is not None else None,
        )
        await coord._async_persist_runtime()
    elif act == "start_boost":
        is_cool = bool(
            (coord.data or {}).get("cooling_mode_active", False)
            or coord.control_mode == CONTROL_MODE_COOL
            or coord.schedule.active_season == "summer"
        )
        coord.activate_boost(cooling=is_cool)
        await coord._async_persist_runtime()
    elif act == "cancel_boost":
        coord.cancel_boost()
        await coord._async_persist_runtime()
    elif act == "start_room_boost":
        rid = msg.get("room_id")
        if not rid:
            connection.send_error(msg["id"], "invalid_format", "room_id is required")
            return
        is_cool = bool(
            (coord.data or {}).get("cooling_mode_active", False)
            or coord.control_mode == CONTROL_MODE_COOL
            or coord.schedule.active_season == "summer"
        )
        coord.activate_room_boost(rid, cooling=is_cool)
        await coord._async_persist_runtime()
    elif act == "cancel_room_boost":
        rid = msg.get("room_id")
        if not rid:
            connection.send_error(msg["id"], "invalid_format", "room_id is required")
            return
        coord.cancel_room_boost(rid)
        await coord._async_persist_runtime()
    elif act == "clear_decision_log":
        coord.clear_decision_log()
    elif act == "reset_dynamic_calibration":
        coord.reset_dynamic_calibration()
        await coord._async_persist_runtime()
    elif act == "set_pump_eco":
        await coord.async_set_pump_eco_config(
            enabled=msg.get("enabled"),
            mode=msg.get("eco_mode"),
            preheat_min=msg.get("preheat_min"),
        )
    elif act == "reset_pump_eco_learning":
        await coord.async_reset_pump_eco_learning()
    elif act == "set_kids_control":
        await coord.async_set_kids_control_config(
            enabled=msg.get("enabled"),
            min_temp=msg.get("min_temp"),
            max_temp=msg.get("max_temp"),
        )
    elif act == "unlock_kids_pin":
        ok, err_code = coord.try_unlock_kids_pin(str(msg.get("pin") or ""))
        if not ok:
            connection.send_error(msg["id"], err_code, "Invalid Kids PIN")
            return
    elif act == "lock_kids_pin":
        coord.lock_kids_pin()
    elif act == "learning_start":
        from homeassistant.util import dt as dt_util
        await coord.learner.async_start(
            dt_util.now(),
            mode=msg.get("learning_mode", "cycle"),
            duration_days=int(msg.get("duration_days", 7)),
            target_season=msg.get("target_season", coord.schedule.active_season),
            template_name=msg.get("template_name", ""),
        )
        coord._log_decision("learning_started", {
            "mode": coord.learner.state["mode"],
            "days": coord.learner.state["duration_days"],
        })
    elif act == "learning_stop":
        await coord.learner.async_stop()
        coord._log_decision("learning_stopped", {"samples": coord.learner.state.get("total_samples", 0)})
    elif act == "learning_apply":
        try:
            res_apply = await coord.learner.async_apply_to_schedule(
                coord.schedule,
                target_season=msg.get("target_season"),
                template_name=msg.get("template_name"),
                merge_only_sampled=bool(msg.get("merge_only_sampled", True)),
            )
            coord.reset_applied_keys()
            coord._log_decision("learning_applied", {"slots": res_apply["applied_slots"]})
            extra["applied"] = res_apply
        except ValueError as err:
            connection.send_error(msg["id"], "invalid_state", str(err))
            return
    elif act == "learning_discard":
        await coord.learner.async_discard()
    elif act == "select_schedule_template":
        opt = msg.get("template_option")
        if not opt:
            connection.send_error(msg["id"], "invalid_format", "template_option is required")
            return
        try:
            await coord.schedule.async_select_template_option(str(opt))
        except ValueError as err:
            connection.send_error(msg["id"], "invalid_format", str(err))
            return
        coord.reset_applied_keys()
        label = coord.schedule.get_selected_template_name() or "Normal"
        coord._log_decision("schedule_template_selected", {"template": label})
    elif act == "set_season_profile":
        season = msg.get("season")
        if season not in ("winter", "summer"):
            connection.send_error(msg["id"], "invalid_format", "season must be winter or summer")
            return
        await coord.schedule.async_set_active_season(season)
        coord.reset_applied_keys()
        coord._log_decision("season_profile_changed", {"season": season})
    elif act == "apply_preset":
        pid = str(msg.get("preset_id") or "")
        preset = SYSTEM_PRESETS.get(pid)
        if not preset:
            connection.send_error(msg["id"], "invalid_preset", f"Unknown preset: {pid}")
            return
        entry = hass.config_entries.async_get_entry(coord.entry_id)
        if entry is None:
            connection.send_error(msg["id"], "not_found", "ConfigEntry not found")
            return
        current = {**entry.data, **entry.options}
        updated, err = _sanitize_config_payload(current, preset["params"])
        if err:
            connection.send_error(msg["id"], "invalid_config", err)
            return
        coord.cfg.update(updated)
        hass.config_entries.async_update_entry(entry, options=updated)
        connection.send_result(msg["id"], {"ok": True, "preset_id": pid, "config": updated, "reloaded": True})
        return
    elif act == "reset_source_faults":
        coord.reset_source_faults()
    elif act == "reset_dc_inverter_beta":
        coord.reset_dc_inverter_beta()
        await coord.analytics.async_clear_dc_beta_data(clear_hourly=bool(msg.get("clear_hourly", False)))
        await coord._async_persist_runtime()
    elif act == "set_dc_inverter_beta_baseline":
        captured = coord.capture_dc_inverter_beta_baseline()
        await coord.analytics.async_flush()
        await coord._async_persist_runtime()
        extra["baseline_watts"] = captured
    elif act == "add_hu_holidays":
        lang = msg.get("lang") or hass.config.language or "en"
        added = coord.schedule.add_hungarian_fixed_holidays(lang=lang)
        await coord.schedule.async_save()
        extra["added"] = added

    await coord.async_request_refresh()
    if act in (
        "set_room_override", "set_device_override", "clear_manual_override", "clear_room_override",
        "start_boost", "cancel_boost", "start_room_boost", "cancel_room_boost",
        "set_control_mode", "toggle_automation",
    ):
        coord.schedule_post_command_refresh(2.5)
    connection.send_result(msg["id"], {
        "status": coord.data or {},
        "schedule": coord.schedule.get_snapshot(),
        "schedule_templates": coord.schedule.get_template_select_options(),
        "selected_schedule_template": coord.schedule.get_selected_template_option(),
        "active_season": coord.schedule.active_season,
        **extra,
    })


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/analytics_query",
    vol.Optional("entry_id"): str,
    vol.Optional("range", default="24h"): vol.In(["24h", "7d", "30d", "season"]),
})
@websocket_api.async_response
async def ws_analytics_query(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Queries aggregated hourly/daily/weekly metrics and recent source events from the local SQLite analytics DB."""
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return
    try:
        buf_vol = int(coord.cfg.get(CONF_BUFFER_VOLUME_LITERS, DEFAULT_BUFFER_VOLUME_LITERS) or 500)
        data = await coord.analytics.async_query(
            msg.get("range", "24h"),
            buffer_volume_liters=buf_vol,
        )
        connection.send_result(msg["id"], data)
    except Exception as err:
        connection.send_error(msg["id"], "analytics_query_failed", str(err))


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/analytics_maintenance",
    vol.Optional("entry_id"): str,
    vol.Required("action"): vol.In(["stats", "purge", "vacuum", "integrity_check", "reset"]),
    vol.Optional("older_than_days"): vol.Coerce(int),
})
@websocket_api.async_response
async def ws_analytics_maintenance(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Executes maintenance operations on the standalone local SQLite analytics DB."""
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return
    act = msg["action"]
    try:
        if act == "stats":
            res = {"ok": True, "stats": await coord.analytics.async_get_stats()}
        elif act == "purge":
            days = int(
                msg.get("older_than_days")
                or coord.cfg.get(CONF_ANALYTICS_RETENTION_DAYS, DEFAULT_ANALYTICS_RETENTION_DAYS)
                or 90
            )
            res = await coord.analytics.async_purge(max(1, days))
        elif act == "vacuum":
            res = await coord.analytics.async_vacuum()
        elif act == "integrity_check":
            res = await coord.analytics.async_integrity_check()
        elif act == "reset":
            res = await coord.analytics.async_reset()
        else:
            connection.send_error(msg["id"], "invalid_action", f"Unknown action: {act}")
            return
        connection.send_result(msg["id"], res)
    except Exception as err:
        connection.send_error(msg["id"], "analytics_maintenance_failed", str(err))


def _build_ai_ml_payload(
    coord: HybridHeatingCoordinator,
    analytics_stats: dict,
    ml_stats: dict,
    reviews: dict,
    sync_state: dict,
) -> dict:
    from .ai_bridge import FEATURE_SIG
    link_state_now = coord.ai_bridge.resolve_config_state(coord.cfg)[0]
    return {
        "collector_enabled": bool(coord.cfg.get(CONF_ML_COLLECTOR_ENABLED, DEFAULT_ML_COLLECTOR_ENABLED)),
        "sample_interval_sec": int(coord.cfg.get(CONF_ML_SAMPLE_INTERVAL_SEC, DEFAULT_ML_SAMPLE_INTERVAL_SEC) or DEFAULT_ML_SAMPLE_INTERVAL_SEC),
        "retention_days": int(coord.cfg.get(CONF_ML_RETENTION_DAYS, DEFAULT_ML_RETENTION_DAYS) or DEFAULT_ML_RETENTION_DAYS),
        "link_enabled": bool(coord.cfg.get(CONF_AI_ML_LINK_ENABLED, DEFAULT_AI_ML_LINK_ENABLED)),
        "bridge_mode": str(coord.cfg.get(CONF_AI_ML_BRIDGE_MODE, DEFAULT_AI_ML_BRIDGE_MODE) or DEFAULT_AI_ML_BRIDGE_MODE),
        "provider": str(coord.cfg.get(CONF_AI_ML_PROVIDER, DEFAULT_AI_ML_PROVIDER) or DEFAULT_AI_ML_PROVIDER),
        "endpoint_url": str(coord.cfg.get(CONF_AI_ML_ENDPOINT_URL, DEFAULT_AI_ML_ENDPOINT_URL) or ""),
        "model": str(coord.cfg.get(CONF_AI_ML_MODEL, DEFAULT_AI_ML_MODEL) or ""),
        "has_api_key": bool(str(coord.cfg.get(CONF_AI_ML_API_KEY, "") or "").strip()),
        "poll_interval_min": int(coord.cfg.get(CONF_AI_ML_POLL_INTERVAL_MIN, DEFAULT_AI_ML_POLL_INTERVAL_MIN) or DEFAULT_AI_ML_POLL_INTERVAL_MIN),
        "require_review": bool(coord.cfg.get(CONF_AI_ML_REQUIRE_REVIEW, DEFAULT_AI_ML_REQUIRE_REVIEW)),
        "notify_review": bool(coord.cfg.get(CONF_AI_ML_NOTIFY_REVIEW, DEFAULT_AI_ML_NOTIFY_REVIEW)),
        "link_state": link_state_now,
        "last_seen_ts": round(coord.ai_bridge.last_seen_ts, 0) if coord.ai_bridge.last_seen_ts else sync_state.get("last_seen_ts"),
        "last_error": coord.ai_bridge.last_error or sync_state.get("last_error") or "",
        "eco_sig_id": coord._dc_beta_eco_sig or coord._compute_ecosystem_signature(),
        "proto_ver": AI_ML_PROTO_VER,
        "feature_sig": FEATURE_SIG,
        "op_codes": AI_ML_OP_CODES,
        "last_verdict": coord.ai_bridge.last_verdict if coord.ai_bridge.last_verdict != "off" else coord._ai_ml_last_verdict,
        "sync_state": sync_state,
        "analytics_db": analytics_stats,
        "ml_db": ml_stats,
        "reviews": reviews,
    }


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/ai_ml_status",
    vol.Optional("entry_id"): str,
})
@websocket_api.async_response
async def ws_ai_ml_status(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    """Returns live status of analytics.db, standalone hybrid_heating_ml.db (v2), protocol & AI-ML link."""
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return
    try:
        prov = str(coord.cfg.get(CONF_AI_ML_PROVIDER, DEFAULT_AI_ML_PROVIDER) or "none")
        analytics_stats = await coord.analytics.async_get_stats()
        ml_stats = await coord.ml_store.async_get_stats()
        reviews = await coord.ml_store.async_list_reviews(limit=100)
        sync_state = await coord.ml_store.async_get_sync_state(prov)
        connection.send_result(msg["id"], {
            "ok": True,
            **_build_ai_ml_payload(coord, analytics_stats, ml_stats, reviews, sync_state),
        })
    except Exception as err:
        connection.send_error(msg["id"], "ai_ml_status_failed", str(err))


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/ai_ml_reviews",
    vol.Optional("entry_id"): str,
    vol.Optional("limit", default=100): vol.Coerce(int),
})
@websocket_api.async_response
async def ws_ai_ml_reviews(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return
    try:
        data = await coord.ml_store.async_list_reviews(limit=int(msg.get("limit") or 100))
        connection.send_result(msg["id"], {"ok": True, **data})
    except Exception as err:
        connection.send_error(msg["id"], "ai_ml_reviews_failed", str(err))


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/ai_ml_resolve",
    vol.Optional("entry_id"): str,
    vol.Required("review_id"): vol.Coerce(int),
    vol.Required("decision"): vol.In(["approve", "label"]),
    vol.Optional("reason_code"): str,
    vol.Optional("note"): str,
})
@websocket_api.async_response
async def ws_ai_ml_resolve(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return
    try:
        reason = msg.get("reason_code")
        res = await coord.ml_store.async_resolve_review(
            int(msg["review_id"]),
            str(msg["decision"]),
            reason_code=reason,
            note=msg.get("note"),
        )
        if res.get("ok"):
            coord.ml_store.record_intervention(
                __import__("time").time(),
                coord._dc_beta_eco_sig or coord._compute_ecosystem_signature(),
                "manual",
                f"anomaly_{res.get('review_status')}",
                {"review_id": int(msg["review_id"]), "reason_code": reason, "note": msg.get("note") or ""},
                op_code=5,
                target_idx=0,
                val_int=int(res.get("reason_id") or 0),
            )
            if reason == "ac_swap":
                coord.reset_dc_inverter_beta()
                await coord.analytics.async_clear_dc_beta_data(clear_hourly=False)
            await coord.async_request_refresh()
        reviews = await coord.ml_store.async_list_reviews(limit=100)
        connection.send_result(msg["id"], {**res, "reviews": reviews})
    except Exception as err:
        connection.send_error(msg["id"], "ai_ml_resolve_failed", str(err))


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/ai_ml_action",
    vol.Optional("entry_id"): str,
    vol.Required("action"): vol.In(["set_config", "test_connection", "sync_now", "flush", "purge", "reset_ml_db"]),
    vol.Optional("ml_collector_enabled"): bool,
    vol.Optional("ml_sample_interval_sec"): vol.Coerce(int),
    vol.Optional("ml_retention_days"): vol.Coerce(int),
    vol.Optional("ai_ml_link_enabled"): bool,
    vol.Optional("ai_ml_bridge_mode"): str,
    vol.Optional("ai_ml_provider"): str,
    vol.Optional("ai_ml_endpoint_url"): str,
    vol.Optional("ai_ml_model"): str,
    vol.Optional("ai_ml_api_key"): str,
    vol.Optional("ai_ml_poll_interval_min"): vol.Coerce(int),
    vol.Optional("ai_ml_require_review"): bool,
    vol.Optional("ai_ml_notify_review"): bool,
    vol.Optional("older_than_days"): vol.Coerce(int),
})
@websocket_api.async_response
async def ws_ai_ml_action(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    coord = _get_coordinator(hass, msg.get("entry_id"))
    if coord is None:
        connection.send_error(msg["id"], "not_found", "Hybrid Heating coordinator not loaded")
        return
    act = msg["action"]
    try:
        if act == "set_config":
            entry = hass.config_entries.async_get_entry(coord.entry_id)
            patch: dict = {}
            for k in (
                CONF_ML_COLLECTOR_ENABLED,
                CONF_ML_SAMPLE_INTERVAL_SEC,
                CONF_ML_RETENTION_DAYS,
                CONF_AI_ML_LINK_ENABLED,
                CONF_AI_ML_BRIDGE_MODE,
                CONF_AI_ML_PROVIDER,
                CONF_AI_ML_ENDPOINT_URL,
                CONF_AI_ML_MODEL,
                CONF_AI_ML_API_KEY,
                CONF_AI_ML_POLL_INTERVAL_MIN,
                CONF_AI_ML_REQUIRE_REVIEW,
                CONF_AI_ML_NOTIFY_REVIEW,
            ):
                if k in msg:
                    patch[k] = msg[k]
            current = {**(entry.data if entry else {}), **(entry.options if entry else {}), **coord.cfg}
            updated, err = _sanitize_config_payload(current, patch)
            if err:
                connection.send_error(msg["id"], "invalid_config", err)
                return
            coord.cfg.update(updated)
            coord.ml_store.configure(
                retention_days=int(updated.get(CONF_ML_RETENTION_DAYS, DEFAULT_ML_RETENTION_DAYS)),
                sample_interval_sec=int(updated.get(CONF_ML_SAMPLE_INTERVAL_SEC, DEFAULT_ML_SAMPLE_INTERVAL_SEC)),
            )
            coord.ai_bridge.resolve_config_state(coord.cfg)
            if entry is not None:
                hass.config_entries.async_update_entry(entry, options=updated)
            await coord.async_request_refresh()
            safe_cfg = dict(updated)
            if str(safe_cfg.get(CONF_AI_ML_API_KEY) or "").strip():
                safe_cfg[CONF_AI_ML_API_KEY] = AI_ML_API_KEY_MASK
            res = {"ok": True, "config": safe_cfg}
        elif act == "test_connection":
            res = await coord.ai_bridge.async_test_connection(coord.cfg)
        elif act == "sync_now":
            eco_sig = coord._dc_beta_eco_sig or coord._compute_ecosystem_signature()
            res = await coord.ai_bridge.async_sync_cursor_batch(coord.cfg, eco_sig)
        elif act == "flush":
            await coord.ml_store.async_flush()
            res = {"ok": True}
        elif act == "purge":
            days = int(msg.get("older_than_days") or coord.cfg.get(CONF_ML_RETENTION_DAYS, DEFAULT_ML_RETENTION_DAYS) or 365)
            res = await coord.ml_store.async_purge(max(1, days))
        elif act == "reset_ml_db":
            res = await coord.ml_store.async_reset()
            await coord.async_request_refresh()
        else:
            connection.send_error(msg["id"], "invalid_action", f"Unknown action: {act}")
            return

        prov = str(coord.cfg.get(CONF_AI_ML_PROVIDER, DEFAULT_AI_ML_PROVIDER) or "none")
        ml_stats = await coord.ml_store.async_get_stats()
        analytics_stats = await coord.analytics.async_get_stats()
        reviews = await coord.ml_store.async_list_reviews(limit=100)
        sync_state = await coord.ml_store.async_get_sync_state(prov)
        connection.send_result(msg["id"], {
            **res,
            **_build_ai_ml_payload(coord, analytics_stats, ml_stats, reviews, sync_state),
            "status": coord.data or {},
        })
    except Exception as err:
        connection.send_error(msg["id"], "ai_ml_action_failed", str(err))
