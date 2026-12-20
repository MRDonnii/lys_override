"""Tests for manual room override, empty-room timers, debounce, lock and restore."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from homeassistant.core import Context

from custom_components.lys_override.const import PROFILE_LOCKED, PROFILE_OVERRIDE

from .conftest import make_room_config, setup_integration


async def test_manual_light_change_triggers_override_and_pauses_automation(hass):
    """A user-initiated light change activates override and pauses presence + AL."""
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20.0})
    hass.states.async_set("sensor.outdoor_solar", "10")
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.living_room_presence", "on")
    hass.states.async_set("light.living_room_main", "off")

    _, coordinator, calls = await setup_integration(hass)
    calls.clear()

    # Simulate user turning light on from UI/app
    hass.states.async_set(
        "light.living_room_main",
        "on",
        {"brightness": 200},
        context=Context(user_id="user-123"),
    )
    await hass.async_block_till_done()

    state = coordinator.states["living_room"]
    assert state.override_active is True
    assert state.override_reason == "manual_light_change"
    assert coordinator.get_room_active_profile("living_room") == PROFILE_OVERRIDE
    assert (
        "automation",
        "turn_off",
        {"entity_id": "automation.living_room_presence", "stop_actions": True},
    ) in calls
    assert (
        "adaptive_lighting",
        "set_manual_control",
        {"entity_id": ["switch.al_living_room"], "manual_control": True},
    ) in calls


async def test_empty_room_timer_day_vs_night_and_debounce(hass):
    """Empty timer uses day vs night timeout and cancels when presence returns past debounce."""
    hass.states.async_set("sun.sun", "below_horizon", {"elevation": -8.0})
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.living_room_presence", "on")
    hass.states.async_set("light.living_room_main", "on")

    _, coordinator, calls = await setup_integration(hass)
    await coordinator.async_set_override("living_room", reason="dimmer_scene")
    assert coordinator.states["living_room"].empty_timer_expires_at is None

    # Room becomes empty at night -> 10 min empty timer starts
    hass.states.async_set("binary_sensor.living_room_presence", "off")
    await hass.async_block_till_done()
    expires = coordinator.states["living_room"].empty_timer_expires_at
    assert expires is not None

    # Person walks back in briefly, stays past 20s debounce -> empty timer cancelled
    hass.states.async_set("binary_sensor.living_room_presence", "on")
    await hass.async_block_till_done()
    t_after_debounce = coordinator.states["living_room"].presence_detected_since + timedelta(seconds=25)
    await coordinator.async_evaluate_cycle(t_after_debounce)
    assert coordinator.states["living_room"].empty_timer_expires_at is None
    assert coordinator.states["living_room"].override_active is True

    # Room becomes empty again and timer expires -> override cleared & automation resumed
    hass.states.async_set("binary_sensor.living_room_presence", "off")
    await hass.async_block_till_done()
    expires2 = coordinator.states["living_room"].empty_timer_expires_at
    assert expires2 is not None

    calls.clear()
    await coordinator.async_evaluate_cycle(expires2 + timedelta(seconds=5))
    assert coordinator.states["living_room"].override_active is False
    assert ("automation", "turn_on", {"entity_id": "automation.living_room_presence"}) in calls
    assert (
        "adaptive_lighting",
        "set_manual_control",
        {"entity_id": ["switch.al_living_room"], "manual_control": False},
    ) in calls
    assert ("switch", "turn_on", {"entity_id": ["switch.al_living_room"]}) in calls


async def test_max_duration_releases_override_unless_locked(hass):
    """Max duration releases override even if occupied; lock prevents expiry."""
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 25.0})
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.living_room_presence", "on")
    hass.states.async_set("light.living_room_main", "on")

    _, coordinator, _ = await setup_integration(hass)

    # Normal override expires after max duration
    await coordinator.async_set_override("living_room", duration_minutes=30, reason="manual")
    exp = coordinator.states["living_room"].override_expires_at
    assert exp is not None
    await coordinator.async_evaluate_cycle(exp + timedelta(seconds=1))
    assert coordinator.states["living_room"].override_active is False

    # Locked override never expires
    await coordinator.async_set_room_lock("living_room", True)
    assert coordinator.states["living_room"].override_locked is True
    assert coordinator.get_room_active_profile("living_room") == PROFILE_LOCKED

    await coordinator.async_evaluate_cycle(datetime.now(UTC) + timedelta(hours=12))
    assert coordinator.states["living_room"].override_active is True
    assert coordinator.states["living_room"].override_locked is True

    # Unlocking clears override
    await coordinator.async_set_room_lock("living_room", False)
    assert coordinator.states["living_room"].override_active is False


async def test_release_on_light_off_option(hass):
    """When release_on_light_off is enabled, turning all room lights off clears override."""
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20.0})
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.office_presence", "on")
    hass.states.async_set("light.office_main", "on")

    room = make_room_config(room_id="office", name="Office", release_on_light_off=True)
    _, coordinator, _ = await setup_integration(hass, rooms=[room])

    await coordinator.async_set_override("office", reason="manual")
    assert coordinator.states["office"].override_active is True

    hass.states.async_set("light.office_main", "off", context=Context(user_id="user-1"))
    await hass.async_block_till_done()
    assert coordinator.states["office"].override_active is False
