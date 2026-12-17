"""Binary sensor entities — Auto-Away is always recorded; diagnostics are optional."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import MATCH_ALL
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_ENABLE_DIAGNOSTICS, DOMAIN
from .coordinator import build_device_info


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    cfg = {**entry.data, **entry.options}
    enable_diag = bool(cfg.get(CONF_ENABLE_DIAGNOSTICS, False))

    entities: list[BinarySensorEntity] = [
        HybridHeatingAwayBinarySensor(coordinator, entry),
    ]

    diag_unique_ids = [
        f"{entry.entry_id}_frost_active",
        f"{entry.entry_id}_buffer_overheat",
    ]

    if enable_diag:
        entities.extend([
            HybridHeatingFrostBinarySensor(coordinator, entry),
            HybridHeatingOverheatBinarySensor(coordinator, entry),
        ])
    else:
        ent_reg = er.async_get(hass)
        for uid in diag_unique_ids:
            eid = ent_reg.async_get_entity_id("binary_sensor", DOMAIN, uid)
            if eid:
                ent_reg.async_remove(eid)

    async_add_entities(entities)


class HybridHeatingAwayBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Indicates whether Auto-Away eco mode is currently active (recorded)."""

    _attr_has_entity_name = True
    _attr_translation_key = "away_active"
    _attr_icon = "mdi:home-clock"
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_away_active"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def is_on(self) -> bool:
        return bool((self.coordinator.data or {}).get("away_active", False))


class HybridHeatingFrostBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Optional diagnostic binary sensor: any room in frost protection."""

    _attr_has_entity_name = True
    _attr_translation_key = "frost_active"
    _attr_device_class = BinarySensorDeviceClass.COLD

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_frost_active"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def is_on(self) -> bool:
        return bool((self.coordinator.data or {}).get("frost_any_active", False))


class HybridHeatingOverheatBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Optional diagnostic binary sensor: buffer overheat dump active."""

    _attr_has_entity_name = True
    _attr_translation_key = "buffer_overheat"
    _attr_device_class = BinarySensorDeviceClass.HEAT

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_buffer_overheat"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def is_on(self) -> bool:
        return bool((self.coordinator.data or {}).get("buffer_overheat", False))
