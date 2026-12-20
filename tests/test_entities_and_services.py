"""Tests for entities, switches, button and services."""

from __future__ import annotations

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.lys_override.const import (
    DOMAIN,
    SERVICE_CLEAR_OVERRIDE,
    SERVICE_SET_DAYLIGHT_MANUAL,
    SERVICE_SET_OVERRIDE,
)

from .conftest import make_room_config, setup_integration


async def test_entities_created_and_updated(hass):
    """Global and per-room entities exist and reflect state changes."""
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20.0})
    hass.states.async_set("sensor.outdoor_solar", "10")
    hass.states.async_set("zone.home", "1")
    hass.states.async_set("binary_sensor.living_room_presence", "on")
    hass.states.async_set("light.living_room_main", "off")

    await setup_integration(hass)

    assert hass.states.get("binary_sensor.lys_override_dagslys_aktiv").state == "off"
    assert hass.states.get("binary_sensor.lys_override_nogen_overstyret").state == "off"
    assert hass.states.get("sensor.lys_override_aktive_overrides").state == "0"
    assert hass.states.get("switch.lys_override_ambient_aktiv").state == "on"
    num_state = hass.states.get("number.lys_override_dagslys_graense")
    assert num_state is not None
    assert float(num_state.state) == 35.0
    assert num_state.attributes["min"] == 5.0
    assert num_state.attributes["max"] == 150.0
    assert num_state.attributes["step"] == 5.0
    assert num_state.attributes["unit_of_measurement"] == "W/m²"
    assert num_state.attributes["mode"] == "slider"

    assert hass.states.get("binary_sensor.lys_override_living_room_override_aktiv").state == "off"
    assert hass.states.get("binary_sensor.lys_override_living_room_dagslys_aktiv").state == "off"
    assert hass.states.get("binary_sensor.lys_override_living_room_dagslys_manuel").state == "off"
    assert hass.states.get("sensor.lys_override_living_room_override_resterende").state == "0"
    assert hass.states.get("sensor.lys_override_living_room_aktiv_lysprofil").state == "auto"
    assert hass.states.get("switch.lys_override_living_room_las_override").state == "off"
    assert hass.states.get("switch.lys_override_living_room_ambient_aktiv").state == "on"
    assert hass.states.get("switch.lys_override_living_room_dagslys_spar").state == "on"
    assert hass.states.get("button.lys_override_living_room_nulstil_override") is not None

    # Turn on lock switch -> override becomes active and locked
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": "switch.lys_override_living_room_las_override"},
        blocking=True,
    )
    assert hass.states.get("binary_sensor.lys_override_living_room_override_aktiv").state == "on"
    assert hass.states.get("binary_sensor.lys_override_nogen_overstyret").state == "on"
    assert hass.states.get("sensor.lys_override_aktive_overrides").state == "1"
    assert hass.states.get("sensor.lys_override_living_room_aktiv_lysprofil").state == "locked"

    # Press reset button -> override clears
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.lys_override_living_room_nulstil_override"},
        blocking=True,
    )
    assert hass.states.get("binary_sensor.lys_override_living_room_override_aktiv").state == "off"
    assert hass.states.get("sensor.lys_override_aktive_overrides").state == "0"


async def test_services_set_and_clear_override(hass):
    """Services set_override and clear_override work for single room, all rooms, and reject unknown rooms."""
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20.0})
    hass.states.async_set("zone.home", "1")
    rooms = [
        make_room_config(room_id="living_room", name="Living Room"),
        make_room_config(room_id="kitchen", name="Kitchen"),
    ]
    await setup_integration(hass, rooms=rooms)

    # Set override by room name
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_OVERRIDE,
        {"room": "Living Room", "duration_minutes": 45, "reason": "dinner"},
        blocking=True,
    )
    assert hass.states.get("binary_sensor.lys_override_living_room_override_aktiv").state == "on"
    rem = int(hass.states.get("sensor.lys_override_living_room_override_resterende").state)
    assert 44 <= rem <= 45

    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_OVERRIDE,
        {"room": "kitchen", "locked": True},
        blocking=True,
    )
    assert hass.states.get("sensor.lys_override_aktive_overrides").state == "2"

    # Clear all overrides
    await hass.services.async_call(
        DOMAIN,
        SERVICE_CLEAR_OVERRIDE,
        {"room": "all"},
        blocking=True,
    )
    assert hass.states.get("sensor.lys_override_aktive_overrides").state == "0"

    # Unknown room raises HomeAssistantError
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_OVERRIDE,
            {"room": "nonexistent"},
            blocking=True,
        )


