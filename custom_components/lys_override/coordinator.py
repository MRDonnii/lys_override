"""Central coordinator/engine for Lys- & Scene-Override."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    EventStateChangedData,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ROOMS,
    INTEGRATION_ACTION_GRACE_SECONDS,
    MODE_AMBIENT_EVENING,
    MODE_AMBIENT_NIGHT,
    MODE_AWAY,
    MODE_DAYLIGHT,
    MODE_HOLIDAY,
    MODE_NORMAL,
    PROFILE_AMBIENT_EVENING,
    PROFILE_AMBIENT_NIGHT,
    PROFILE_AUTO,
    PROFILE_AWAY,
    PROFILE_DAYLIGHT_MANUAL,
    PROFILE_DAYLIGHT_PAUSED,
    PROFILE_INHIBITED,
    PROFILE_LOCKED,
    PROFILE_OVERRIDE,
    REASSERT_DELAY_SECONDS,
    SIGNAL_UPDATE,
    STORAGE_KEY,
    STORAGE_VERSION,
    TICK_INTERVAL_SECONDS,
)
from .daylight import DaylightHysteresis, DaylightSnapshot
from .models import GlobalConfig, RoomConfig, RoomRuntimeState

_LOGGER = logging.getLogger(__name__)

_INVALID_STATES = {STATE_UNKNOWN, STATE_UNAVAILABLE, "", "none", "None"}


class LysOverrideCoordinator:
    """Manages room lighting overrides, daylight hysteresis, and ambient profiles."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        merged = {**entry.data, **entry.options}
        self.global_config = GlobalConfig.from_dict(merged)
        self.rooms: dict[str, RoomConfig] = {}
        self.states: dict[str, RoomRuntimeState] = {}
        self.room_daylight: dict[str, DaylightHysteresis] = {}
        self.global_ambient_enabled: bool = True
        self.daylight_on_threshold: float = self.global_config.daylight_on_threshold

        self.global_daylight = self._build_daylight_tracker(
            on_thr=self.daylight_on_threshold,
            off_thr=self.global_config.daylight_off_threshold,
        )

        for raw_room in merged.get(CONF_ROOMS, []):
            room = RoomConfig.from_dict(raw_room)
            self.rooms[room.room_id] = room
            self.states[room.room_id] = RoomRuntimeState(daylight_saving_enabled=room.daylight_saving)
            if room.lux_entity:
                self.room_daylight[room.room_id] = self._build_daylight_tracker(
                    on_thr=(
                        room.lux_on_threshold
                        if room.lux_on_threshold is not None
                        else self.daylight_on_threshold
                    ),
                    off_thr=(
                        room.lux_off_threshold
                        if room.lux_off_threshold is not None
                        else self.global_config.daylight_off_threshold
                    ),
                )

        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{STORAGE_KEY}.{entry.entry_id}")
        self._unsubs: list[Any] = []
        self._previous_global_daylight: bool | None = None
        self._previous_sun_below: bool | None = None

    def _build_daylight_tracker(self, on_thr: float, off_thr: float) -> DaylightHysteresis:
        return DaylightHysteresis(
            on_threshold=on_thr,
            off_threshold=off_thr,
            on_delay_minutes=self.global_config.daylight_delay_minutes,
            off_delay_minutes=self.global_config.daylight_off_delay_minutes,
            sun_elevation_min=self.global_config.sun_elevation_min,
            sun_elevation_fallback=self.global_config.sun_elevation_fallback,
        )

    @property
    def signal_name(self) -> str:
        return f"{SIGNAL_UPDATE}_{self.entry.entry_id}"

    async def async_start(self) -> None:
        """Load persisted state, evaluate initial conditions, and attach listeners."""
        await self._async_load_state()
        now = dt_util.utcnow()
        self._evaluate_all_daylight(now)
        self._previous_global_daylight = self.global_daylight.snapshot.is_daylight
        self._previous_sun_below = self.is_sun_below_horizon()

        # Check any persisted timers that expired while HA was stopped
        await self._async_check_timers(now)

        tracked_entities = self._collect_tracked_entities()
        if tracked_entities:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass,
                    sorted(tracked_entities),
                    self._async_handle_state_change,
                )
            )

        self._unsubs.append(
            async_track_time_interval(
                self.hass,
                self._async_tick,
                timedelta(seconds=TICK_INTERVAL_SECONDS),
            )
        )
        self._notify()

    async def async_stop(self) -> None:
        """Detach listeners and persist state."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        await self._async_save_state()

    def _collect_tracked_entities(self) -> set[str]:
        entities: set[str] = {"sun.sun"}
        entities.update(self.global_config.lux_entities)
        for opt in (
            self.global_config.home_entity,
            self.global_config.guest_entity,
            self.global_config.holiday_entity,
        ):
            if opt:
                entities.add(opt)
        for room in self.rooms.values():
            entities.update(room.light_entities)
            entities.update(room.presence_entities)
            entities.update(room.inhibit_entities)
            if room.lux_entity:
                entities.add(room.lux_entity)
        return entities

    def _apply_daylight_on_threshold(self, threshold: float) -> None:
        self.daylight_on_threshold = float(threshold)
        self.global_daylight.on_threshold = self.daylight_on_threshold
        self.global_daylight.off_threshold = min(
            self.global_config.daylight_off_threshold,
            self.daylight_on_threshold,
        )
        for room_id, tracker in self.room_daylight.items():
            room = self.rooms[room_id]
            if room.lux_on_threshold is None:
                tracker.on_threshold = self.daylight_on_threshold
                base_off = (
                    room.lux_off_threshold
                    if room.lux_off_threshold is not None
                    else self.global_config.daylight_off_threshold
                )
                tracker.off_threshold = min(base_off, self.daylight_on_threshold)

    async def _async_load_state(self) -> None:
        data = await self._store.async_load()
        if not isinstance(data, dict):
            return
        self.global_ambient_enabled = bool(data.get("global_ambient_enabled", True))
        if data.get("daylight_on_threshold") is not None:
            with contextlib.suppress(TypeError, ValueError):
                self._apply_daylight_on_threshold(float(data["daylight_on_threshold"]))
        rooms_data = data.get("rooms", {})
        if isinstance(rooms_data, dict):
            for room_id, room_state in self.states.items():
                if isinstance(rooms_data.get(room_id), dict):
                    room_state.restore_from_storage(rooms_data[room_id])

    async def _async_save_state(self) -> None:
        payload = {
            "global_ambient_enabled": self.global_ambient_enabled,
            "daylight_on_threshold": self.daylight_on_threshold,
            "rooms": {room_id: state.to_storage() for room_id, state in self.states.items()},
        }
        await self._store.async_save(payload)

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self.hass, self.signal_name)

    # ------------------------------------------------------------------
    # State readers & derived properties
    # ------------------------------------------------------------------

    def _get_float_state(self, entity_id: str) -> float | None:
        state = self.hass.states.get(entity_id)
        if state is None or state.state in _INVALID_STATES:
            return None
        try:
            return float(state.state)
        except ValueError:
            return None

    def get_sun_elevation(self) -> float | None:
        state = self.hass.states.get("sun.sun")
        if state is None:
            return None
        elev = state.attributes.get("elevation")
        if elev is None:
            return None
        try:
            return float(elev)
        except (TypeError, ValueError):
            return None

    def is_sun_below_horizon(self) -> bool:
        state = self.hass.states.get("sun.sun")
        if state is not None and state.state == "below_horizon":
            return True
        elev = self.get_sun_elevation()
        return elev is not None and elev < 0.0

    def is_somebody_home(self) -> bool:
        if self.global_config.guest_entity:
            guest_state = self.hass.states.get(self.global_config.guest_entity)
            if guest_state is not None and guest_state.state == STATE_ON:
                return True
        if not self.global_config.home_entity:
            return True
        home_state = self.hass.states.get(self.global_config.home_entity)
        if home_state is None or home_state.state in _INVALID_STATES:
            return True
        if home_state.state == STATE_ON:
            return True
        if home_state.state == STATE_OFF:
            return False
        try:
            return int(float(home_state.state)) > 0
        except ValueError:
            return home_state.state.lower() not in {"not_home", "away", "off", "0"}

    def is_holiday(self) -> bool:
        if not self.global_config.holiday_entity:
            return False
        state = self.hass.states.get(self.global_config.holiday_entity)
        if state is None:
            return False
        return state.state.lower() == self.global_config.holiday_state.lower()

    def is_ambient_allowed_globally(self) -> bool:
        return self.global_ambient_enabled and self.is_somebody_home() and not self.is_holiday()

    def is_night_period(self, now: datetime | None = None) -> bool:
        local_now = dt_util.as_local(now or dt_util.utcnow())
        hour = local_now.hour
        start = self.global_config.night_start_hour
        end = self.global_config.night_end_hour
        if start == end:
            return False
        if start > end:
            return hour >= start or hour < end
        return start <= hour < end

    def get_room_daylight_snapshot(self, room_id: str) -> DaylightSnapshot:
        if room_id in self.room_daylight:
            return self.room_daylight[room_id].snapshot
        return self.global_daylight.snapshot

    def is_room_daylight(self, room_id: str) -> bool:
        return self.get_room_daylight_snapshot(room_id).is_daylight

    def is_room_occupied(self, room_id: str) -> bool:
        room = self.rooms[room_id]
        if not room.presence_entities:
            return False
        return any(
            (st := self.hass.states.get(eid)) is not None and st.state == STATE_ON
            for eid in room.presence_entities
        )

    def is_room_inhibited(self, room_id: str) -> bool:
        room = self.rooms[room_id]
        return any(
            (st := self.hass.states.get(eid)) is not None and st.state == STATE_ON
            for eid in room.inhibit_entities
        )

    def are_room_lights_on(self, room_id: str) -> bool:
        room = self.rooms[room_id]
        return any(
            (st := self.hass.states.get(eid)) is not None and st.state == STATE_ON
            for eid in room.light_entities
        )

    def get_override_remaining_minutes(self, room_id: str, now: datetime | None = None) -> int:
        state = self.states[room_id]
        if not state.override_active:
            return 0
        if state.override_locked:
            return 0
        ref = now or dt_util.utcnow()
        candidates = [
            dt for dt in (state.override_expires_at, state.empty_timer_expires_at) if dt is not None
        ]
        if not candidates:
            return 0
        earliest = min(candidates)
        remaining_s = max(0.0, (earliest - ref).total_seconds())
        return int((remaining_s + 59) // 60)

    def get_room_active_profile(self, room_id: str, now: datetime | None = None) -> str:
        state = self.states[room_id]
        if state.override_locked:
            return PROFILE_LOCKED
        if state.override_active:
            return PROFILE_OVERRIDE
        if self.is_room_inhibited(room_id):
            return PROFILE_INHIBITED
        if not self.is_somebody_home() or self.is_holiday():
            return PROFILE_AWAY
        if state.daylight_saving_enabled and self.is_room_daylight(room_id):
            if state.daylight_manual:
                return PROFILE_DAYLIGHT_MANUAL
            return PROFILE_DAYLIGHT_PAUSED
        if state.ambient_active:
            return PROFILE_AMBIENT_NIGHT if self.is_night_period(now) else PROFILE_AMBIENT_EVENING
        return PROFILE_AUTO

    def get_global_mode(self, now: datetime | None = None) -> str:
        if self.is_holiday():
            return MODE_HOLIDAY
        if not self.is_somebody_home():
            return MODE_AWAY
        if self.global_daylight.snapshot.is_daylight:
            return MODE_DAYLIGHT
        if self.is_sun_below_horizon() and self.is_ambient_allowed_globally():
            return MODE_AMBIENT_NIGHT if self.is_night_period(now) else MODE_AMBIENT_EVENING
        return MODE_NORMAL

    def get_active_override_rooms(self) -> list[str]:
        return [rid for rid, st in self.states.items() if st.override_active]

    def get_locked_rooms(self) -> list[str]:
        return [rid for rid, st in self.states.items() if st.override_locked]

    def resolve_room_id(self, identifier: str) -> str | None:
        if identifier in self.rooms:
            return identifier
        lowered = identifier.strip().lower()
        for rid, room in self.rooms.items():
            if rid.lower() == lowered or room.name.strip().lower() == lowered:
                return rid
        return None

    # ------------------------------------------------------------------
    # Daylight evaluation
    # ------------------------------------------------------------------

    def _read_global_lux(self) -> float | None:
        values = [
            val
            for eid in self.global_config.lux_entities
            if (val := self._get_float_state(eid)) is not None
        ]
        if not values:
            return None
        return sum(values) / len(values)

    def _evaluate_all_daylight(self, now: datetime) -> None:
        sun_elev = self.get_sun_elevation()
        global_val = self._read_global_lux()
        self.global_daylight.evaluate(global_val, sun_elev, now)
        for room_id, tracker in self.room_daylight.items():
            lux_eid = self.rooms[room_id].lux_entity
            val = self._get_float_state(lux_eid) if lux_eid else None
            tracker.evaluate(val, sun_elev, now)

    # ------------------------------------------------------------------
    # Event & timer handlers
    # ------------------------------------------------------------------

    async def _async_tick(self, now: datetime) -> None:
        """Periodic check for daylight delays, override expiry, and ambient watchdog."""
        await self.async_evaluate_cycle(now)

    async def async_evaluate_cycle(self, now: datetime | None = None) -> None:
        """Run one full evaluation cycle (also callable directly from tests)."""
        ref = now or dt_util.utcnow()
        prev_daylight = self.global_daylight.snapshot.is_daylight
        prev_sun_below = self._previous_sun_below

        self._evaluate_all_daylight(ref)
        curr_daylight = self.global_daylight.snapshot.is_daylight
        curr_sun_below = self.is_sun_below_horizon()

        # Daylight disappeared -> reset manual-daylight flags & turn on occupied rooms
        if prev_daylight and not curr_daylight:
            await self._async_on_daylight_ended(ref)

        # Sunrise / sunset transitions
        if prev_sun_below is not None and prev_sun_below != curr_sun_below:
            if not curr_sun_below:
                await self._async_handle_sunrise(ref)
            else:
                await self._async_evaluate_all_ambient(ref)

        await self._async_check_timers(ref)

        # Ambient watchdog during dark hours
        if curr_sun_below:
            await self._async_evaluate_all_ambient(ref)

        self._previous_global_daylight = curr_daylight
        self._previous_sun_below = curr_sun_below
        self._notify()

    async def _async_handle_state_change(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        old_state: State | None = event.data.get("old_state")
        new_state: State | None = event.data.get("new_state")
        if new_state is None or new_state.state in _INVALID_STATES:
            return

        now = dt_util.utcnow()

        # Global triggers: sun, lux, home/guest/holiday
        if (
            entity_id == "sun.sun"
            or entity_id in self.global_config.lux_entities
            or entity_id
            in {
                self.global_config.home_entity,
                self.global_config.guest_entity,
                self.global_config.holiday_entity,
            }
        ):
            await self.async_evaluate_cycle(now)
            return

        # Room-specific triggers
        changed = False
        for room_id, room in self.rooms.items():
            if entity_id == room.lux_entity:
                self._evaluate_all_daylight(now)
                changed = True
            if entity_id in room.presence_entities:
                await self._async_handle_presence_change(room_id, now)
                changed = True
            if entity_id in room.light_entities:
                await self._async_handle_light_change(room_id, old_state, new_state, event, now)
                changed = True
            if entity_id in room.inhibit_entities:
                await self._async_evaluate_room_ambient(room_id, now)
                changed = True

        if changed:
            self._notify()

    async def _async_handle_presence_change(self, room_id: str, now: datetime) -> None:
        room = self.rooms[room_id]
        state = self.states[room_id]
        occupied = self.is_room_occupied(room_id)

        if occupied:
            state.daylight_manual_empty_since = None
            if state.override_active and not state.override_locked and state.empty_timer_expires_at is not None:
                if room.presence_debounce_seconds == 0:
                    state.empty_timer_expires_at = None
                    state.presence_detected_since = None
                elif state.presence_detected_since is None:
                    state.presence_detected_since = now
        else:
            state.presence_detected_since = None
            if state.override_active and not state.override_locked:
                empty_mins = (
                    room.override_empty_night_minutes
                    if self.is_sun_below_horizon()
                    else room.override_empty_day_minutes
                )
                if empty_mins == 0:
                    await self.async_clear_override(room_id, restore_lights=True)
                    return
                if state.empty_timer_expires_at is None:
                    state.empty_timer_expires_at = now + timedelta(minutes=empty_mins)
                    await self._async_save_state()

            if state.daylight_manual and state.daylight_manual_empty_since is None:
                state.daylight_manual_empty_since = now

            if self.is_sun_below_horizon():
                await self._async_evaluate_room_ambient(room_id, now)

    async def _async_handle_light_change(
        self,
        room_id: str,
        old_state: State | None,
        new_state: State,
        event: Event[EventStateChangedData],
        now: datetime,
    ) -> None:
        room = self.rooms[room_id]
        state = self.states[room_id]

        # Ignore changes triggered by this integration itself
        if state.last_integration_action_at is not None and (
            (now - state.last_integration_action_at).total_seconds() < INTEGRATION_ACTION_GRACE_SECONDS
        ):
            return

        # Light turned off
        if new_state.state == STATE_OFF:
            if not self.are_room_lights_on(room_id):
                if state.override_active and not state.override_locked and room.release_on_light_off:
                    await self.async_clear_override(room_id, restore_lights=False)
                    return
                if self.is_sun_below_horizon():
                    await self._async_evaluate_room_ambient(room_id, now)
            return

        # Light turned on or modified while on
        if new_state.state == STATE_ON:
            # Track manual turn-on during daylight saving
            if state.daylight_saving_enabled and self.is_room_daylight(room_id):
                was_manual = state.daylight_manual
                state.daylight_manual = True
                state.daylight_manual_empty_since = None
                if not was_manual:
                    await self._async_save_state()

            if not room.detect_manual_changes:
                return

            # Consider it a manual change if initiated by a user (UI/app/voice)
            # or an external physical dimmer/Hue change (no parent_id and already on or user_id set)
            ctx = event.context
            is_user_action = ctx.user_id is not None
            is_external_scene_change = (
                ctx.parent_id is None
                and old_state is not None
                and old_state.state == STATE_ON
                and (
                    old_state.attributes.get("brightness") != new_state.attributes.get("brightness")
                    or old_state.attributes.get("rgb_color") != new_state.attributes.get("rgb_color")
                    or old_state.attributes.get("color_temp_kelvin") != new_state.attributes.get("color_temp_kelvin")
                )
            )
            if is_user_action or is_external_scene_change:
                state.ambient_active = False
                state.active_ambient_scene = None
                if not state.override_active:
                    await self.async_set_override(room_id, reason="manual_light_change")

    async def _async_check_timers(self, now: datetime) -> None:
        for room_id, room in self.rooms.items():
            state = self.states[room_id]

            # Cancel empty timer if presence has stayed on past debounce
            if (
                state.override_active
                and not state.override_locked
                and state.empty_timer_expires_at is not None
                and state.presence_detected_since is not None
                and self.is_room_occupied(room_id)
                and (now - state.presence_detected_since).total_seconds() >= room.presence_debounce_seconds
            ):
                state.empty_timer_expires_at = None
                state.presence_detected_since = None
                await self._async_save_state()

            # Check override expiration (skip if locked)
            if state.override_active and not state.override_locked:
                max_expired = state.override_expires_at is not None and now >= state.override_expires_at
                empty_expired = (
                    state.empty_timer_expires_at is not None
                    and now >= state.empty_timer_expires_at
                    and not self.is_room_occupied(room_id)
                )
                if max_expired or empty_expired:
                    await self.async_clear_override(room_id, restore_lights=True)
                    continue

            # Check daylight manual empty timeout
            if (
                state.daylight_manual
                and state.daylight_manual_empty_since is not None
                and not self.is_room_occupied(room_id)
                and now - state.daylight_manual_empty_since
                >= timedelta(minutes=self.global_config.daylight_manual_empty_minutes)
            ):
                state.daylight_manual = False
                state.daylight_manual_empty_since = None
                await self._async_save_state()

    async def _async_on_daylight_ended(self, now: datetime) -> None:
        """Handle daylight transitioning from on -> off."""
        for room_id, room in self.rooms.items():
            state = self.states[room_id]
            state.daylight_manual = False
            state.daylight_manual_empty_since = None

            if (
                not state.daylight_saving_enabled
                or state.override_active
                or self.is_room_inhibited(room_id)
                or self.is_holiday()
                or not self.is_somebody_home()
            ):
                continue

            if self.is_room_occupied(room_id) and not self.are_room_lights_on(room_id):
                state.last_integration_action_at = now
                if room.daylight_end_script:
                    await self._async_safe_call("script", "turn_on", {"entity_id": room.daylight_end_script})
                elif room.light_entities:
                    await self._async_safe_call("light", "turn_on", {"entity_id": room.light_entities})

        await self._async_save_state()

    async def _async_handle_sunrise(self, now: datetime) -> None:
        """Turn off dedicated ambient lights at sunrise in empty rooms."""
        for room_id in self.rooms:
            await self._async_turn_off_room_ambient(room_id, now, force_sunrise=True)

    # ------------------------------------------------------------------
    # Public control methods (services, switches, buttons)
    # ------------------------------------------------------------------

    async def async_set_override(
        self,
        room_id: str,
        *,
        duration_minutes: int | None = None,
        locked: bool = False,
        reason: str = "manual",
    ) -> None:
        """Activate manual override for a room and pause automatic lighting."""
        room = self.rooms[room_id]
        state = self.states[room_id]
        now = dt_util.utcnow()

        state.override_active = True
        state.override_locked = locked
        state.override_reason = reason
        state.override_started_at = now
        state.ambient_active = False
        state.active_ambient_scene = None

        if locked:
            state.override_expires_at = None
            state.empty_timer_expires_at = None
        else:
            max_mins = duration_minutes if duration_minutes is not None else room.override_max_minutes
            state.override_expires_at = now + timedelta(minutes=max(1, max_mins))
            if room.presence_entities and not self.is_room_occupied(room_id):
                empty_mins = (
                    room.override_empty_night_minutes
                    if self.is_sun_below_horizon()
                    else room.override_empty_day_minutes
                )
                state.empty_timer_expires_at = (
                    now + timedelta(minutes=empty_mins) if empty_mins > 0 else None
                )
            else:
                state.empty_timer_expires_at = None

        state.last_integration_action_at = now
        await self._async_pause_automation(room)
        await self._async_save_state()
        self._notify()

    async def async_clear_override(self, room_id: str, *, restore_lights: bool = True) -> None:
        """Clear override for a room and restore automatic lighting."""
        room = self.rooms[room_id]
        state = self.states[room_id]
        now = dt_util.utcnow()

        state.override_active = False
        state.override_locked = False
        state.override_reason = None
        state.override_started_at = None
        state.override_expires_at = None
        state.empty_timer_expires_at = None
        state.presence_detected_since = None
        state.last_integration_action_at = now

        await self._async_resume_automation(room)

        if restore_lights and (not room.presence_entities or not self.is_room_occupied(room_id)):
            if self.is_sun_below_horizon() and self._can_apply_ambient(room_id):
                await self._async_apply_room_ambient(room_id, now)
            elif not self.is_sun_below_horizon() and room.light_entities and self.are_room_lights_on(room_id):
                await self._async_safe_call("light", "turn_off", {"entity_id": room.light_entities})

        await self._async_save_state()
        self._notify()

    async def async_set_room_lock(self, room_id: str, locked: bool) -> None:
        """Toggle permanent override lock for a room."""
        if locked:
            await self.async_set_override(room_id, locked=True, reason="locked")
        else:
            await self.async_clear_override(room_id, restore_lights=True)

    async def async_set_global_ambient(self, enabled: bool) -> None:
        """Enable or disable ambient lighting globally."""
        self.global_ambient_enabled = enabled
        now = dt_util.utcnow()
        await self._async_evaluate_all_ambient(now)
        await self._async_save_state()
        self._notify()

    async def async_set_room_ambient(self, room_id: str, enabled: bool) -> None:
        """Enable or disable ambient lighting for a specific room."""
        self.states[room_id].ambient_enabled = enabled
        now = dt_util.utcnow()
        await self._async_evaluate_room_ambient(room_id, now)
        await self._async_save_state()
        self._notify()

    async def async_set_daylight_on_threshold(self, value: float) -> None:
        """Update and persist the active global daylight ON threshold."""
        self._apply_daylight_on_threshold(float(value))
        await self.async_evaluate_cycle(dt_util.utcnow())
        await self._async_save_state()
        self._notify()

    async def async_set_room_daylight_saving(self, room_id: str, enabled: bool) -> None:
        """Enable or disable daylight saving for a specific room."""
        self.states[room_id].daylight_saving_enabled = enabled
        await self._async_save_state()
        self._notify()

    async def async_set_daylight_manual(self, room_id: str, *, active: bool = True) -> None:
        """Set or clear the manual daytime lighting flag for a room."""
        state = self.states[room_id]
        state.daylight_manual = active
        if active:
            state.daylight_manual_empty_since = None if self.is_room_occupied(room_id) else dt_util.utcnow()
        else:
            state.daylight_manual_empty_since = None
        await self._async_save_state()
        self._notify()

    # ------------------------------------------------------------------
    # Automation & Adaptive Lighting helpers
    # ------------------------------------------------------------------

    async def _async_pause_automation(self, room: RoomConfig) -> None:
        if room.presence_automation:
            await self._async_safe_call(
                "automation",
                "turn_off",
                {"entity_id": room.presence_automation, "stop_actions": True},
            )
        if room.adaptive_lighting_switches and self.hass.services.has_service(
            "adaptive_lighting", "set_manual_control"
        ):
            await self._async_safe_call(
                "adaptive_lighting",
                "set_manual_control",
                {"entity_id": room.adaptive_lighting_switches, "manual_control": True},
            )

    async def _async_resume_automation(self, room: RoomConfig) -> None:
        if room.presence_automation:
            await self._async_safe_call(
                "automation",
                "turn_on",
                {"entity_id": room.presence_automation},
            )
        if room.adaptive_lighting_switches:
            if self.hass.services.has_service("adaptive_lighting", "set_manual_control"):
                await self._async_safe_call(
                    "adaptive_lighting",
                    "set_manual_control",
                    {"entity_id": room.adaptive_lighting_switches, "manual_control": False},
                )
            await self._async_safe_call(
                "switch",
                "turn_on",
                {"entity_id": room.adaptive_lighting_switches},
            )

    # ------------------------------------------------------------------
    # Ambient lighting helpers
    # ------------------------------------------------------------------

    def _can_apply_ambient(self, room_id: str) -> bool:
        room = self.rooms[room_id]
        state = self.states[room_id]
        if not (self.is_ambient_allowed_globally() and state.ambient_enabled):
            return False
        if state.override_active or self.is_room_inhibited(room_id):
            return False
        if not (room.ambient_scene_evening or room.ambient_scene_night):
            return False
        return not (room.presence_entities and self.is_room_occupied(room_id))

    async def _async_evaluate_all_ambient(self, now: datetime) -> None:
        for room_id in self.rooms:
            await self._async_evaluate_room_ambient(room_id, now)

    async def _async_evaluate_room_ambient(self, room_id: str, now: datetime) -> None:
        state = self.states[room_id]
        if state.override_active or self.is_room_inhibited(room_id):
            return

        if self.is_sun_below_horizon() and self._can_apply_ambient(room_id):
            target_scene = self._select_ambient_scene(room_id, now)
            if target_scene and (
                (not self.are_room_lights_on(room_id) and not state.ambient_active)
                or (state.ambient_active and state.active_ambient_scene != target_scene)
            ):
                await self._async_apply_room_ambient(room_id, now)
        elif self.is_sun_below_horizon() and state.ambient_active:
            # Ambient was disabled or house went away/holiday during night
            await self._async_turn_off_room_ambient(room_id, now, force_sunrise=False)

    def _select_ambient_scene(self, room_id: str, now: datetime) -> str | None:
        room = self.rooms[room_id]
        if self.is_night_period(now):
            return room.ambient_scene_night or room.ambient_scene_evening
        return room.ambient_scene_evening or room.ambient_scene_night

    async def _async_apply_room_ambient(self, room_id: str, now: datetime) -> None:
        room = self.rooms[room_id]
        state = self.states[room_id]
        scene = self._select_ambient_scene(room_id, now)
        if not scene:
            return

        state.last_integration_action_at = now
        if room.adaptive_lighting_switches:
            if self.hass.services.has_service("adaptive_lighting", "set_manual_control"):
                await self._async_safe_call(
                    "adaptive_lighting",
                    "set_manual_control",
                    {"entity_id": room.adaptive_lighting_switches, "manual_control": True},
                )
            if room.disable_al_for_ambient:
                await self._async_safe_call(
                    "switch",
                    "turn_off",
                    {"entity_id": room.adaptive_lighting_switches},
                )

        await self._async_safe_call("scene", "turn_on", {"entity_id": scene, "transition": 1})
        if room.reassert_ambient_scene:
            if REASSERT_DELAY_SECONDS > 0:
                await asyncio.sleep(REASSERT_DELAY_SECONDS)
            state.last_integration_action_at = dt_util.utcnow()
            await self._async_safe_call("scene", "turn_on", {"entity_id": scene, "transition": 1})

        state.ambient_active = True
        state.active_ambient_scene = scene

    async def _async_turn_off_room_ambient(
        self, room_id: str, now: datetime, *, force_sunrise: bool
    ) -> None:
        room = self.rooms[room_id]
        state = self.states[room_id]
        if state.override_active or self.is_room_inhibited(room_id):
            return
        if room.presence_entities and self.is_room_occupied(room_id):
            return
        if not force_sunrise and not state.ambient_active:
            return

        if room.ambient_lights:
            state.last_integration_action_at = now
            await self._async_safe_call(
                "light",
                "turn_off",
                {"entity_id": room.ambient_lights, "transition": 2},
            )
        state.ambient_active = False
        state.active_ambient_scene = None

    async def _async_safe_call(self, domain: str, service: str, data: dict[str, Any]) -> None:
        if not self.hass.services.has_service(domain, service):
            _LOGGER.debug("Service %s.%s not available, skipping", domain, service)
            return
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True)
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Error calling %s.%s with %s", domain, service, data)
