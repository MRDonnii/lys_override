"""The Lys- & Scene-Override integration."""

from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .const import (
    DOMAIN,
    PLATFORMS,
    SERVICE_CLEAR_OVERRIDE,
    SERVICE_SET_DAYLIGHT_MANUAL,
    SERVICE_SET_OVERRIDE,
)
from .coordinator import LysOverrideCoordinator

_LOGGER = logging.getLogger(__name__)

SET_OVERRIDE_SCHEMA = vol.Schema(
    {
        vol.Required("room"): cv.string,
        vol.Optional("duration_minutes"): vol.All(vol.Coerce(int), vol.Range(min=1, max=1440)),
        vol.Optional("locked", default=False): cv.boolean,
        vol.Optional("reason", default="service"): cv.string,
    }
)

CLEAR_OVERRIDE_SCHEMA = vol.Schema(
    {
        vol.Optional("room"): cv.string,
        vol.Optional("restore_lights", default=True): cv.boolean,
    }
)

SET_DAYLIGHT_MANUAL_SCHEMA = vol.Schema(
    {
        vol.Required("room_id"): cv.string,
        vol.Optional("active", default=True): cv.boolean,
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Lys- & Scene-Override from a config entry."""
    coordinator = LysOverrideCoordinator(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await coordinator.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    _async_register_services(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    coordinator: LysOverrideCoordinator | None = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if coordinator is not None:
        await coordinator.async_stop()

    if not hass.data.get(DOMAIN):
        hass.data.pop(DOMAIN, None)
        for svc in (SERVICE_SET_OVERRIDE, SERVICE_CLEAR_OVERRIDE, SERVICE_SET_DAYLIGHT_MANUAL):
            if hass.services.has_service(DOMAIN, svc):
                hass.services.async_remove(DOMAIN, svc)

    return unload_ok


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options are updated."""
    await hass.config_entries.async_reload(entry.entry_id)


def _get_coordinators(hass: HomeAssistant) -> list[LysOverrideCoordinator]:
    return list(hass.data.get(DOMAIN, {}).values())


def _async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_SET_OVERRIDE):
        return

    async def handle_set_override(call: ServiceCall) -> None:
        room_arg: str = call.data["room"]
        duration: int | None = call.data.get("duration_minutes")
        locked: bool = call.data.get("locked", False)
        reason: str = call.data.get("reason", "service")

        for coordinator in _get_coordinators(hass):
            room_id = coordinator.resolve_room_id(room_arg)
            if room_id is not None:
                await coordinator.async_set_override(
                    room_id,
                    duration_minutes=duration,
                    locked=locked,
                    reason=reason,
                )
                return
        raise HomeAssistantError(f"Unknown room '{room_arg}' in {DOMAIN}")

    async def handle_clear_override(call: ServiceCall) -> None:
        room_arg: str | None = call.data.get("room")
        restore_lights: bool = call.data.get("restore_lights", True)

        if not room_arg or room_arg.strip().lower() == "all":
            for coordinator in _get_coordinators(hass):
                for room_id in list(coordinator.rooms):
                    if coordinator.states[room_id].override_active:
                        await coordinator.async_clear_override(room_id, restore_lights=restore_lights)
            return

        for coordinator in _get_coordinators(hass):
            room_id = coordinator.resolve_room_id(room_arg)
            if room_id is not None:
                await coordinator.async_clear_override(room_id, restore_lights=restore_lights)
                return
        raise HomeAssistantError(f"Unknown room '{room_arg}' in {DOMAIN}")

    async def handle_set_daylight_manual(call: ServiceCall) -> None:
        room_arg: str = call.data["room_id"]
        active: bool = call.data.get("active", True)

        for coordinator in _get_coordinators(hass):
            room_id = coordinator.resolve_room_id(room_arg)
            if room_id is not None:
                await coordinator.async_set_daylight_manual(room_id, active=active)
                return
        raise HomeAssistantError(f"Unknown room '{room_arg}' in {DOMAIN}")

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_OVERRIDE,
        handle_set_override,
        schema=SET_OVERRIDE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CLEAR_OVERRIDE,
        handle_clear_override,
        schema=CLEAR_OVERRIDE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_DAYLIGHT_MANUAL,
        handle_set_daylight_manual,
        schema=SET_DAYLIGHT_MANUAL_SCHEMA,
    )
