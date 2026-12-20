"""Shared test fixtures for Lys- & Scene-Override."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lys_override import coordinator as coord_mod
from custom_components.lys_override.const import (
    CONF_ADAPTIVE_LIGHTING_SWITCHES,
    CONF_AMBIENT_LIGHTS,
    CONF_AMBIENT_SCENE_EVENING,
    CONF_AMBIENT_SCENE_NIGHT,
    CONF_DAYLIGHT_DELAY_MINUTES,
    CONF_DAYLIGHT_END_SCRIPT,
    CONF_DAYLIGHT_OFF_DELAY_MINUTES,
    CONF_DAYLIGHT_OFF_THRESHOLD,
    CONF_DAYLIGHT_ON_THRESHOLD,
    CONF_DAYLIGHT_SAVING,
    CONF_DETECT_MANUAL_CHANGES,
    CONF_GUEST_ENTITY,
    CONF_HOLIDAY_ENTITY,
    CONF_HOLIDAY_STATE,
    CONF_HOME_ENTITY,
    CONF_INHIBIT_ENTITIES,
    CONF_LIGHT_ENTITIES,
    CONF_LUX_ENTITIES,
    CONF_NIGHT_END_HOUR,
    CONF_NIGHT_START_HOUR,
    CONF_OVERRIDE_EMPTY_DAY_MINUTES,
    CONF_OVERRIDE_EMPTY_NIGHT_MINUTES,
    CONF_OVERRIDE_MAX_MINUTES,
    CONF_PRESENCE_AUTOMATION,
    CONF_PRESENCE_DEBOUNCE_SECONDS,
    CONF_PRESENCE_ENTITIES,
    CONF_RELEASE_ON_LIGHT_OFF,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_ROOMS,
    DOMAIN,
    NAME,
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def fast_delays(monkeypatch):
    """Avoid real wall-clock sleeps in unit tests."""
    monkeypatch.setattr(coord_mod, "REASSERT_DELAY_SECONDS", 0.0)
    monkeypatch.setattr(coord_mod, "INTEGRATION_ACTION_GRACE_SECONDS", 0.0)
    yield


def register_mock_services(hass) -> list[tuple[str, str, dict[str, Any]]]:
    """Register lightweight spy services and listen on call_service events."""
    from homeassistant.const import EVENT_CALL_SERVICE

    calls: list[tuple[str, str, dict[str, Any]]] = []

    def _on_call_service(event):
        calls.append(
            (
                event.data["domain"],
                event.data["service"],
                dict(event.data.get("service_data", {})),
            )
        )

    hass.bus.async_listen(EVENT_CALL_SERVICE, _on_call_service)

    async def _noop(call):
        return None

    for domain, service in [
        ("light", "turn_on"),
        ("light", "turn_off"),
        ("scene", "turn_on"),
        ("switch", "turn_on"),
        ("switch", "turn_off"),
        ("automation", "turn_on"),
        ("automation", "turn_off"),
        ("script", "turn_on"),
        ("adaptive_lighting", "set_manual_control"),
    ]:
        if not hass.services.has_service(domain, service):
            hass.services.async_register(domain, service, _noop)

    return calls


def make_room_config(
    room_id: str = "living_room",
    name: str = "Living Room",
    **overrides: Any,
) -> dict[str, Any]:
    base: dict[str, Any] = {
        CONF_ROOM_ID: room_id,
        CONF_ROOM_NAME: name,
        CONF_LIGHT_ENTITIES: [f"light.{room_id}_main"],
        CONF_PRESENCE_ENTITIES: [f"binary_sensor.{room_id}_presence"],
        CONF_ADAPTIVE_LIGHTING_SWITCHES: [f"switch.al_{room_id}"],
        CONF_PRESENCE_AUTOMATION: f"automation.{room_id}_presence",
        CONF_DAYLIGHT_END_SCRIPT: f"script.{room_id}_apply_al",
        CONF_INHIBIT_ENTITIES: [f"input_boolean.{room_id}_movie"],
        CONF_AMBIENT_LIGHTS: [f"light.{room_id}_ambient"],
        CONF_AMBIENT_SCENE_EVENING: f"scene.{room_id}_ambient_evening",
        CONF_AMBIENT_SCENE_NIGHT: f"scene.{room_id}_ambient_night",
        CONF_OVERRIDE_MAX_MINUTES: 120,
        CONF_OVERRIDE_EMPTY_DAY_MINUTES: 60,
        CONF_OVERRIDE_EMPTY_NIGHT_MINUTES: 10,
        CONF_PRESENCE_DEBOUNCE_SECONDS: 20,
        CONF_DETECT_MANUAL_CHANGES: True,
        CONF_RELEASE_ON_LIGHT_OFF: False,
        CONF_DAYLIGHT_SAVING: True,
    }
    base.update(overrides)
    return base


async def setup_integration(
    hass,
    *,
    rooms: list[dict[str, Any]] | None = None,
    global_overrides: dict[str, Any] | None = None,
):
    """Set up a MockConfigEntry and return (entry, coordinator, service_calls)."""
    calls = register_mock_services(hass)
    options: dict[str, Any] = {
        CONF_LUX_ENTITIES: ["sensor.outdoor_solar"],
        CONF_DAYLIGHT_ON_THRESHOLD: 35.0,
        CONF_DAYLIGHT_OFF_THRESHOLD: 20.0,
        CONF_DAYLIGHT_DELAY_MINUTES: 10,
        CONF_DAYLIGHT_OFF_DELAY_MINUTES: 2,
        CONF_HOME_ENTITY: "zone.home",
        CONF_GUEST_ENTITY: "input_boolean.guest_mode",
        CONF_HOLIDAY_ENTITY: "input_boolean.holiday_mode",
        CONF_HOLIDAY_STATE: "on",
        CONF_NIGHT_START_HOUR: 23,
        CONF_NIGHT_END_HOUR: 6,
        CONF_ROOMS: rooms if rooms is not None else [make_room_config()],
    }
    if global_overrides:
        options.update(global_overrides)

    entry = MockConfigEntry(domain=DOMAIN, title=NAME, data={}, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][entry.entry_id]
    return entry, coordinator, calls
