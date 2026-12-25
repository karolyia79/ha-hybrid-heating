"""Hybrid Heating Controller integration setup."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PLATFORMS
from .coordinator import HybridHeatingCoordinator
from .panel import async_register_panel, async_unregister_panel
from .websocket_api import async_register_websocket_api


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    config = {**entry.data, **entry.options}
    coordinator = HybridHeatingCoordinator(hass, entry.entry_id, config)
    await coordinator.async_initialize()
    await coordinator.async_config_entry_first_refresh()

    domain_data = hass.data.setdefault(DOMAIN, {})
    domain_data[entry.entry_id] = coordinator
    domain_data.setdefault("coordinators", {})[entry.entry_id] = coordinator

    async_register_websocket_api(hass)
    await async_register_panel(hass, entry.entry_id)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_update_listener))
    return True


async def _update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        domain_data = hass.data.get(DOMAIN, {})
        coord = domain_data.pop(entry.entry_id, None)
        if coord is not None and hasattr(coord, "async_shutdown"):
            coord.async_shutdown()
        coordinators = domain_data.get("coordinators", {})
        coordinators.pop(entry.entry_id, None)
        if not coordinators:
            async_unregister_panel(hass)
    return unload_ok
