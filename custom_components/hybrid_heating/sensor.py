"""Optional diagnostic sensors — ONLY created when enable_diagnostics is ON."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ALL_MODES, CONF_ENABLE_DIAGNOSTICS, DOMAIN, MODE_STANDBY
from .coordinator import build_device_info


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    cfg = {**entry.data, **entry.options}
    enable_diag = bool(cfg.get(CONF_ENABLE_DIAGNOSTICS, False))

    diag_unique_ids = [
        f"{entry.entry_id}_mode",
        f"{entry.entry_id}_pv_coverage",
        f"{entry.entry_id}_buffer_delta_t",
        f"{entry.entry_id}_pv_ac_stage",
    ]

    if not enable_diag:
        ent_reg = er.async_get(hass)
        for uid in diag_unique_ids:
            eid = ent_reg.async_get_entity_id("sensor", DOMAIN, uid)
            if eid:
                ent_reg.async_remove(eid)
        return

    async_add_entities([
        HybridHeatingModeSensor(coordinator, entry),
        HybridHeatingPvCoverageSensor(coordinator, entry),
        HybridHeatingBufferDeltaSensor(coordinator, entry),
        HybridHeatingPvStageSensor(coordinator, entry),
    ])


class HybridHeatingModeSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "operating_mode"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ALL_MODES
    _attr_icon = "mdi:hvac"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_mode"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("mode", MODE_STANDBY)

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data or {}
        return {
            "pure_pv_active": d.get("pure_pv_active"),
            "battery_can_discharge": d.get("battery_can_discharge"),
            "battery_heating_active": d.get("battery_heating_active"),
            "fancoil_active": d.get("fancoil_active"),
            "cycle_week": d.get("cycle_week"),
            "cycle_day": d.get("cycle_day"),
            "active_special": d.get("active_special"),
            "sensor_fault": d.get("sensor_fault"),
        }


class HybridHeatingPvCoverageSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "pv_coverage"
    _attr_icon = "mdi:solar-power"
    _attr_native_unit_of_measurement = "%"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_pv_coverage"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("pv_coverage_pct", 0.0)


class HybridHeatingBufferDeltaSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "buffer_delta_t"
    _attr_icon = "mdi:thermometer-chevron-up"
    _attr_native_unit_of_measurement = "°C"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_buffer_delta_t"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("buffer_delta_t", 0.0)


class HybridHeatingPvStageSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "pv_ac_stage"
    _attr_icon = "mdi:air-conditioner"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_pv_ac_stage"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("pure_pv_stage", 0)
