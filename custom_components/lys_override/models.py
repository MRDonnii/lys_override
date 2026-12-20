"""Data models for Lys- & Scene-Override."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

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
)


def _as_list(val: Any) -> list[str]:
    if not val:
        return []
    if isinstance(val, str):
        return [val] if val.strip() else []
    return [str(item) for item in val if str(item).strip()]


def _as_opt_str(val: Any) -> str | None:
    if val is None:
        return None
    text = str(val).strip()
    return text or None


def _as_opt_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    return float(val)


@dataclass(slots=True)
class GlobalConfig:
    """Global daylight, presence and ambient settings."""

    lux_entities: list[str] = field(default_factory=list)
    daylight_on_threshold: float = DEFAULT_DAYLIGHT_ON_THRESHOLD
    daylight_off_threshold: float = DEFAULT_DAYLIGHT_OFF_THRESHOLD
    daylight_delay_minutes: int = DEFAULT_DAYLIGHT_DELAY_MINUTES
    daylight_off_delay_minutes: int = DEFAULT_DAYLIGHT_OFF_DELAY_MINUTES
    sun_elevation_min: float = DEFAULT_SUN_ELEVATION_MIN
    sun_elevation_fallback: float = DEFAULT_SUN_ELEVATION_FALLBACK
    home_entity: str | None = DEFAULT_HOME_ENTITY
    guest_entity: str | None = None
    holiday_entity: str | None = None
    holiday_state: str = DEFAULT_HOLIDAY_STATE
    night_start_hour: int = DEFAULT_NIGHT_START_HOUR
    night_end_hour: int = DEFAULT_NIGHT_END_HOUR
    daylight_manual_empty_minutes: int = DEFAULT_DAYLIGHT_MANUAL_EMPTY_MINUTES

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GlobalConfig:
        on_thr = float(data.get(CONF_DAYLIGHT_ON_THRESHOLD, DEFAULT_DAYLIGHT_ON_THRESHOLD))
        off_thr = float(data.get(CONF_DAYLIGHT_OFF_THRESHOLD, DEFAULT_DAYLIGHT_OFF_THRESHOLD))
        if off_thr > on_thr:
            off_thr = on_thr
        return cls(
            lux_entities=_as_list(data.get(CONF_LUX_ENTITIES)),
            daylight_on_threshold=on_thr,
            daylight_off_threshold=off_thr,
            daylight_delay_minutes=max(0, int(data.get(CONF_DAYLIGHT_DELAY_MINUTES, DEFAULT_DAYLIGHT_DELAY_MINUTES))),
            daylight_off_delay_minutes=max(
                0, int(data.get(CONF_DAYLIGHT_OFF_DELAY_MINUTES, DEFAULT_DAYLIGHT_OFF_DELAY_MINUTES))
            ),
            sun_elevation_min=float(data.get(CONF_SUN_ELEVATION_MIN, DEFAULT_SUN_ELEVATION_MIN)),
            sun_elevation_fallback=float(data.get(CONF_SUN_ELEVATION_FALLBACK, DEFAULT_SUN_ELEVATION_FALLBACK)),
            home_entity=_as_opt_str(data.get(CONF_HOME_ENTITY, DEFAULT_HOME_ENTITY)),
            guest_entity=_as_opt_str(data.get(CONF_GUEST_ENTITY)),
            holiday_entity=_as_opt_str(data.get(CONF_HOLIDAY_ENTITY)),
            holiday_state=str(data.get(CONF_HOLIDAY_STATE, DEFAULT_HOLIDAY_STATE)).strip() or DEFAULT_HOLIDAY_STATE,
            night_start_hour=int(data.get(CONF_NIGHT_START_HOUR, DEFAULT_NIGHT_START_HOUR)) % 24,
            night_end_hour=int(data.get(CONF_NIGHT_END_HOUR, DEFAULT_NIGHT_END_HOUR)) % 24,
            daylight_manual_empty_minutes=max(
                1, int(data.get(CONF_DAYLIGHT_MANUAL_EMPTY_MINUTES, DEFAULT_DAYLIGHT_MANUAL_EMPTY_MINUTES))
            ),
        )


@dataclass(slots=True)
class RoomConfig:
    """Configuration for a single managed room."""

    room_id: str
    name: str
    light_entities: list[str] = field(default_factory=list)
    presence_entities: list[str] = field(default_factory=list)
    lux_entity: str | None = None
    lux_on_threshold: float | None = None
    lux_off_threshold: float | None = None
    adaptive_lighting_switches: list[str] = field(default_factory=list)
    presence_automation: str | None = None
    daylight_end_script: str | None = None
    inhibit_entities: list[str] = field(default_factory=list)
    ambient_lights: list[str] = field(default_factory=list)
    ambient_scene_evening: str | None = None
    ambient_scene_night: str | None = None
    disable_al_for_ambient: bool = DEFAULT_DISABLE_AL_FOR_AMBIENT
    reassert_ambient_scene: bool = DEFAULT_REASSERT_AMBIENT_SCENE
    override_max_minutes: int = DEFAULT_OVERRIDE_MAX_MINUTES
    override_empty_day_minutes: int = DEFAULT_OVERRIDE_EMPTY_DAY_MINUTES
    override_empty_night_minutes: int = DEFAULT_OVERRIDE_EMPTY_NIGHT_MINUTES
    presence_debounce_seconds: int = DEFAULT_PRESENCE_DEBOUNCE_SECONDS
    release_on_light_off: bool = DEFAULT_RELEASE_ON_LIGHT_OFF
    detect_manual_changes: bool = DEFAULT_DETECT_MANUAL_CHANGES
    daylight_saving: bool = DEFAULT_DAYLIGHT_SAVING

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RoomConfig:
        on_thr = _as_opt_float(data.get(CONF_ROOM_LUX_ON_THRESHOLD))
        off_thr = _as_opt_float(data.get(CONF_ROOM_LUX_OFF_THRESHOLD))
        if on_thr is not None and off_thr is not None and off_thr > on_thr:
            off_thr = on_thr
        return cls(
            room_id=str(data[CONF_ROOM_ID]),
            name=str(data[CONF_ROOM_NAME]),
            light_entities=_as_list(data.get(CONF_LIGHT_ENTITIES)),
            presence_entities=_as_list(data.get(CONF_PRESENCE_ENTITIES)),
            lux_entity=_as_opt_str(data.get(CONF_ROOM_LUX_ENTITY)),
            lux_on_threshold=on_thr,
            lux_off_threshold=off_thr,
            adaptive_lighting_switches=_as_list(data.get(CONF_ADAPTIVE_LIGHTING_SWITCHES)),
            presence_automation=_as_opt_str(data.get(CONF_PRESENCE_AUTOMATION)),
            daylight_end_script=_as_opt_str(data.get(CONF_DAYLIGHT_END_SCRIPT)),
            inhibit_entities=_as_list(data.get(CONF_INHIBIT_ENTITIES)),
            ambient_lights=_as_list(data.get(CONF_AMBIENT_LIGHTS)),
            ambient_scene_evening=_as_opt_str(data.get(CONF_AMBIENT_SCENE_EVENING)),
            ambient_scene_night=_as_opt_str(data.get(CONF_AMBIENT_SCENE_NIGHT)),
            disable_al_for_ambient=bool(data.get(CONF_DISABLE_AL_FOR_AMBIENT, DEFAULT_DISABLE_AL_FOR_AMBIENT)),
            reassert_ambient_scene=bool(data.get(CONF_REASSERT_AMBIENT_SCENE, DEFAULT_REASSERT_AMBIENT_SCENE)),
            override_max_minutes=max(1, int(data.get(CONF_OVERRIDE_MAX_MINUTES, DEFAULT_OVERRIDE_MAX_MINUTES))),
            override_empty_day_minutes=max(
                0, int(data.get(CONF_OVERRIDE_EMPTY_DAY_MINUTES, DEFAULT_OVERRIDE_EMPTY_DAY_MINUTES))
            ),
            override_empty_night_minutes=max(
                0, int(data.get(CONF_OVERRIDE_EMPTY_NIGHT_MINUTES, DEFAULT_OVERRIDE_EMPTY_NIGHT_MINUTES))
            ),
            presence_debounce_seconds=max(
                0, int(data.get(CONF_PRESENCE_DEBOUNCE_SECONDS, DEFAULT_PRESENCE_DEBOUNCE_SECONDS))
            ),
            release_on_light_off=bool(data.get(CONF_RELEASE_ON_LIGHT_OFF, DEFAULT_RELEASE_ON_LIGHT_OFF)),
            detect_manual_changes=bool(data.get(CONF_DETECT_MANUAL_CHANGES, DEFAULT_DETECT_MANUAL_CHANGES)),
            daylight_saving=bool(data.get(CONF_DAYLIGHT_SAVING, DEFAULT_DAYLIGHT_SAVING)),
        )


@dataclass(slots=True)
class RoomRuntimeState:
    """Mutable runtime state for a managed room."""

    override_active: bool = False
    override_locked: bool = False
    override_reason: str | None = None
    override_started_at: datetime | None = None
    override_expires_at: datetime | None = None
    empty_timer_expires_at: datetime | None = None
    presence_detected_since: datetime | None = None
    ambient_enabled: bool = True
    ambient_active: bool = False
    active_ambient_scene: str | None = None
    daylight_saving_enabled: bool = DEFAULT_DAYLIGHT_SAVING
    daylight_manual: bool = False
    daylight_manual_empty_since: datetime | None = None
    last_integration_action_at: datetime | None = None

    def to_storage(self) -> dict[str, Any]:
        return {
            "override_active": self.override_active,
            "override_locked": self.override_locked,
            "override_reason": self.override_reason,
            "override_started_at": self.override_started_at.isoformat() if self.override_started_at else None,
            "override_expires_at": self.override_expires_at.isoformat() if self.override_expires_at else None,
            "empty_timer_expires_at": (
                self.empty_timer_expires_at.isoformat() if self.empty_timer_expires_at else None
            ),
            "ambient_enabled": self.ambient_enabled,
            "ambient_active": self.ambient_active,
            "daylight_saving_enabled": self.daylight_saving_enabled,
            "daylight_manual": self.daylight_manual,
        }

    def restore_from_storage(self, data: dict[str, Any]) -> None:
        self.override_active = bool(data.get("override_active", False))
        self.override_locked = bool(data.get("override_locked", False))
        self.override_reason = data.get("override_reason")
        self.override_started_at = _parse_dt(data.get("override_started_at"))
        self.override_expires_at = _parse_dt(data.get("override_expires_at"))
        self.empty_timer_expires_at = _parse_dt(data.get("empty_timer_expires_at"))
        self.ambient_enabled = bool(data.get("ambient_enabled", True))
        self.ambient_active = bool(data.get("ambient_active", False))
        if "daylight_saving_enabled" in data:
            self.daylight_saving_enabled = bool(data["daylight_saving_enabled"])
        self.daylight_manual = bool(data.get("daylight_manual", False))


def _parse_dt(val: Any) -> datetime | None:
    if not val:
        return None
    try:
        return datetime.fromisoformat(str(val))
    except ValueError:
        return None
