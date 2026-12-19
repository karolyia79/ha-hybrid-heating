"""Operating mode and seasonal profile selectors."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_PAUSE_BEHAVIOR,
    CONTROL_MODE_PAUSED,
    CONTROL_MODES,
    DOMAIN,
    PAUSE_BEHAVIOR_ONLY,
    SEASONS,
)
from .coordinator import build_device_info


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        HybridHeatingControlModeSelect(coordinator, entry),
        HybridHeatingSeasonSelect(coordinator, entry),
        HybridHeatingScheduleTemplateSelect(coordinator, entry),
    ])


class HybridHeatingControlModeSelect(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "control_mode"
    _attr_icon = "mdi:home-thermometer"
    _attr_options = CONTROL_MODES

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_control_mode"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def current_option(self):
        return self.coordinator.control_mode

    async def async_select_option(self, option: str) -> None:
        if option not in CONTROL_MODES:
            raise ValueError(f"Unknown control mode: {option}")
        if option == CONTROL_MODE_PAUSED:
            pause_mode = self.coordinator.cfg.get(CONF_PAUSE_BEHAVIOR, PAUSE_BEHAVIOR_ONLY)
            await self.coordinator.async_pause_with_mode(pause_mode)
        else:
            await self.coordinator.async_set_control_mode(option)
        await self.coordinator.async_request_refresh()


class HybridHeatingSeasonSelect(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "season_profile"
    _attr_icon = "mdi:weather-snowy"
    _attr_options = SEASONS

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_season_profile"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def current_option(self):
        return self.coordinator.schedule.active_season

    async def async_select_option(self, option: str) -> None:
        if option not in SEASONS:
            raise ValueError(f"Unknown season profile: {option}")
        await self.coordinator.schedule.async_set_active_season(option)
        self.coordinator.reset_applied_keys()
        await self.coordinator.async_request_refresh()


class HybridHeatingScheduleTemplateSelect(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "schedule_template"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_schedule_template"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def options(self):
        return self.coordinator.schedule.get_template_select_options()

    @property
    def current_option(self):
        return self.coordinator.schedule.get_selected_template_option()

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.schedule.async_select_template_option(option)
        self.coordinator.reset_applied_keys()
        await self.coordinator.async_request_refresh()
