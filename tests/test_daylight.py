"""Tests for daylight hysteresis and daylight-saving behavior."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from custom_components.lys_override.daylight import DaylightHysteresis

from .conftest import setup_integration


def test_daylight_value_and_time_hysteresis():
    """Value hysteresis + time delay prevents flickering in overcast weather."""
    tracker = DaylightHysteresis(
        on_threshold=35.0,
        off_threshold=20.0,
        on_delay_minutes=10,
        off_delay_minutes=2,
        sun_elevation_min=3.0,
        sun_elevation_fallback=10.0,
    )
    t0 = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)

    # Initial evaluation: low irradiance -> dark
    snap = tracker.evaluate(15.0, 15.0, t0)
    assert snap.is_daylight is False
    assert snap.source == "sensor"

    # Rises above ON threshold -> pending, not yet daylight
    snap = tracker.evaluate(40.0, 15.0, t0 + timedelta(minutes=1))
    assert snap.is_daylight is False
    assert snap.pending_target is True

    # Drops into deadband (25 is between 20 and 35) before delay completes -> pending cancelled
    snap = tracker.evaluate(25.0, 15.0, t0 + timedelta(minutes=5))
    assert snap.is_daylight is False
    assert snap.pending_target is None

    # Rises above ON threshold again and stays for 10 min -> switches to daylight
    snap = tracker.evaluate(42.0, 18.0, t0 + timedelta(minutes=6))
    assert snap.is_daylight is False
    snap = tracker.evaluate(45.0, 19.0, t0 + timedelta(minutes=16))
    assert snap.is_daylight is True
    assert snap.pending_target is None

    # Overcast dip to 25 (still above OFF threshold 20) -> remains daylight
    snap = tracker.evaluate(25.0, 20.0, t0 + timedelta(minutes=25))
    assert snap.is_daylight is True
    assert snap.pending_target is None

    # Drops below OFF threshold -> waits off_delay (2 min) before turning off
    snap = tracker.evaluate(18.0, 20.0, t0 + timedelta(minutes=30))
    assert snap.is_daylight is True
    assert snap.pending_target is False

    snap = tracker.evaluate(18.0, 20.0, t0 + timedelta(minutes=32))
    assert snap.is_daylight is False


def test_daylight_sun_below_min_and_fallback():
    """Sun below min forces dark immediately; missing sensor falls back to sun elevation."""
    tracker = DaylightHysteresis(
        on_threshold=35.0,
        off_threshold=20.0,
        on_delay_minutes=10,
        off_delay_minutes=2,
        sun_elevation_min=3.0,
        sun_elevation_fallback=10.0,
    )
    t0 = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)

    # Sensor missing, sun high -> fallback daylight
    snap = tracker.evaluate(None, 22.0, t0)
    assert snap.is_daylight is True
    assert snap.source == "sun_fallback"

    # Sun drops below min elevation -> turns off immediately even with off_delay=2
    snap = tracker.evaluate(None, 2.5, t0 + timedelta(seconds=30))
    assert snap.is_daylight is False
    assert snap.source == "sun_below_min"


async def test_daylight_ended_turns_on_occupied_room(hass):
    """When daylight disappears, an occupied dark room runs its daylight_end_script."""
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 15.0})
    hass.states.async_set("sensor.outdoor_solar", "80")
    hass.states.async_set("zone.home", "2")
    hass.states.async_set("input_boolean.holiday_mode", "off")
    hass.states.async_set("binary_sensor.living_room_presence", "on")
    hass.states.async_set("light.living_room_main", "off")
    hass.states.async_set("input_boolean.living_room_movie", "off")

    _, coordinator, calls = await setup_integration(
        hass,
        global_overrides={
            "daylight_delay_minutes": 0,
            "daylight_off_delay_minutes": 0,
        },
    )
    assert coordinator.global_daylight.snapshot.is_daylight is True

    calls.clear()
    hass.states.async_set("sensor.outdoor_solar", "10")
    await hass.async_block_till_done()

    assert coordinator.global_daylight.snapshot.is_daylight is False
    assert ("script", "turn_on", {"entity_id": "script.living_room_apply_al"}) in calls


async def test_room_specific_lux_and_manual_daylight_timeout(hass):
    """Room lux sensor overrides global daylight; manual light on during daylight resets after empty timeout."""
    from homeassistant.core import Context

    from custom_components.lys_override.const import PROFILE_DAYLIGHT_MANUAL, PROFILE_DAYLIGHT_PAUSED

    from .conftest import make_room_config

    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 25.0})
    hass.states.async_set("sensor.outdoor_solar", "10")
    hass.states.async_set("sensor.kitchen_lux", "250")
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.kitchen_presence", "on")
    hass.states.async_set("light.kitchen_main", "off")

    room = make_room_config(
        room_id="kitchen",
        name="Kitchen",
        lux_entity="sensor.kitchen_lux",
        lux_on_threshold=150.0,
        lux_off_threshold=80.0,
        detect_manual_changes=False,
    )
    _, coordinator, _ = await setup_integration(
        hass,
        rooms=[room],
        global_overrides={
            "daylight_delay_minutes": 0,
            "daylight_off_delay_minutes": 0,
            "daylight_manual_empty_minutes": 30,
        },
    )

    assert coordinator.global_daylight.snapshot.is_daylight is False
    assert coordinator.is_room_daylight("kitchen") is True
    assert coordinator.get_room_active_profile("kitchen") == PROFILE_DAYLIGHT_PAUSED

    # User manually turns on light during daylight
    hass.states.async_set("light.kitchen_main", "on", context=Context(user_id="user-1"))
    await hass.async_block_till_done()
    assert coordinator.states["kitchen"].daylight_manual is True
    assert coordinator.get_room_active_profile("kitchen") == PROFILE_DAYLIGHT_MANUAL

    # Room becomes empty -> after 30 min daylight_manual resets
    hass.states.async_set("binary_sensor.kitchen_presence", "off")
    await hass.async_block_till_done()
    empty_since = coordinator.states["kitchen"].daylight_manual_empty_since
    assert empty_since is not None
    await coordinator.async_evaluate_cycle(empty_since + timedelta(minutes=31))
    assert coordinator.states["kitchen"].daylight_manual is False
    assert coordinator.get_room_active_profile("kitchen") == PROFILE_DAYLIGHT_PAUSED


async def test_daylight_threshold_number_and_room_daylight_saving_switch(hass):
    """Number entity controls active daylight_on_threshold and switch controls per-room daylight saving."""
    from custom_components.lys_override.const import PROFILE_AUTO, PROFILE_DAYLIGHT_PAUSED

    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20.0})
    hass.states.async_set("sensor.outdoor_solar", "50")
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.living_room_presence", "on")
    hass.states.async_set("light.living_room_main", "off")

    _, coordinator, calls = await setup_integration(
        hass,
        global_overrides={
            "daylight_delay_minutes": 0,
            "daylight_off_delay_minutes": 0,
        },
    )

    # Initially 50 >= 35 -> daylight active, room uses daylight_paused
    assert coordinator.global_daylight.snapshot.is_daylight is True
    assert coordinator.get_room_active_profile("living_room") == PROFILE_DAYLIGHT_PAUSED

    # Turn off per-room dagslys_spar switch -> profile falls back to auto and daylight end does not fire
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": "switch.lys_override_living_room_dagslys_spar"},
        blocking=True,
    )
    assert coordinator.get_room_active_profile("living_room") == PROFILE_AUTO

    calls.clear()
    # Raise threshold above 50 -> daylight stays on while 50 > off_threshold (20), then turns off at 15;
    # room has daylight_saving disabled so script is NOT called
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.lys_override_dagslys_graense", "value": 80},
        blocking=True,
    )
    assert coordinator.daylight_on_threshold == 80.0
    assert coordinator.global_daylight.snapshot.threshold_on == 80.0

    hass.states.async_set("sensor.outdoor_solar", "15")
    await hass.async_block_till_done()
    assert coordinator.global_daylight.snapshot.is_daylight is False
    assert ("script", "turn_on", {"entity_id": "script.living_room_apply_al"}) not in calls

    # Solar rises back to 50 -> stays dark because active threshold_on is 80
    hass.states.async_set("sensor.outdoor_solar", "50")
    await hass.async_block_till_done()
    assert coordinator.global_daylight.snapshot.is_daylight is False

    # Lower threshold to 40 (50 >= 40) -> daylight turns back on
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.lys_override_dagslys_graense", "value": 40},
        blocking=True,
    )
    assert coordinator.global_daylight.snapshot.is_daylight is True

    # Re-enable room dagslys_spar -> room profile is daylight_paused again
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": "switch.lys_override_living_room_dagslys_spar"},
        blocking=True,
    )
    assert coordinator.get_room_active_profile("living_room") == PROFILE_DAYLIGHT_PAUSED
