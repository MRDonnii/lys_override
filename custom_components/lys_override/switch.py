"""Switch platform for Lys- & Scene-Override."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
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
    entities: list[SwitchEntity] = [GlobalAmbientSwitch(coordinator)]
    for room_id in coordinator.rooms:
        entities.append(RoomLockOverrideSwitch(coordinator, room_id))
        entities.append(RoomAmbientSwitch(coordinator, room_id))
        entities.append(RoomDaylightSavingSwitch(coordinator, room_id))
    async_add_entities(entities)


class GlobalAmbientSwitch(LysOverrideGlobalEntity, SwitchEntity):
    """Master switch for ambient lighting across all rooms."""

    _attr_icon = "mdi:lightbulb-night-outline"

    def __init__(self, coordinator: LysOverrideCoordinator) -> None:
        super().__init__(coordinator, "ambient_aktiv", "switch")

    @property
    def is_on(self) -> bool:
        return self.coordinator.global_ambient_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_global_ambient(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_global_ambient(False)


class RoomLockOverrideSwitch(LysOverrideRoomEntity, SwitchEntity):
    """Locks manual override permanently in a room until turned off."""

    _attr_icon = "mdi:lock-outline"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "las_override", "switch")

    @property
    def is_on(self) -> bool:
        return self.coordinator.states[self.room_id].override_locked

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_room_lock(self.room_id, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_room_lock(self.room_id, False)


class RoomAmbientSwitch(LysOverrideRoomEntity, SwitchEntity):
    """Enables or disables ambient lighting for a specific room."""

    _attr_icon = "mdi:lamp-outline"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "ambient_aktiv", "switch")

    @property
    def is_on(self) -> bool:
        return self.coordinator.states[self.room_id].ambient_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_room_ambient(self.room_id, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_room_ambient(self.room_id, False)


class RoomDaylightSavingSwitch(LysOverrideRoomEntity, SwitchEntity):
    """Enables or disables daylight saving for a specific room."""

    _attr_icon = "mdi:weather-sunny"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "dagslys_spar", "switch")

    @property
    def is_on(self) -> bool:
        return self.coordinator.states[self.room_id].daylight_saving_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_room_daylight_saving(self.room_id, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_room_daylight_saving(self.room_id, False)
