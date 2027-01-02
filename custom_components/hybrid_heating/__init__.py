"""Hybrid Heating Controller integration setup (v2.0.2)."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall

from .const import CONTROL_MODE_PAUSED, CONTROL_MODES, CONF_PAUSE_BEHAVIOR, DOMAIN, PAUSE_BEHAVIOR_ONLY, PLATFORMS
from .coordinator import HybridHeatingCoordinator
from .panel import async_register_panel, async_sync_panel_language, async_unregister_panel
from .websocket_api import async_register_websocket_api

CORE_CONFIG_UPDATED_EVENT = "core_config_updated"


def _get_default_coordinator(hass: HomeAssistant) -> HybridHeatingCoordinator | None:
    coords = hass.data.get(DOMAIN, {}).get("coordinators", {})
    if not coords:
        return None
    return next(iter(coords.values()))


def _async_register_services(hass: HomeAssistant) -> None:
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("services_registered"):
        return

    async def _srv_start_boost(call: ServiceCall) -> None:
        coord = _get_default_coordinator(hass)
        if coord is None:
            return
        room_id = call.data.get("room_id")
        minutes = call.data.get("minutes")
        delta = call.data.get("delta_temp")
        if room_id:
            coord.activate_room_boost(str(room_id), minutes=minutes, delta=delta)
        else:
            coord.activate_boost(minutes=minutes, delta=delta)
        await coord._async_persist_runtime()
        await coord.async_request_refresh()

    async def _srv_cancel_boost(call: ServiceCall) -> None:
        coord = _get_default_coordinator(hass)
        if coord is None:
            return
        room_id = call.data.get("room_id")
        if room_id:
            coord.cancel_room_boost(str(room_id))
        else:
            coord.cancel_boost()
        await coord._async_persist_runtime()
        await coord.async_request_refresh()

    async def _srv_set_room_override(call: ServiceCall) -> None:
        coord = _get_default_coordinator(hass)
        if coord is None:
            return
        room_id = str(call.data["room_id"])
        mode = str(call.data.get("hvac_mode", "heat"))
        temp = float(call.data["temp"]) if mode != "off" and call.data.get("temp") is not None else None
        coord.set_room_manual_override(room_id, mode=mode, temp=temp, source="ha_service")
        await coord._async_persist_runtime()
        await coord.async_request_refresh()

    async def _srv_clear_overrides(_call: ServiceCall) -> None:
        coord = _get_default_coordinator(hass)
        if coord is None:
            return
        coord.clear_manual_override(None)
        await coord._async_persist_runtime()
        await coord.async_request_refresh()

    async def _srv_set_control_mode(call: ServiceCall) -> None:
        coord = _get_default_coordinator(hass)
        if coord is None:
            return
        mode = str(call.data["mode"])
        if mode == CONTROL_MODE_PAUSED:
            pm = coord.cfg.get(CONF_PAUSE_BEHAVIOR, PAUSE_BEHAVIOR_ONLY)
            await coord.async_pause_with_mode(pm)
        else:
            await coord.async_set_control_mode(mode)
        await coord.async_request_refresh()

    async def _srv_reset_calibration(_call: ServiceCall) -> None:
        coord = _get_default_coordinator(hass)
        if coord is None:
            return
        coord.reset_dynamic_calibration()
        await coord.async_request_refresh()

    hass.services.async_register(
        DOMAIN,
        "start_boost",
        _srv_start_boost,
        schema=vol.Schema({
            vol.Optional("room_id"): str,
            vol.Optional("minutes"): vol.Coerce(int),
            vol.Optional("delta_temp"): vol.Coerce(float),
        }),
    )
    hass.services.async_register(
        DOMAIN,
        "cancel_boost",
        _srv_cancel_boost,
        schema=vol.Schema({vol.Optional("room_id"): str}),
    )
    hass.services.async_register(
        DOMAIN,
        "set_room_override",
        _srv_set_room_override,
        schema=vol.Schema({
            vol.Required("room_id"): str,
            vol.Optional("temp"): vol.Coerce(float),
            vol.Optional("hvac_mode", default="heat"): vol.In(["heat", "cool", "off"]),
        }),
    )
    hass.services.async_register(DOMAIN, "clear_overrides", _srv_clear_overrides)
    hass.services.async_register(
        DOMAIN,
        "set_control_mode",
        _srv_set_control_mode,
        schema=vol.Schema({vol.Required("mode"): vol.In(CONTROL_MODES)}),
    )
    async def _srv_reset_source_faults(_call: ServiceCall) -> None:
        coord = _get_default_coordinator(hass)
        if coord is None:
            return
        coord.reset_source_faults()
        await coord.async_request_refresh()

    hass.services.async_register(DOMAIN, "reset_calibration", _srv_reset_calibration)
    hass.services.async_register(DOMAIN, "reset_source_faults", _srv_reset_source_faults)
    domain_data["services_registered"] = True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    config = {**entry.data, **entry.options}
    coordinator = HybridHeatingCoordinator(hass, entry.entry_id, config)
    await coordinator.async_initialize()
    await coordinator.async_config_entry_first_refresh()

    domain_data = hass.data.setdefault(DOMAIN, {})
    domain_data[entry.entry_id] = coordinator
    domain_data.setdefault("coordinators", {})[entry.entry_id] = coordinator

    async_register_websocket_api(hass)
    _async_register_services(hass)
    await async_register_panel(hass, entry.entry_id)

    if not domain_data.get("lang_listener_unsub") and hasattr(hass, "bus") and hasattr(hass.bus, "async_listen"):
        async def _on_core_config_updated(_event) -> None:
            await async_sync_panel_language(hass)

        domain_data["lang_listener_unsub"] = hass.bus.async_listen(
            CORE_CONFIG_UPDATED_EVENT, _on_core_config_updated
        )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_update_listener))
    return True


async def _update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    domain_data = hass.data.setdefault(DOMAIN, {})
    reloading = domain_data.setdefault("reloading_entries", set())
    reloading.add(entry.entry_id)
    try:
        await hass.config_entries.async_reload(entry.entry_id)
    finally:
        reloading.discard(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        domain_data = hass.data.get(DOMAIN, {})
        coord = domain_data.pop(entry.entry_id, None)
        if coord is not None:
            if hasattr(coord, "_async_persist_runtime"):
                try:
                    await coord._async_persist_runtime()
                except Exception:
                    pass
            if hasattr(coord, "async_shutdown"):
                coord.async_shutdown()
            if hasattr(coord, "async_close_analytics"):
                await coord.async_close_analytics()
        coordinators = domain_data.get("coordinators", {})
        coordinators.pop(entry.entry_id, None)
        reloading = domain_data.get("reloading_entries", set())
        is_disabled = getattr(entry, "disabled_by", None) is not None
        if not coordinators and is_disabled and entry.entry_id not in reloading:
            async_unregister_panel(hass)
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Cleanly remove the sidebar panel when the integration entry is deleted."""
    domain_data = hass.data.get(DOMAIN, {})
    coordinators = domain_data.get("coordinators", {})
    if not coordinators:
        async_unregister_panel(hass)
        unsub = domain_data.pop("lang_listener_unsub", None)
        if callable(unsub):
            unsub()
