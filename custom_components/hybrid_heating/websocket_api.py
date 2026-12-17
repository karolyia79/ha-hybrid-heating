"""WebSocket API for the Hybrid Heating sidebar panel (zero Recorder overhead)."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import CONTROL_MODE_AUTO, CONTROL_MODE_PAUSED, DOMAIN, STATIC_URL_PATH, VERSION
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
    websocket_api.async_register_command(hass, ws_action)
    domain_data["ws_registered"] = True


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

    temp_sensors = []
    window_sensors = []
    for st in hass.states.async_all():
        dc = st.attributes.get("device_class")
        fname = st.attributes.get("friendly_name", st.entity_id)
        if st.domain == "sensor" and dc == "temperature":
            temp_sensors.append({"entity_id": st.entity_id, "name": fname})
        elif st.domain == "binary_sensor" and dc in ("window", "door", "opening", None):
            window_sensors.append({"entity_id": st.entity_id, "name": fname})

    temp_sensors.sort(key=lambda x: x["name"].lower())
    window_sensors.sort(key=lambda x: x["name"].lower())

    connection.send_result(msg["id"], {
        "entry_id": coord.entry_id,
        "version": VERSION,
        "static_url": STATIC_URL_PATH,
        "status": coord.data or {},
        "schedule": coord.schedule.get_snapshot(),
        "config": coord.cfg,
        "available_temp_sensors": temp_sensors,
        "available_window_sensors": window_sensors,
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

    saved = await coord.schedule.async_save(msg["schedule"])
    coord.reset_applied_keys()
    await coord.async_request_refresh()
    connection.send_result(msg["id"], {"schedule": saved, "status": coord.data or {}})


@websocket_api.websocket_command({
    vol.Required("type"): "hybrid_heating/action",
    vol.Optional("entry_id"): str,
    vol.Optional("lang"): str,
    vol.Required("action"): vol.In([
        "toggle_automation",
        "toggle_auto_away",
        "clear_away_today",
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
        coord.set_control_mode(
            CONTROL_MODE_PAUSED if coord.automation_enabled else CONTROL_MODE_AUTO
        )
    elif act == "toggle_auto_away":
        coord.auto_away_enabled = not coord.auto_away_enabled
        if not coord.auto_away_enabled:
            coord.clear_away_for_today()
    elif act == "clear_away_today":
        coord.clear_away_for_today()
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
