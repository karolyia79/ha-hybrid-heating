"""Select entity for activating a custom schedule template."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import build_device_info

NORMAL_OPTION = "__normal__"


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HybridHeatingTemplateSelect(coordinator, entry)])


class HybridHeatingTemplateSelect(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "template_override"
    _attr_icon = "mdi:calendar-edit"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_template_override"
        self._attr_device_info = build_device_info(entry.entry_id)

    def _template_option(self, template_id: str, template: dict) -> str:
        name = str(template.get("name") or template_id)
        return f"{name} [{template_id}]"

    def _options(self) -> list[str]:
        templates = self.coordinator.schedule.data.get("templates", {})
        options = [self._template_option(template_id, template) for template_id, template in templates.items()]
        return [NORMAL_OPTION, *options]

    @property
    def options(self) -> list[str]:
        return self._options()

    @property
    def current_option(self) -> str:
        template_id = self.coordinator.active_template_id
        if not template_id:
            return NORMAL_OPTION
        template = self.coordinator.schedule.data.get("templates", {}).get(template_id)
        return self._template_option(template_id, template) if template else NORMAL_OPTION

    async def async_select_option(self, option: str) -> None:
        if option == NORMAL_OPTION:
            template_id = None
        else:
            template_id = None
            for tid, template in self.coordinator.schedule.data.get("templates", {}).items():
                if self._template_option(tid, template) == option:
                    template_id = tid
                    break
            if template_id is None:
                raise ValueError(f"Unknown custom template option: {option}")

        if self.coordinator.set_active_template(template_id):
            await self.coordinator.async_request_refresh()
