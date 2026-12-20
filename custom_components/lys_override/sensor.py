"""Sensor platform for Lys- & Scene-Override."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import LysOverrideCoordinator
from .entity import LysOverrideGlobalEntity, LysOverrideRoomEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LysOverrideCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        GlobalActiveOverridesSensor(coordinator),
        GlobalModeSensor(coordinator),
    ]
    for room_id in coordinator.rooms:
        entities.append(RoomOverrideRemainingSensor(coordinator, room_id))
        entities.append(RoomActiveProfileSensor(coordinator, room_id))
    async_add_entities(entities)


class GlobalActiveOverridesSensor(LysOverrideGlobalEntity, SensorEntity):
    """Number of rooms with an active override."""

    _attr_icon = "mdi:counter"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: LysOverrideCoordinator) -> None:
        super().__init__(coordinator, "aktive_overrides", "sensor")

    @property
    def native_value(self) -> int:
        return len(self.coordinator.get_active_override_rooms())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "rooms": self.coordinator.get_active_override_rooms(),
            "locked_rooms": self.coordinator.get_locked_rooms(),
            "total_rooms": len(self.coordinator.rooms),
        }


class GlobalModeSensor(LysOverrideGlobalEntity, SensorEntity):
    """Current house-wide lighting mode."""

    _attr_icon = "mdi:home-lightbulb-outline"

    def __init__(self, coordinator: LysOverrideCoordinator) -> None:
        super().__init__(coordinator, "aktiv_tilstand", "sensor")

    @property
    def native_value(self) -> str:
        return self.coordinator.get_global_mode()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "somebody_home": self.coordinator.is_somebody_home(),
            "holiday": self.coordinator.is_holiday(),
            "ambient_allowed": self.coordinator.is_ambient_allowed_globally(),
            "sun_below_horizon": self.coordinator.is_sun_below_horizon(),
            "night_period": self.coordinator.is_night_period(),
        }


class RoomOverrideRemainingSensor(LysOverrideRoomEntity, SensorEntity):
    """Remaining override duration in minutes for a room."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_icon = "mdi:timer-sand"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "override_resterende", "sensor")

    @property
    def native_value(self) -> int:
        return self.coordinator.get_override_remaining_minutes(self.room_id)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self.coordinator.states[self.room_id]
        return {
            "override_active": state.override_active,
            "locked": state.override_locked,
            "expires_at": state.override_expires_at.isoformat() if state.override_expires_at else None,
            "empty_timer_expires_at": (
                state.empty_timer_expires_at.isoformat() if state.empty_timer_expires_at else None
            ),
        }


class RoomActiveProfileSensor(LysOverrideRoomEntity, SensorEntity):
    """Active lighting profile for a room."""

    _attr_icon = "mdi:lightbulb-auto-outline"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "aktiv_lysprofil", "sensor")

    @property
    def native_value(self) -> str:
        return self.coordinator.get_room_active_profile(self.room_id)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self.coordinator.states[self.room_id]
        return {
            "occupied": self.coordinator.is_room_occupied(self.room_id),
            "lights_on": self.coordinator.are_room_lights_on(self.room_id),
            "ambient_enabled": state.ambient_enabled,
            "ambient_active": state.ambient_active,
            "inhibited": self.coordinator.is_room_inhibited(self.room_id),
        }
