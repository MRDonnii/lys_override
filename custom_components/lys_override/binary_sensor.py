"""Binary sensor platform for Lys- & Scene-Override."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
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
    entities: list[BinarySensorEntity] = [
        GlobalDaylightBinarySensor(coordinator),
        GlobalAnyOverrideBinarySensor(coordinator),
    ]
    for room_id in coordinator.rooms:
        entities.append(RoomOverrideBinarySensor(coordinator, room_id))
        entities.append(RoomDaylightBinarySensor(coordinator, room_id))
        entities.append(RoomDaylightManualBinarySensor(coordinator, room_id))
    async_add_entities(entities)


class GlobalDaylightBinarySensor(LysOverrideGlobalEntity, BinarySensorEntity):
    """Indicates whether global daylight is active (with hysteresis)."""

    _attr_device_class = BinarySensorDeviceClass.LIGHT
    _attr_icon = "mdi:white-balance-sunny"

    def __init__(self, coordinator: LysOverrideCoordinator) -> None:
        super().__init__(coordinator, "dagslys_aktiv", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self.coordinator.global_daylight.snapshot.is_daylight

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.global_daylight.snapshot
        return {
            "source": snap.source,
            "sensor_value": snap.sensor_value,
            "sun_elevation": snap.sun_elevation,
            "threshold_on": snap.threshold_on,
            "threshold_off": snap.threshold_off,
            "pending_target": snap.pending_target,
            "pending_since": snap.pending_since.isoformat() if snap.pending_since else None,
        }


class GlobalAnyOverrideBinarySensor(LysOverrideGlobalEntity, BinarySensorEntity):
    """Indicates whether at least one room currently has an active override."""

    _attr_icon = "mdi:gesture-tap-button"

    def __init__(self, coordinator: LysOverrideCoordinator) -> None:
        super().__init__(coordinator, "nogen_overstyret", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return len(self.coordinator.get_active_override_rooms()) > 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "active_rooms": self.coordinator.get_active_override_rooms(),
            "locked_rooms": self.coordinator.get_locked_rooms(),
        }


class RoomOverrideBinarySensor(LysOverrideRoomEntity, BinarySensorEntity):
    """Indicates whether manual override is active in a room."""

    _attr_icon = "mdi:gesture-tap-button"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "override_aktiv", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self.coordinator.states[self.room_id].override_active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self.coordinator.states[self.room_id]
        return {
            "reason": state.override_reason,
            "locked": state.override_locked,
            "started_at": state.override_started_at.isoformat() if state.override_started_at else None,
            "expires_at": state.override_expires_at.isoformat() if state.override_expires_at else None,
            "empty_timer_expires_at": (
                state.empty_timer_expires_at.isoformat() if state.empty_timer_expires_at else None
            ),
            "daylight_manual": state.daylight_manual,
        }


class RoomDaylightBinarySensor(LysOverrideRoomEntity, BinarySensorEntity):
    """Indicates whether daylight is active for a specific room."""

    _attr_device_class = BinarySensorDeviceClass.LIGHT
    _attr_icon = "mdi:weather-sunny"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "dagslys_aktiv", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self.coordinator.is_room_daylight(self.room_id)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.get_room_daylight_snapshot(self.room_id)
        room = self.coordinator.rooms[self.room_id]
        return {
            "uses_room_sensor": room.lux_entity is not None,
            "source": snap.source,
            "sensor_value": snap.sensor_value,
            "sun_elevation": snap.sun_elevation,
            "threshold_on": snap.threshold_on,
            "threshold_off": snap.threshold_off,
            "daylight_saving_enabled": self.coordinator.states[self.room_id].daylight_saving_enabled,
            "daylight_manual": self.coordinator.states[self.room_id].daylight_manual,
        }


class RoomDaylightManualBinarySensor(LysOverrideRoomEntity, BinarySensorEntity):
    """Indicates whether lights were manually turned on during daylight in a room."""

    _attr_icon = "mdi:lightbulb-on-outline"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "dagslys_manuel", "binary_sensor")

    @property
    def is_on(self) -> bool:
        return self.coordinator.states[self.room_id].daylight_manual

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self.coordinator.states[self.room_id]
        return {
            "empty_since": (
                state.daylight_manual_empty_since.isoformat()
                if state.daylight_manual_empty_since
                else None
            ),
            "daylight_saving_enabled": state.daylight_saving_enabled,
        }
