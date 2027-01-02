"""Virtual Hybrid Room Climate entities (one unified thermostat per configured room)."""

from __future__ import annotations

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, MATCH_ALL, UnitOfTemperature
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import build_device_info


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    rooms = coordinator.schedule.get_rooms()
    active_uids = {f"{entry.entry_id}_room_{r['id']}" for r in rooms}

    ent_reg = er.async_get(hass)
    for reg_entry in list(er.async_entries_for_config_entry(ent_reg, entry.entry_id)):
        if (
            reg_entry.domain == "climate"
            and reg_entry.unique_id.startswith(f"{entry.entry_id}_room_")
            and reg_entry.unique_id not in active_uids
        ):
            ent_reg.async_remove(reg_entry.entity_id)

    entities = [
        HybridHeatingRoomClimate(coordinator, entry, room["id"], room["name"])
        for room in rooms
    ]
    if entities:
        async_add_entities(entities)


class HybridHeatingRoomClimate(CoordinatorEntity, ClimateEntity):
    """Unified virtual room thermostat bridging fancoils, ACs, A2W heat pumps, gas & external thermostats."""

    _attr_has_entity_name = True
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT, HVACMode.COOL, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_min_temp = 16.0
    _attr_max_temp = 30.0
    _attr_target_temperature_step = 0.5
    _attr_icon = "mdi:thermostat"
    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(self, coordinator, entry, room_id: str, room_name: str):
        super().__init__(coordinator)
        self._room_id = room_id
        self._attr_name = room_name
        self._attr_unique_id = f"{entry.entry_id}_room_{room_id}"
        self._attr_device_info = build_device_info(entry.entry_id)

    def _room_live(self) -> dict:
        rooms = (self.coordinator.data or {}).get("rooms", {})
        return rooms.get(self._room_id, {})

    @property
    def current_temperature(self) -> float | None:
        return self._room_live().get("room_temp")

    @property
    def current_humidity(self) -> float | None:
        return self._room_live().get("room_humidity")

    @property
    def target_temperature(self) -> float | None:
        return self._room_live().get("effective_target")

    @property
    def hvac_mode(self) -> HVACMode:
        mode = self._room_live().get("hvac_mode", "off")
        if mode == "cool":
            return HVACMode.COOL
        if mode == "heat":
            return HVACMode.HEAT
        return HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction:
        live = self._room_live()
        if live.get("active_cooling"):
            return HVACAction.COOLING
        if live.get("active_heating"):
            return HVACAction.HEATING
        if live.get("hvac_mode") in ("heat", "cool"):
            return HVACAction.IDLE
        return HVACAction.OFF

    @property
    def extra_state_attributes(self):
        live = self._room_live()
        return {
            "room_id": self._room_id,
            "active_heat_source": live.get("active_heat_source"),
            "manual_override_active": live.get("manual_override_active", False),
            "manual_override_remaining_min": live.get("manual_override_remaining_min", 0),
            "room_humidity": live.get("room_humidity"),
            "dew_point": live.get("dew_point"),
            "devices": live.get("devices", []),
            "wall_thermostats": live.get("wall_thermostats", []),
        }

    async def async_set_temperature(self, **kwargs) -> None:
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is None:
            return
        is_cool = bool((self.coordinator.data or {}).get("cooling_mode_active", False))
        mode_str = "cool" if (self.hvac_mode == HVACMode.COOL or is_cool) else "heat"
        self.coordinator.set_room_manual_override(
            self._room_id, mode=mode_str, temp=float(temp), source="virtual_room_climate"
        )
        await self.coordinator._async_persist_runtime()
        await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.COOL:
            mode_str = "cool"
        elif hvac_mode == HVACMode.HEAT:
            mode_str = "heat"
        else:
            mode_str = "off"
        cur_t = self.target_temperature or (24.0 if mode_str == "cool" else 21.0)
        self.coordinator.set_room_manual_override(
            self._room_id,
            mode=mode_str,
            temp=cur_t if mode_str != "off" else None,
            source="virtual_room_climate",
        )
        await self.coordinator._async_persist_runtime()
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self) -> None:
        is_cool = bool((self.coordinator.data or {}).get("cooling_mode_active", False))
        await self.async_set_hvac_mode(HVACMode.COOL if is_cool else HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
