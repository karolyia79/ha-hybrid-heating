"""Core status and optional diagnostic sensors (respects active subsystems)."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfEnergy, UnitOfTime
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ALL_MODES,
    CONF_ENABLE_DIAGNOSTICS,
    CONF_HAS_BATTERY,
    CONF_HAS_BUFFER,
    CONF_HAS_PV,
    DOMAIN,
    MODE_STANDBY,
    infer_subsystems,
)
from .coordinator import build_device_info


def _remove_if_exists(hass, unique_ids: list[str]) -> None:
    ent_reg = er.async_get(hass)
    for uid in unique_ids:
        eid = ent_reg.async_get_entity_id("sensor", DOMAIN, uid)
        if eid:
            ent_reg.async_remove(eid)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    cfg = {**entry.data, **entry.options}
    subs = infer_subsystems(cfg)
    enable_diag = bool(cfg.get(CONF_ENABLE_DIAGNOSTICS, False))

    entities: list[SensorEntity] = [
        HybridHeatingModeSensor(coordinator, entry),
        HybridHeatingSummarySensor(coordinator, entry),
    ]

    stale_uids: list[str] = []

    if subs[CONF_HAS_PV]:
        entities.extend([
            HybridHeatingPvRuntimeSensor(coordinator, entry),
            HybridHeatingPvEnergySensor(coordinator, entry),
        ])
    else:
        stale_uids.extend([f"{entry.entry_id}_pv_runtime", f"{entry.entry_id}_pv_energy_estimate"])

    if subs[CONF_HAS_BATTERY]:
        entities.extend([
            HybridHeatingBatteryRuntimeSensor(coordinator, entry),
            HybridHeatingBatteryEnergySensor(coordinator, entry),
        ])
    else:
        stale_uids.extend([f"{entry.entry_id}_battery_runtime", f"{entry.entry_id}_battery_energy_estimate"])

    if enable_diag and subs[CONF_HAS_PV]:
        entities.extend([
            HybridHeatingPvCoverageSensor(coordinator, entry),
            HybridHeatingPvStageSensor(coordinator, entry),
        ])
    else:
        stale_uids.extend([f"{entry.entry_id}_pv_coverage", f"{entry.entry_id}_pv_ac_stage"])

    if enable_diag and subs[CONF_HAS_BUFFER]:
        entities.append(HybridHeatingBufferDeltaSensor(coordinator, entry))
    else:
        stale_uids.append(f"{entry.entry_id}_buffer_delta_t")

    if stale_uids:
        _remove_if_exists(hass, stale_uids)

    async_add_entities(entities)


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
            "control_mode": d.get("control_mode"),
            "mode_reason": d.get("mode_reason"),
            "season_profile": d.get("season_profile"),
            "selected_template": d.get("selected_template"),
            "pure_pv_active": d.get("pure_pv_active"),
            "battery_can_discharge": d.get("battery_can_discharge"),
            "battery_heating_active": d.get("battery_heating_active"),
            "fancoil_active": d.get("fancoil_active"),
            "manual_override_count": d.get("manual_override_count", 0),
            "cycle_week": d.get("cycle_week"),
            "cycle_day": d.get("cycle_day"),
            "active_special": d.get("active_special"),
            "sensor_fault": d.get("sensor_fault"),
        }


class HybridHeatingSummarySensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "system_summary"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ALL_MODES
    _attr_icon = "mdi:home-thermometer"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_summary"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("mode", MODE_STANDBY)

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        device_faults = {
            entity_id: {
                "room_sensor_fault": device["room_sensor_fault"],
                "window_sensor_fault": device["window_sensor_fault"],
                "unavailable": device["hvac_mode"] in ("unknown", "unavailable"),
            }
            for entity_id, device in data.get("devices", {}).items()
            if (
                device["room_sensor_fault"]
                or device["window_sensor_fault"]
                or device["hvac_mode"] in ("unknown", "unavailable")
            )
        }
        return {
            "mode_reason": data.get("mode_reason"),
            "control_mode": data.get("control_mode"),
            "season_profile": data.get("season_profile"),
            "selected_template": data.get("selected_template"),
            "buffer_temp": data.get("buffer_temp"),
            "buffer_trend": data.get("buffer_trend"),
            "buffer_rate_c_per_h": data.get("buffer_rate_c_per_h"),
            "return_temp": data.get("return_temp"),
            "indoor_temp": data.get("indoor_temp"),
            "outdoor_temp": data.get("outdoor_temp"),
            "outdoor_temp_source": data.get("outdoor_temp_source"),
            "pv_watts": data.get("pv_watts"),
            "load_watts": data.get("load_watts"),
            "soc": data.get("soc"),
            "pv_coverage_pct": data.get("pv_coverage_pct"),
            "pump_running": data.get("pump_running"),
            "fancoil_active": data.get("fancoil_active"),
            "solar_pause_blocked_by_cold": data.get("solar_pause_blocked_by_cold"),
            "cooling_mode_active": data.get("cooling_mode_active"),
            "indoor_humidity": data.get("indoor_humidity"),
            "indoor_dew_point": data.get("indoor_dew_point"),
            "dew_point_guard_active": data.get("dew_point_guard_active"),
            "solar_thermal_active": (data.get("solar_thermal") or {}).get("active"),
            "a2w_active": (data.get("a2w") or {}).get("active"),
            "gas_active": (data.get("gas") or {}).get("active"),
            "manual_override_count": data.get("manual_override_count", 0),
            "circuits_active": sum(1 for c in data.get("circuits", []) if c.get("active")),
            "sensor_fault": data.get("sensor_fault") or bool(device_faults),
            "device_faults": device_faults,
            "buffer_overheat": data.get("buffer_overheat"),
            "frost_any_active": data.get("frost_any_active"),
            "pv_runtime_hours": data.get("pv_runtime_hours"),
            "battery_runtime_hours": data.get("battery_runtime_hours"),
            "pv_estimated_energy_kwh": data.get("pv_estimated_energy_kwh"),
            "battery_estimated_energy_kwh": data.get("battery_estimated_energy_kwh"),
        }


class HybridHeatingPvRuntimeSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "pv_runtime"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:solar-power"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_pv_runtime"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("pv_runtime_hours", 0.0)


class HybridHeatingBatteryRuntimeSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "battery_runtime"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:battery-clock"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_battery_runtime"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("battery_runtime_hours", 0.0)


class HybridHeatingPvEnergySensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "pv_energy_estimate"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:solar-power-variant"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_pv_energy_estimate"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("pv_estimated_energy_kwh", 0.0)


class HybridHeatingBatteryEnergySensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "battery_energy_estimate"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:battery-clock"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_battery_energy_estimate"
        self._attr_device_info = build_device_info(entry.entry_id)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get("battery_estimated_energy_kwh", 0.0)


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
