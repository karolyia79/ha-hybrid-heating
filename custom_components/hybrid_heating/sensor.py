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
    else:
        async_add_entities([
            HybridHeatingModeSensor(coordinator, entry),
            HybridHeatingPvCoverageSensor(coordinator, entry),
            HybridHeatingBufferDeltaSensor(coordinator, entry),
            HybridHeatingPvStageSensor(coordinator, entry),
        ])

    async_add_entities([HybridHeatingSystemSummarySensor(coordinator, entry)])


class HybridHeatingSystemSummarySensor(CoordinatorEntity, SensorEntity):
    """Always-available overview of temperatures, pump state and controlled devices."""

    _attr_has_entity_name = True
    _attr_translation_key = "system_summary"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ALL_MODES
    _attr_icon = "mdi:home-thermometer"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_system_summary"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("mode", MODE_STANDBY)

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data or {}
        devices = d.get("devices", {})
        heating_devices = {
            entity_id: {
                "hvac_mode": info.get("hvac_mode"),
                "target_temperature": info.get("current_target"),
                "room_temperature": info.get("room_temp"),
                "device_temperature": info.get("device_temperature"),
                "temperature_source": info.get("temperature_source"),
                "type": info.get("type"),
                "enabled": info.get("enabled"),
                "scheduled_on": info.get("scheduled_on"),
                "scheduled_temperature": info.get("scheduled_temp"),
                "source": info.get("source"),
                "frost_active": info.get("frost_active"),
                "window_paused": info.get("window_paused"),
                "cooling_protected": info.get("cooling_protected"),
            }
            for entity_id, info in devices.items()
        }
        heating_active = d.get("fancoil_active", False) or any(
            info.get("hvac_mode") in ("heat", "on") for info in devices.values()
        )
        return {
            "heating_active": heating_active,
            "pump_running": d.get("pump_running"),
            "buffer_temperature": d.get("buffer_temp"),
            "return_temperature": d.get("return_temp"),
            "indoor_temperature": d.get("indoor_temp"),
            "outdoor_temperature": d.get("outdoor_temp"),
            "pv_power": d.get("pv_watts"),
            "house_load": d.get("load_watts"),
            "battery_soc": d.get("soc"),
            "away_active": d.get("away_active"),
            "buffer_overheat": d.get("buffer_overheat"),
            "summer_standby": d.get("summer_standby"),
            "sensor_fault": d.get("sensor_fault"),
            "active_template_id": d.get("active_template_id"),
            "active_template_name": d.get("active_template_name"),
            "devices": heating_devices,
        }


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
