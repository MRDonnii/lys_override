"""Config flow and options flow for Lys- & Scene-Override."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_ADAPTIVE_LIGHTING_SWITCHES,
    CONF_AMBIENT_LIGHTS,
    CONF_AMBIENT_SCENE_EVENING,
    CONF_AMBIENT_SCENE_NIGHT,
    CONF_DAYLIGHT_DELAY_MINUTES,
    CONF_DAYLIGHT_END_SCRIPT,
    CONF_DAYLIGHT_MANUAL_EMPTY_MINUTES,
    CONF_DAYLIGHT_OFF_DELAY_MINUTES,
    CONF_DAYLIGHT_OFF_THRESHOLD,
    CONF_DAYLIGHT_ON_THRESHOLD,
    CONF_DAYLIGHT_SAVING,
    CONF_DETECT_MANUAL_CHANGES,
    CONF_DISABLE_AL_FOR_AMBIENT,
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
    CONF_REASSERT_AMBIENT_SCENE,
    CONF_RELEASE_ON_LIGHT_OFF,
    CONF_ROOM_ID,
    CONF_ROOM_LUX_ENTITY,
    CONF_ROOM_LUX_OFF_THRESHOLD,
    CONF_ROOM_LUX_ON_THRESHOLD,
    CONF_ROOM_NAME,
    CONF_ROOMS,
    CONF_SUN_ELEVATION_FALLBACK,
    CONF_SUN_ELEVATION_MIN,
    DEFAULT_DAYLIGHT_DELAY_MINUTES,
    DEFAULT_DAYLIGHT_MANUAL_EMPTY_MINUTES,
    DEFAULT_DAYLIGHT_OFF_DELAY_MINUTES,
    DEFAULT_DAYLIGHT_OFF_THRESHOLD,
    DEFAULT_DAYLIGHT_ON_THRESHOLD,
    DEFAULT_DAYLIGHT_SAVING,
    DEFAULT_DETECT_MANUAL_CHANGES,
    DEFAULT_DISABLE_AL_FOR_AMBIENT,
    DEFAULT_HOLIDAY_STATE,
    DEFAULT_HOME_ENTITY,
    DEFAULT_NIGHT_END_HOUR,
    DEFAULT_NIGHT_START_HOUR,
    DEFAULT_OVERRIDE_EMPTY_DAY_MINUTES,
    DEFAULT_OVERRIDE_EMPTY_NIGHT_MINUTES,
    DEFAULT_OVERRIDE_MAX_MINUTES,
    DEFAULT_PRESENCE_DEBOUNCE_SECONDS,
    DEFAULT_REASSERT_AMBIENT_SCENE,
    DEFAULT_RELEASE_ON_LIGHT_OFF,
    DEFAULT_SUN_ELEVATION_FALLBACK,
    DEFAULT_SUN_ELEVATION_MIN,
    DOMAIN,
    NAME,
)


def _opt_field(key: str, current: dict[str, Any], default: Any = None) -> vol.Optional:
    val = current.get(key, default)
    if val is None or val == "":
        return vol.Optional(key)
    return vol.Optional(key, description={"suggested_value": val})


def _global_schema(current: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_LUX_ENTITIES,
                default=current.get(CONF_LUX_ENTITIES, []),
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor", multiple=True)),
            vol.Required(
                CONF_DAYLIGHT_ON_THRESHOLD,
                default=current.get(CONF_DAYLIGHT_ON_THRESHOLD, DEFAULT_DAYLIGHT_ON_THRESHOLD),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=100000, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_DAYLIGHT_OFF_THRESHOLD,
                default=current.get(CONF_DAYLIGHT_OFF_THRESHOLD, DEFAULT_DAYLIGHT_OFF_THRESHOLD),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=100000, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_DAYLIGHT_DELAY_MINUTES,
                default=current.get(CONF_DAYLIGHT_DELAY_MINUTES, DEFAULT_DAYLIGHT_DELAY_MINUTES),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=60, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_DAYLIGHT_OFF_DELAY_MINUTES,
                default=current.get(CONF_DAYLIGHT_OFF_DELAY_MINUTES, DEFAULT_DAYLIGHT_OFF_DELAY_MINUTES),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=60, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_SUN_ELEVATION_MIN,
                default=current.get(CONF_SUN_ELEVATION_MIN, DEFAULT_SUN_ELEVATION_MIN),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=-18, max=30, step=0.5, unit_of_measurement="°", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_SUN_ELEVATION_FALLBACK,
                default=current.get(CONF_SUN_ELEVATION_FALLBACK, DEFAULT_SUN_ELEVATION_FALLBACK),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=45, step=0.5, unit_of_measurement="°", mode=selector.NumberSelectorMode.BOX
                )
            ),
            _opt_field(CONF_HOME_ENTITY, current, DEFAULT_HOME_ENTITY): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["zone", "binary_sensor", "input_boolean"])
            ),
            _opt_field(CONF_GUEST_ENTITY, current): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["input_boolean", "binary_sensor"])
            ),
            _opt_field(CONF_HOLIDAY_ENTITY, current): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["input_boolean", "input_select", "binary_sensor"])
            ),
            vol.Optional(
                CONF_HOLIDAY_STATE,
                default=current.get(CONF_HOLIDAY_STATE, DEFAULT_HOLIDAY_STATE),
            ): selector.TextSelector(),
            vol.Required(
                CONF_NIGHT_START_HOUR,
                default=current.get(CONF_NIGHT_START_HOUR, DEFAULT_NIGHT_START_HOUR),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=23, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_NIGHT_END_HOUR,
                default=current.get(CONF_NIGHT_END_HOUR, DEFAULT_NIGHT_END_HOUR),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=23, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_DAYLIGHT_MANUAL_EMPTY_MINUTES,
                default=current.get(CONF_DAYLIGHT_MANUAL_EMPTY_MINUTES, DEFAULT_DAYLIGHT_MANUAL_EMPTY_MINUTES),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=240, step=5, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
                )
            ),
        }
    )


def _room_schema(current: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_ROOM_NAME,
                default=current.get(CONF_ROOM_NAME, ""),
            ): selector.TextSelector(),
            vol.Required(
                CONF_LIGHT_ENTITIES,
                default=current.get(CONF_LIGHT_ENTITIES, []),
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="light", multiple=True)),
            vol.Optional(
                CONF_PRESENCE_ENTITIES,
                default=current.get(CONF_PRESENCE_ENTITIES, []),
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="binary_sensor", multiple=True)),
            _opt_field(CONF_ROOM_LUX_ENTITY, current): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
            _opt_field(CONF_ROOM_LUX_ON_THRESHOLD, current): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=100000, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            _opt_field(CONF_ROOM_LUX_OFF_THRESHOLD, current): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=100000, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_ADAPTIVE_LIGHTING_SWITCHES,
                default=current.get(CONF_ADAPTIVE_LIGHTING_SWITCHES, []),
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="switch", multiple=True)),
            _opt_field(CONF_PRESENCE_AUTOMATION, current): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="automation")
            ),
            _opt_field(CONF_DAYLIGHT_END_SCRIPT, current): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="script")
            ),
            vol.Optional(
                CONF_INHIBIT_ENTITIES,
                default=current.get(CONF_INHIBIT_ENTITIES, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["input_boolean", "binary_sensor"], multiple=True)
            ),
            vol.Optional(
                CONF_AMBIENT_LIGHTS,
                default=current.get(CONF_AMBIENT_LIGHTS, []),
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="light", multiple=True)),
            _opt_field(CONF_AMBIENT_SCENE_EVENING, current): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="scene")
            ),
            _opt_field(CONF_AMBIENT_SCENE_NIGHT, current): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="scene")
            ),
            vol.Required(
                CONF_OVERRIDE_MAX_MINUTES,
                default=current.get(CONF_OVERRIDE_MAX_MINUTES, DEFAULT_OVERRIDE_MAX_MINUTES),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=1440, step=5, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_OVERRIDE_EMPTY_DAY_MINUTES,
                default=current.get(CONF_OVERRIDE_EMPTY_DAY_MINUTES, DEFAULT_OVERRIDE_EMPTY_DAY_MINUTES),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=240, step=5, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_OVERRIDE_EMPTY_NIGHT_MINUTES,
                default=current.get(CONF_OVERRIDE_EMPTY_NIGHT_MINUTES, DEFAULT_OVERRIDE_EMPTY_NIGHT_MINUTES),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=120, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_PRESENCE_DEBOUNCE_SECONDS,
                default=current.get(CONF_PRESENCE_DEBOUNCE_SECONDS, DEFAULT_PRESENCE_DEBOUNCE_SECONDS),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0, max=120, step=5, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_DETECT_MANUAL_CHANGES,
                default=current.get(CONF_DETECT_MANUAL_CHANGES, DEFAULT_DETECT_MANUAL_CHANGES),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_RELEASE_ON_LIGHT_OFF,
                default=current.get(CONF_RELEASE_ON_LIGHT_OFF, DEFAULT_RELEASE_ON_LIGHT_OFF),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_DAYLIGHT_SAVING,
                default=current.get(CONF_DAYLIGHT_SAVING, DEFAULT_DAYLIGHT_SAVING),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_DISABLE_AL_FOR_AMBIENT,
                default=current.get(CONF_DISABLE_AL_FOR_AMBIENT, DEFAULT_DISABLE_AL_FOR_AMBIENT),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_REASSERT_AMBIENT_SCENE,
                default=current.get(CONF_REASSERT_AMBIENT_SCENE, DEFAULT_REASSERT_AMBIENT_SCENE),
            ): selector.BooleanSelector(),
        }
    )


def _validate_global_input(user_input: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if float(user_input[CONF_DAYLIGHT_OFF_THRESHOLD]) > float(user_input[CONF_DAYLIGHT_ON_THRESHOLD]):
        errors[CONF_DAYLIGHT_OFF_THRESHOLD] = "invalid_hysteresis"
    return errors


def _validate_room_input(user_input: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not str(user_input.get(CONF_ROOM_NAME, "")).strip():
        errors[CONF_ROOM_NAME] = "name_required"
    if not user_input.get(CONF_LIGHT_ENTITIES):
        errors[CONF_LIGHT_ENTITIES] = "lights_required"
    on_thr = user_input.get(CONF_ROOM_LUX_ON_THRESHOLD)
    off_thr = user_input.get(CONF_ROOM_LUX_OFF_THRESHOLD)
    if on_thr is not None and off_thr is not None and float(off_thr) > float(on_thr):
        errors[CONF_ROOM_LUX_OFF_THRESHOLD] = "invalid_hysteresis"
    return errors


class LysOverrideConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Lys- & Scene-Override."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_global_input(user_input)
            if not errors:
                options = {**user_input, CONF_ROOMS: []}
                return self.async_create_entry(title=NAME, data={}, options=options)

        return self.async_show_form(
            step_id="user",
            data_schema=_global_schema(user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> LysOverrideOptionsFlow:
        return LysOverrideOptionsFlow(config_entry)


class LysOverrideOptionsFlow(config_entries.OptionsFlow):
    """Handle options flow for Lys- & Scene-Override."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry
        self._options: dict[str, Any] = {**config_entry.data, **config_entry.options}
        self._options.setdefault(CONF_ROOMS, [])
        self._selected_room_id: str | None = None

    def _rooms(self) -> list[dict[str, Any]]:
        return list(self._options.get(CONF_ROOMS, []))

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        menu_options = ["global", "add_room"]
        if self._rooms():
            menu_options.extend(["edit_room", "remove_room"])
        return self.async_show_menu(step_id="init", menu_options=menu_options)

    async def async_step_global(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_global_input(user_input)
            if not errors:
                updated = {**self._options, **user_input}
                return self.async_create_entry(title="", data=updated)

        return self.async_show_form(
            step_id="global",
            data_schema=_global_schema(user_input or self._options),
            errors=errors,
        )

    async def async_step_add_room(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_room_input(user_input)
            if not errors:
                rooms = self._rooms()
                base_id = slugify(user_input[CONF_ROOM_NAME]) or "room"
                existing_ids = {r[CONF_ROOM_ID] for r in rooms}
                room_id = base_id
                idx = 2
                while room_id in existing_ids:
                    room_id = f"{base_id}_{idx}"
                    idx += 1
                new_room = {CONF_ROOM_ID: room_id, **user_input}
                rooms.append(new_room)
                updated = {**self._options, CONF_ROOMS: rooms}
                return self.async_create_entry(title="", data=updated)

        return self.async_show_form(
            step_id="add_room",
            data_schema=_room_schema(user_input or {}),
            errors=errors,
        )

    async def async_step_edit_room(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        rooms = self._rooms()
        if not rooms:
            return self.async_abort(reason="no_rooms")

        if user_input is not None:
            self._selected_room_id = user_input[CONF_ROOM_ID]
            return await self.async_step_edit_room_form()

        options = [
            selector.SelectOptionDict(value=r[CONF_ROOM_ID], label=r[CONF_ROOM_NAME])
            for r in rooms
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_ROOM_ID): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.DROPDOWN)
                )
            }
        )
        return self.async_show_form(step_id="edit_room", data_schema=schema)

    async def async_step_edit_room_form(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        rooms = self._rooms()
        current = next((r for r in rooms if r[CONF_ROOM_ID] == self._selected_room_id), None)
        if current is None:
            return self.async_abort(reason="room_not_found")

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_room_input(user_input)
            if not errors:
                updated_rooms = [
                    (
                        {CONF_ROOM_ID: self._selected_room_id, **user_input}
                        if r[CONF_ROOM_ID] == self._selected_room_id
                        else r
                    )
                    for r in rooms
                ]
                updated = {**self._options, CONF_ROOMS: updated_rooms}
                return self.async_create_entry(title="", data=updated)

        return self.async_show_form(
            step_id="edit_room_form",
            data_schema=_room_schema(user_input or current),
            errors=errors,
        )

    async def async_step_remove_room(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        rooms = self._rooms()
        if not rooms:
            return self.async_abort(reason="no_rooms")

        if user_input is not None:
            target_id = user_input[CONF_ROOM_ID]
            updated_rooms = [r for r in rooms if r[CONF_ROOM_ID] != target_id]
            updated = {**self._options, CONF_ROOMS: updated_rooms}
            return self.async_create_entry(title="", data=updated)

        options = [
            selector.SelectOptionDict(value=r[CONF_ROOM_ID], label=r[CONF_ROOM_NAME])
            for r in rooms
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_ROOM_ID): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.DROPDOWN)
                )
            }
        )
        return self.async_show_form(step_id="remove_room", data_schema=schema)
