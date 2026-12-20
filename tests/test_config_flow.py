"""Tests for Config Flow and Options Flow."""

from __future__ import annotations

import voluptuous_serialize
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv

from custom_components.lys_override.const import (
    CONF_DAYLIGHT_OFF_THRESHOLD,
    CONF_DAYLIGHT_ON_THRESHOLD,
    CONF_LIGHT_ENTITIES,
    CONF_ROOM_ID,
    CONF_ROOM_NAME,
    CONF_ROOMS,
    DOMAIN,
)


def _assert_serialisable(flow_result) -> None:
    if flow_result.get("data_schema") is not None:
        voluptuous_serialize.convert(
            flow_result["data_schema"],
            custom_serializer=cv.custom_serializer,
        )


async def test_config_flow_single_instance_and_validation(hass):
    """User config flow validates hysteresis and enforces single instance."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    _assert_serialisable(result)

    # Invalid hysteresis (off > on)
    bad = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_DAYLIGHT_ON_THRESHOLD: 20,
            CONF_DAYLIGHT_OFF_THRESHOLD: 40,
        },
    )
    assert bad["type"] is FlowResultType.FORM
    assert bad["errors"] == {CONF_DAYLIGHT_OFF_THRESHOLD: "invalid_hysteresis"}

    # Valid submission
    ok = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_DAYLIGHT_ON_THRESHOLD: 40,
            CONF_DAYLIGHT_OFF_THRESHOLD: 20,
        },
    )
    assert ok["type"] is FlowResultType.CREATE_ENTRY
    assert ok["options"][CONF_DAYLIGHT_ON_THRESHOLD] == 40
    await hass.async_block_till_done()

    # Second instance is aborted
    again = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert again["type"] is FlowResultType.ABORT
    assert again["reason"] == "single_instance_allowed"


async def test_options_flow_add_edit_remove_room(hass):
    """Options flow can update global settings and add/edit/remove rooms."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    await hass.config_entries.flow.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    # Open options menu -> initially only global + add_room
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["type"] is FlowResultType.MENU
    assert "add_room" in flow["menu_options"]
    assert "edit_room" not in flow["menu_options"]

    # Add a room
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "add_room"}
    )
    assert flow["type"] is FlowResultType.FORM
    _assert_serialisable(flow)

    created = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            CONF_ROOM_NAME: "Kitchen",
            CONF_LIGHT_ENTITIES: ["light.kitchen_main"],
        },
    )
    assert created["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert len(entry.options[CONF_ROOMS]) == 1
    assert entry.options[CONF_ROOMS][0][CONF_ROOM_ID] == "kitchen"

    # Edit the room
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert "edit_room" in flow["menu_options"]
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "edit_room"}
    )
    _assert_serialisable(flow)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {CONF_ROOM_ID: "kitchen"}
    )
    assert flow["step_id"] == "edit_room_form"
    _assert_serialisable(flow)
    edited = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            CONF_ROOM_NAME: "Kitchen Main",
            CONF_LIGHT_ENTITIES: ["light.kitchen_main", "light.kitchen_strip"],
        },
    )
    assert edited["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_ROOMS][0][CONF_ROOM_NAME] == "Kitchen Main"

    # Remove the room
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "remove_room"}
    )
    _assert_serialisable(flow)
    removed = await hass.config_entries.options.async_configure(
        flow["flow_id"], {CONF_ROOM_ID: "kitchen"}
    )
    assert removed["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_ROOMS] == []
