"""WebSocket API for the Hybrid Heating sidebar panel (v1.4.0)."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import (
    CONF_AC_AWAY_TARGET,
    CONF_AC_MIN_OFF_MIN,
    CONF_AC_MIN_RUN_MIN,
    CONF_AC_STAGGER_SEC,
    CONF_AC_UNIT_WATTS,
    CONF_ACS,
    CONF_AWAY_BUFFER_DELTA,
    CONF_AWAY_ONLY_BELOW_BIVALENT,
    CONF_AWAY_START_HOUR,
    CONF_BATTERY_SOC,
    CONF_BOOST_DELTA_TEMP,
    CONF_BOOST_DUAL_SOURCE,
    CONF_BOOST_MINUTES,
    CONF_BUFFER_MAX_SAFETY,
    CONF_BUFFER_MIN,
    CONF_BUFFER_TEMP,
    CONF_DAY_FAN_MODE,
    CONF_DRY_RUN,
    CONF_DYNAMIC_AC_CALIBRATION,
    CONF_ENABLE_DIAGNOSTICS,
    CONF_FANCOILS,
    CONF_FIRE_REMINDER_BUFFER_TEMP,
    CONF_FIRE_REMINDER_DYING_FIRE,
    CONF_FIRE_REMINDER_ENABLED,
    CONF_FIRE_REMINDER_END_HOUR,
    CONF_FIRE_REMINDER_MUTE_SOLAR,
    CONF_FIRE_REMINDER_START_HOUR,
    CONF_FROST_TEMP,
    CONF_HAS_ACS,
    CONF_HAS_BATTERY,
    CONF_HAS_BUFFER,
    CONF_HAS_FANCOILS,
    CONF_HAS_PV,
    CONF_INDOOR_MIN_TEMP,
    CONF_INDOOR_TEMP,
    CONF_LEGACY_AUTOMATIONS,
    CONF_LOAD_POWER,
    CONF_MANUAL_OVERRIDE_MIN,
    CONF_NIGHT_FAN_ENABLED,
    CONF_NIGHT_FAN_END_HOUR,
    CONF_NIGHT_FAN_MODE,
    CONF_NIGHT_FAN_START_HOUR,
    CONF_OUTDOOR_BIVALENT,
    CONF_OUTDOOR_TEMP,
    CONF_PAUSE_BEHAVIOR,
    CONF_PRESENCE_ENTITY,
    CONF_PUMP_ANTISEIZE,
    CONF_PUMP_AUTO_SHUTOFF,
    CONF_PUMP_SWITCH,
    CONF_PV_COVERAGE_PCT,
    CONF_PV_POWER,
    CONF_PV_START_DELAY,
    CONF_PV_STOP_DELAY,
    CONF_RESTORE_LEGACY_ON_PAUSE,
    CONF_RETURN_MIN,
    CONF_RETURN_TEMP,
    CONF_SOC_START,
    CONF_SOC_STOP,
    CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED,
    CONF_SOLAR_PAUSE_MIN_OUTDOOR_TEMP,
    CONF_SOLAR_PAUSES_FANCOIL,
    CONF_SUMMER_CUTOFF,
    CONF_WINDOW_CLOSE_DELAY_SEC,
    CONF_WINDOW_DELAY_SEC,
    CONTROL_MODE_AUTO,
    DOMAIN,
    PAUSE_BEHAVIOR_ONLY,
    PAUSE_BEHAVIORS,
    RELEASE_INFO,
    STATIC_URL_PATH,
    VERSION,
    infer_subsystems,
)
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
    websocket_api.async_register_command(hass, ws_save_schedule)
    websocket_api.async_register_command(hass, ws_save_config)
    websocket_api.async_register_command(hass, ws_action)
    domain_data["ws_registered"] = True


def _collect_entity_pickers(hass: HomeAssistant) -> dict[str, list[dict[str, str]]]:
    temp_sensors = []
    outdoor_entities = []
    power_sensors = []
    battery_sensors = []
    switch_entities = []
    circuit_control_entities = []
    climate_entities = []
    presence_entities = []
    window_sensors = []
    automations = []

    for st in hass.states.async_all():
        dc = st.attributes.get("device_class")
        fname = st.attributes.get("friendly_name", st.entity_id)
        item = {"entity_id": st.entity_id, "name": fname}

        if st.domain == "sensor":
            if dc == "temperature":
                temp_sensors.append(item)
                outdoor_entities.append(item)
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
        elif st.domain in ("zone", "person"):
            presence_entities.append(item)
        elif st.domain == "binary_sensor":
            presence_entities.append(item)
            if dc in ("window", "door", "opening", None):
                window_sensors.append(item)

    for lst in (
        temp_sensors, outdoor_entities, power_sensors, battery_sensors,
        switch_entities, circuit_control_entities, climate_entities,
        presence_entities, window_sensors, automations,
    ):
        lst.sort(key=lambda x: x["name"].lower())

    return {
        "available_temp_sensors": temp_sensors,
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
        # Reload entry so virtual Hybrid Room climate entities are created/updated/removed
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
        CONF_PUMP_AUTO_SHUTOFF, CONF_SOLAR_PAUSES_FANCOIL, CONF_SOLAR_PAUSE_MIN_OUTDOOR_ENABLED, CONF_AWAY_ONLY_BELOW_BIVALENT,
        CONF_PUMP_ANTISEIZE, CONF_ENABLE_DIAGNOSTICS, CONF_RESTORE_LEGACY_ON_PAUSE,
        CONF_DRY_RUN, CONF_DYNAMIC_AC_CALIBRATION, CONF_NIGHT_FAN_ENABLED,
        CONF_BOOST_DUAL_SOURCE, CONF_FIRE_REMINDER_ENABLED, CONF_FIRE_REMINDER_MUTE_SOLAR, CONF_FIRE_REMINDER_DYING_FIRE,
    ]
    for k in bool_keys:
        if k in raw:
            out[k] = bool(raw[k])

    opt_str_keys = [
        CONF_BUFFER_TEMP, CONF_RETURN_TEMP, CONF_INDOOR_TEMP, CONF_OUTDOOR_TEMP,
        CONF_PUMP_SWITCH, CONF_PV_POWER, CONF_LOAD_POWER, CONF_BATTERY_SOC,
        CONF_PRESENCE_ENTITY, CONF_NIGHT_FAN_MODE, CONF_DAY_FAN_MODE,
    ]
    for k in opt_str_keys:
        if k in raw:
            val = raw[k]
            out[k] = str(val).strip() if val else None

    if CONF_PAUSE_BEHAVIOR in raw and raw[CONF_PAUSE_BEHAVIOR] in PAUSE_BEHAVIORS:
        out[CONF_PAUSE_BEHAVIOR] = raw[CONF_PAUSE_BEHAVIOR]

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
        CONF_FIRE_REMINDER_BUFFER_TEMP: (35.0, 65.0),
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
        CONF_NIGHT_FAN_START_HOUR: (0, 23),
        CONF_NIGHT_FAN_END_HOUR: (0, 23),
        CONF_BOOST_MINUTES: (10, 240),
        CONF_FIRE_REMINDER_START_HOUR: (0, 23),
        CONF_FIRE_REMINDER_END_HOUR: (0, 23),
    }
    for k, (lo, hi) in int_bounds.items():
        if k in raw and raw[k] not in (None, ""):
            try:
                v = int(round(float(raw[k])))
            except (TypeError, ValueError):
                return out, f"Invalid integer for {k}"
            out[k] = min(hi, max(lo, v))

    subs = infer_subsystems(out)
    if subs[CONF_HAS_BATTERY]:
        soc_start = float(out.get(CONF_SOC_START, 35.0))
        soc_stop = float(out.get(CONF_SOC_STOP, 30.0))
        if soc_stop >= soc_start:
            return out, "soc_stop_must_be_lower"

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
    vol.Optional("pause_mode"): vol.In(PAUSE_BEHAVIORS),
    vol.Optional("restore_legacy"): bool,
    vol.Optional("learning_mode"): vol.In(["cycle", "template"]),
    vol.Optional("duration_days"): vol.Coerce(int),
    vol.Optional("target_season"): vol.In(["winter", "summer"]),
    vol.Optional("template_name"): str,
    vol.Optional("merge_only_sampled"): bool,
    vol.Required("action"): vol.In([
        "toggle_automation",
        "pause_with_mode",
        "toggle_auto_away",
        "toggle_dry_run",
        "clear_away_today",
        "clear_manual_override",
        "clear_room_override",
        "start_boost",
        "cancel_boost",
        "clear_decision_log",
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
    elif act == "pause_with_mode":
        await coord.async_pause_with_mode(
            msg.get("pause_mode", PAUSE_BEHAVIOR_ONLY),
            restore_legacy=msg.get("restore_legacy"),
        )
    elif act == "toggle_auto_away":
        coord.auto_away_enabled = not coord.auto_away_enabled
        if not coord.auto_away_enabled:
            coord.clear_away_for_today()
    elif act == "clear_away_today":
        coord.clear_away_for_today()
    elif act == "clear_manual_override":
        coord.clear_manual_override(entity_id=msg.get("entity_id"))
    elif act == "clear_room_override":
        coord.clear_manual_override(room_id=msg.get("room_id"))
    elif act == "start_boost":
        coord.activate_boost()
    elif act == "cancel_boost":
        coord.cancel_boost()
    elif act == "toggle_dry_run":
        new_dry = not bool(coord.cfg.get(CONF_DRY_RUN, False))
        coord.cfg[CONF_DRY_RUN] = new_dry
        entry = hass.config_entries.async_get_entry(coord.entry_id)
        if entry is not None:
            merged = {**entry.data, **entry.options, CONF_DRY_RUN: new_dry}
            hass.config_entries.async_update_entry(entry, options=merged)
        coord._log_decision("dry_run_toggled", {"state": "ON" if new_dry else "OFF"})
        extra["dry_run"] = new_dry
    elif act == "clear_decision_log":
        coord.clear_decision_log()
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
    elif act == "add_hu_holidays":
        lang = msg.get("lang") or hass.config.language or "en"
        added = coord.schedule.add_hungarian_fixed_holidays(lang=lang)
        await coord.schedule.async_save()
        extra["added"] = added

    await coord.async_request_refresh()
    connection.send_result(msg["id"], {
        "status": coord.data or {},
        "schedule": coord.schedule.get_snapshot(),
        **extra,
    })