async def test_state_persists_across_reload(hass):
    """Locked override, ambient switch, daylight threshold and daylight saving persist across reload."""
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20.0})
    hass.states.async_set("zone.home", "1")
    entry, _, _ = await setup_integration(hass)

    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": "switch.lys_override_living_room_las_override"},
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": "switch.lys_override_ambient_aktiv"},
        blocking=True,
    )
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": "switch.lys_override_living_room_dagslys_spar"},
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.lys_override_dagslys_graense", "value": 85},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_DAYLIGHT_MANUAL,
        {"room_id": "living_room"},
        blocking=True,
    )

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get("switch.lys_override_living_room_las_override").state == "on"
    assert hass.states.get("binary_sensor.lys_override_living_room_override_aktiv").state == "on"
    assert hass.states.get("switch.lys_override_ambient_aktiv").state == "off"
    assert hass.states.get("switch.lys_override_living_room_dagslys_spar").state == "off"
    assert float(hass.states.get("number.lys_override_dagslys_graense").state) == 85.0
    assert hass.states.get("binary_sensor.lys_override_living_room_dagslys_manuel").state == "on"


async def test_unique_ids_and_set_daylight_manual_service(hass):
    """Verify unique_ids and set_daylight_manual service behavior."""
    from homeassistant.helpers import entity_registry as er

    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 20.0})
    hass.states.async_set("zone.home", "1")
    entry, coordinator, _ = await setup_integration(hass)

    ent_reg = er.async_get(hass)
    assert (
        ent_reg.async_get("number.lys_override_dagslys_graense").unique_id
        == f"{entry.entry_id}_dagslys_graense"
    )
    assert (
        ent_reg.async_get("switch.lys_override_living_room_dagslys_spar").unique_id
        == f"{entry.entry_id}_living_room_dagslys_spar"
    )
    assert (
        ent_reg.async_get("binary_sensor.lys_override_living_room_dagslys_manuel").unique_id
        == f"{entry.entry_id}_living_room_dagslys_manuel"
    )

    # Default active=True
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_DAYLIGHT_MANUAL,
        {"room_id": "living_room"},
        blocking=True,
    )
    assert coordinator.states["living_room"].daylight_manual is True
    assert hass.states.get("binary_sensor.lys_override_living_room_dagslys_manuel").state == "on"

    # Explicit active=False
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_DAYLIGHT_MANUAL,
        {"room_id": "living_room", "active": False},
        blocking=True,
    )
    assert coordinator.states["living_room"].daylight_manual is False
    assert hass.states.get("binary_sensor.lys_override_living_room_dagslys_manuel").state == "off"

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_DAYLIGHT_MANUAL,
            {"room_id": "nonexistent"},
            blocking=True,
        )


def test_translations_and_manifests_valid_json():
    """All JSON metadata and translation files are valid and aligned."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    comp = root / "custom_components" / "lys_override"

    hacs = json.loads((root / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["name"] == "Lys- & Scene-Override"
    assert hacs["render_readme"] is True

    manifest = json.loads((comp / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "lys_override"
    assert manifest["codeowners"] == ["@MRDonnii"]

    strings = json.loads((comp / "strings.json").read_text(encoding="utf-8"))
    en = json.loads((comp / "translations" / "en.json").read_text(encoding="utf-8"))
    da = json.loads((comp / "translations" / "da.json").read_text(encoding="utf-8"))
    assert strings.keys() == en.keys() == da.keys()
    assert strings["entity"].keys() == en["entity"].keys() == da["entity"].keys()
    for platform_key in strings["entity"]:
        assert strings["entity"][platform_key].keys() == da["entity"][platform_key].keys()
