"""Button platform for Lys- & Scene-Override."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import LysOverrideCoordinator
from .entity import LysOverrideRoomEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LysOverrideCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([RoomResetOverrideButton(coordinator, room_id) for room_id in coordinator.rooms])


class RoomResetOverrideButton(LysOverrideRoomEntity, ButtonEntity):
    """Button to immediately clear override and restore automatic lighting."""

    _attr_icon = "mdi:restore"

    def __init__(self, coordinator: LysOverrideCoordinator, room_id: str) -> None:
        super().__init__(coordinator, room_id, "nulstil_override", "button")

    async def async_press(self) -> None:
        await self.coordinator.async_clear_override(self.room_id, restore_lights=True)
