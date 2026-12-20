"""Base entities for Lys- & Scene-Override."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME
from .coordinator import LysOverrideCoordinator


class LysOverrideEntity(Entity):
    """Base entity connected to the coordinator dispatcher."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: LysOverrideCoordinator) -> None:
        self.coordinator = coordinator

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                self.coordinator.signal_name,
                self._handle_coordinator_update,
            )
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()


class LysOverrideGlobalEntity(LysOverrideEntity):
    """Entity attached to the global Lys- & Scene-Override service device."""

    def __init__(
        self,
        coordinator: LysOverrideCoordinator,
        key: str,
        platform: str,
    ) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{coordinator.entry.entry_id}_global_{key}"
        self._attr_translation_key = key
        self.entity_id = f"{platform}.{DOMAIN}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=NAME,
            manufacturer="MRDonnii",
            model=NAME,
            entry_type=DeviceEntryType.SERVICE,
        )


class LysOverrideRoomEntity(LysOverrideEntity):
    """Entity attached to a specific room device."""

    def __init__(
        self,
        coordinator: LysOverrideCoordinator,
        room_id: str,
        key: str,
        platform: str,
    ) -> None:
        super().__init__(coordinator)
        self.room_id = room_id
        self._key = key
        room = coordinator.rooms[room_id]
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{room_id}_{key}"
        self._attr_translation_key = key
        self.entity_id = f"{platform}.{DOMAIN}_{room_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{coordinator.entry.entry_id}_{room_id}")},
            name=f"{NAME} – {room.name}",
            manufacturer="MRDonnii",
            model="Rumstyring",
            entry_type=DeviceEntryType.SERVICE,
            via_device=(DOMAIN, coordinator.entry.entry_id),
        )
