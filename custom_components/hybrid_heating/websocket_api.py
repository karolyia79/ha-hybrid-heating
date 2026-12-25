"""WebSocket API for the Hybrid Heating sidebar panel (v1.6.0)."""

from __future__ import annotations

import re

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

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
    websocket_api.async_register_command(hass, ws_action)
    domain_data["ws_registered"] = True


def _collect_entity_pickers(hass: HomeAssistant) -> dict[str, list[dict[str, str]]]:
    temp_sensors, humidity_sensors, outdoor_entities = [], [], []
    power_sensors, battery_sensors, switch_entities = [], [], []
    circuit_control_entities, climate_entities = [], []
    presence_entities, window_sensors, automations = [], [], []

    for st in hass.states.async_all():
        dc = st.attributes.get("device_class")
        fname = st.attributes.get("friendly_name", st.entity_id)
        item = {"entity_id": st.entity_id, "name": fname}

        if st.domain == "sensor":
            if dc == "temperature":
                temp_sensors.append(item)
                outdoor_entities.append(item)
            elif dc == "humidity":
                humidity_sensors.append(item)
            elif dc == "power":
                power_sensors.append(item)
            elif dc == "battery":
                battery_sensors.append(item)
        elif st.domain == "weather":
            outdoor_entities.append(item)
        elif st.domain == "climate":
            climate_entities.append(item)
            circuit_control_entities.append(item)
        elif st.domain == "automation":
            automations.append(item)
        elif st.domain in ("switch", "input_boolean"):
            switch_entities.append(item)
            circuit_control_entities.append(item)
            if st.domain == "input_boolean":
                presence_entities.append(item)
        elif st.domain in ("valve", "cover", "number", "input_number"):
            circuit_control_entities.append(item)
            if st.domain == "valve":
                switch_entities.append(item)
        elif st.domain in ("zone", "person"):
            presence_entities.append(item)
        elif st.domain == "binary_sensor":
            presence_entities.append(item)
            if dc in ("window", "door", "opening", None):
                window_sensors.append(item)

    for lst in (
        temp_sensors, humidity_sensors, outdoor_entities, power_sensors, battery_sensors,
        switch_entities, circuit_control_entities, climate_entities,
        presence_entities, window_sensors, automations,
    ):
        lst.sort(key=lambda x: x["name"].lower())

    return {
        "available_temp_sensors": temp_sensors,
        "available_humidity_sensors": humidity_sensors,
        "available_outdoor_entities": outdoor_entities,
        "available_power_sensors": power_sensors,
        "available_battery_sensors": battery_sensors,
        "available_switch_entities": switch_entities,
        "available_circuit_control_entities": circuit_control_entities,
        "available_climate_entities": climate_entities,
        "available_presence_entities": presence_entities,
        "available_window_sensors": window_sensors,
        "available_automations": automations,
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
    connection.send_result(msg["id"], {
        "entry_id": coord.entry_id,
        "version": VERSION,
        "release_info": RELEASE_INFO,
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
        CONF_HAS_SOLAR_THERMAL, CONF_HAS_A2W, CONF_HAS_GAS,
        CONF_PUMP_AUTO_SHUTOFF, CONF_PUMP_ECO_ENABLED, CONF_KIDS_CONTROL_ENABLED, CONF_SOLAR_PAUSES_FANCOIL, CONF_BUFFER_PRIORITY_OVER_BATTERY, CONF_PV_ALLOW_PARTIAL_STAGING, CONF_PV_WAIT_BATTERY_RECHARGE, CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED,
        CONF_AWAY_ONLY_BELOW_BIVALENT, CONF_PUMP_ANTISEIZE, CONF_ENABLE_DIAGNOSTICS,
        CONF_RESTORE_LEGACY_ON_PAUSE, CONF_DRY_RUN, CONF_DYNAMIC_AC_CALIBRATION,
        CONF_NIGHT_FAN_ENABLED, CONF_BOOST_DUAL_SOURCE, CONF_FIRE_REMINDER_ENABLED,
        CONF_FIRE_REMINDER_MUTE_SOLAR, CONF_FIRE_REMINDER_DYING_FIRE,
        CONF_A2W_COOLING_ENABLED, CONF_AUTO_SUMMER_COOLING, CONF_CLEAR_OVERRIDES_ON_RESTART,
    ]
    for k in bool_keys:
        if k in raw:
            out[k] = bool(raw[k])

    opt_str_keys = [
        CONF_BUFFER_TEMP, CONF_RETURN_TEMP, CONF_INDOOR_TEMP, CONF_INDOOR_HUMIDITY, CONF_OUTDOOR_TEMP,
        CONF_PUMP_SWITCH, CONF_PV_POWER, CONF_LOAD_POWER, CONF_BATTERY_SOC,
        CONF_PRESENCE_ENTITY, CONF_NIGHT_FAN_MODE, CONF_DAY_FAN_MODE,
        CONF_SOLAR_THERMAL_FLOW, CONF_SOLAR_THERMAL_RETURN, CONF_SOLAR_THERMAL_PUMP, CONF_SOLAR_THERMAL_BUFFER,
        CONF_A2W_CLIMATE, CONF_A2W_SWITCH, CONF_A2W_FLOW, CONF_A2W_RETURN, CONF_A2W_POWER, CONF_A2W_BUFFER,
        CONF_GAS_CLIMATE, CONF_GAS_SWITCH, CONF_GAS_FLOW, CONF_GAS_RETURN, CONF_GAS_BUFFER,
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

    for k in (CONF_FANCOILS, CONF_ACS, CONF_LEGACY_AUTOMATIONS):
        if k in raw:
            val = raw[k]
            out[k] = list(dict.fromkeys(str(x) for x in val if x)) if isinstance(val, list) else []

    float_bounds = {
        CONF_BUFFER_MIN: (25.0, 65.0),
        CONF_BUFFER_MAX_SAFETY: (60.0, 95.0),
        CONF_RETURN_MIN: (20.0, 50.0),
        CONF_PV_COVERAGE_PCT: (40.0, 150.0),
        CONF_AC_UNIT_WATTS: (200.0, 3500.0),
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
        CONF_KIDS_PIN_UNLOCK_MIN: (1, 120),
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

    hass.config_entries.async_update_entry(entry, options=updated)
    connection.send_result(msg["id"], {"ok": True, "config": updated})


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
    elif act == "add_hu_holidays":
        lang = msg.get("lang") or hass.config.language or "en"
        added = coord.schedule.add_hungarian_fixed_holidays(lang=lang)
        await coord.schedule.async_save()
        extra["added"] = added

    await coord.async_request_refresh()
    connection.send_result(msg["id"], {
        "status": coord.data or {},
        "schedule": coord.schedule.get_snapshot(),
        "schedule_templates": coord.schedule.get_template_select_options(),
        "selected_schedule_template": coord.schedule.get_selected_template_option(),
        "active_season": coord.schedule.active_season,
        **extra,
    })
