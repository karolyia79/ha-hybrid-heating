"""Switch entities for Hybrid Heating Controller (HA native translations, Recorder-friendly)."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import MATCH_ALL
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PAUSE_BEHAVIOR, CONTROL_MODE_AUTO, DOMAIN, PAUSE_BEHAVIOR_ONLY
from .coordinator import build_device_info


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        HybridHeatingMasterSwitch(coordinator, entry),
        HybridHeatingAutoAwaySwitch(coordinator, entry),
    ])


class HybridHeatingMasterSwitch(CoordinatorEntity, SwitchEntity):
    """Master enable switch — turning off uses configured pause_behavior."""

    _attr_has_entity_name = True
    _attr_translation_key = "automation_enabled"
    _attr_icon = "mdi:home-thermometer"
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_master"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def is_on(self) -> bool:
        return self.coordinator.automation_enabled

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_set_control_mode(CONTROL_MODE_AUTO)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs):
        pause_mode = self.coordinator.cfg.get(CONF_PAUSE_BEHAVIOR, PAUSE_BEHAVIOR_ONLY)
        await self.coordinator.async_pause_with_mode(pause_mode)
        await self.coordinator.async_request_refresh()


class HybridHeatingAutoAwaySwitch(CoordinatorEntity, SwitchEntity):
    """Auto-Away enable switch — turning off clears Auto-Away for today."""

    _attr_has_entity_name = True
    _attr_translation_key = "auto_away_enabled"
    _attr_icon = "mdi:home-export-outline"
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_auto_away"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def is_on(self) -> bool:
        return self.coordinator.auto_away_enabled

    async def async_turn_on(self, **kwargs):
        self.coordinator.auto_away_enabled = True
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs):
        self.coordinator.auto_away_enabled = False
        self.coordinator.clear_away_for_today()
        await self.coordinator.async_request_refresh()
