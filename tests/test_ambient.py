"""Tests for ambient lighting profiles, sunset/sunrise, AL protection, and house state."""

from __future__ import annotations

from datetime import datetime

from homeassistant.util import dt as dt_util

from .conftest import setup_integration


async def test_ambient_evening_and_sunrise_turn_off(hass):
    """At sunset, empty room activates evening ambient with AL protection; sunrise turns off ambient lights."""
    tz = dt_util.get_default_time_zone()
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 10.0})
    hass.states.async_set("zone.home", "2")
    hass.states.async_set("input_boolean.holiday_mode", "off")
    hass.states.async_set("binary_sensor.living_room_presence", "off")
    hass.states.async_set("light.living_room_main", "off")
    hass.states.async_set("input_boolean.living_room_movie", "off")

    _, coordinator, calls = await setup_integration(hass)
    calls.clear()

    # Transition to sunset at 20:00 local time (evening)
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -2.0})
    await coordinator.async_evaluate_cycle(datetime(2026, 11, 1, 20, 0, tzinfo=tz))
    await hass.async_block_till_done()

    assert coordinator.states["living_room"].ambient_active is True
    assert (
        "adaptive_lighting",
        "set_manual_control",
        {"entity_id": ["switch.al_living_room"], "manual_control": True},
    ) in calls
    assert ("switch", "turn_off", {"entity_id": ["switch.al_living_room"]}) in calls
    # Reassert enabled -> scene.turn_on called twice
    scene_calls = [c for c in calls if c[0] == "scene" and c[1] == "turn_on"]
    assert len(scene_calls) == 2
    assert scene_calls[0][2]["entity_id"] == "scene.living_room_ambient_evening"

    # Transition to sunrise -> only dedicated ambient lights are turned off
    calls.clear()
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 2.0})
    await coordinator.async_evaluate_cycle(datetime(2026, 11, 2, 7, 0, tzinfo=tz))

    assert coordinator.states["living_room"].ambient_active is False
    assert (
        "light",
        "turn_off",
        {"entity_id": ["light.living_room_ambient"], "transition": 2},
    ) in calls


async def test_ambient_respects_override_holiday_and_away(hass):
    """Ambient does not activate when override is active, in holiday mode, or when nobody is home."""
    tz = dt_util.get_default_time_zone()
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -10.0})
    hass.states.async_set("zone.home", "0")
    hass.states.async_set("input_boolean.guest_mode", "off")
    hass.states.async_set("input_boolean.holiday_mode", "off")
    hass.states.async_set("binary_sensor.living_room_presence", "off")
    hass.states.async_set("light.living_room_main", "off")

    _, coordinator, calls = await setup_integration(hass)
    calls.clear()

    # Nobody home -> no ambient
    await coordinator.async_evaluate_cycle(datetime(2026, 11, 1, 23, 30, tzinfo=tz))
    assert coordinator.states["living_room"].ambient_active is False
    assert not [c for c in calls if c[0] == "scene"]

    # Guest mode turns on -> night ambient activates
    hass.states.async_set("input_boolean.guest_mode", "on")
    await coordinator.async_evaluate_cycle(datetime(2026, 11, 1, 23, 30, tzinfo=tz))
    assert coordinator.states["living_room"].ambient_active is True
    scene_calls = [c for c in calls if c[0] == "scene" and c[1] == "turn_on"]
    assert scene_calls[-1][2]["entity_id"] == "scene.living_room_ambient_night"

    # Holiday mode turns on -> ambient lights turn off
    calls.clear()
    hass.states.async_set("input_boolean.holiday_mode", "on")
    await coordinator.async_evaluate_cycle(datetime(2026, 11, 1, 23, 35, tzinfo=tz))
    assert coordinator.states["living_room"].ambient_active is False
    assert (
        "light",
        "turn_off",
        {"entity_id": ["light.living_room_ambient"], "transition": 2},
    ) in calls
