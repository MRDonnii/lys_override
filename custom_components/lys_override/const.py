"""Constants for Lys- & Scene-Override."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "lys_override"
NAME = "Lys- & Scene-Override"

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.BUTTON,
    Platform.NUMBER,
]

SIGNAL_UPDATE = f"{DOMAIN}_update"
STORAGE_KEY = f"{DOMAIN}.state"
STORAGE_VERSION = 1

# Service names
SERVICE_SET_OVERRIDE = "set_override"
SERVICE_CLEAR_OVERRIDE = "clear_override"
SERVICE_SET_DAYLIGHT_MANUAL = "set_daylight_manual"

# Global config keys
CONF_LUX_ENTITIES = "lux_entities"
CONF_DAYLIGHT_ON_THRESHOLD = "daylight_on_threshold"
CONF_DAYLIGHT_OFF_THRESHOLD = "daylight_off_threshold"
CONF_DAYLIGHT_DELAY_MINUTES = "daylight_delay_minutes"
CONF_DAYLIGHT_OFF_DELAY_MINUTES = "daylight_off_delay_minutes"
CONF_SUN_ELEVATION_MIN = "sun_elevation_min"
CONF_SUN_ELEVATION_FALLBACK = "sun_elevation_fallback"
CONF_HOME_ENTITY = "home_entity"
CONF_GUEST_ENTITY = "guest_entity"
CONF_HOLIDAY_ENTITY = "holiday_entity"
CONF_HOLIDAY_STATE = "holiday_state"
CONF_NIGHT_START_HOUR = "night_start_hour"
CONF_NIGHT_END_HOUR = "night_end_hour"
CONF_DAYLIGHT_MANUAL_EMPTY_MINUTES = "daylight_manual_empty_minutes"
CONF_ROOMS = "rooms"

# Room config keys
CONF_ROOM_ID = "room_id"
CONF_ROOM_NAME = "name"
CONF_LIGHT_ENTITIES = "light_entities"
CONF_PRESENCE_ENTITIES = "presence_entities"
CONF_ROOM_LUX_ENTITY = "lux_entity"
CONF_ROOM_LUX_ON_THRESHOLD = "lux_on_threshold"
CONF_ROOM_LUX_OFF_THRESHOLD = "lux_off_threshold"
CONF_ADAPTIVE_LIGHTING_SWITCHES = "adaptive_lighting_switches"
CONF_PRESENCE_AUTOMATION = "presence_automation"
CONF_DAYLIGHT_END_SCRIPT = "daylight_end_script"
CONF_INHIBIT_ENTITIES = "inhibit_entities"
CONF_AMBIENT_LIGHTS = "ambient_lights"
CONF_AMBIENT_SCENE_EVENING = "ambient_scene_evening"
CONF_AMBIENT_SCENE_NIGHT = "ambient_scene_night"
CONF_DISABLE_AL_FOR_AMBIENT = "disable_al_for_ambient"
CONF_REASSERT_AMBIENT_SCENE = "reassert_ambient_scene"
CONF_OVERRIDE_MAX_MINUTES = "override_max_minutes"
CONF_OVERRIDE_EMPTY_DAY_MINUTES = "override_empty_day_minutes"
CONF_OVERRIDE_EMPTY_NIGHT_MINUTES = "override_empty_night_minutes"
CONF_PRESENCE_DEBOUNCE_SECONDS = "presence_debounce_seconds"
CONF_RELEASE_ON_LIGHT_OFF = "release_on_light_off"
CONF_DETECT_MANUAL_CHANGES = "detect_manual_changes"
CONF_DAYLIGHT_SAVING = "daylight_saving"

# Defaults
DEFAULT_DAYLIGHT_ON_THRESHOLD = 35.0
DEFAULT_DAYLIGHT_OFF_THRESHOLD = 20.0
DEFAULT_DAYLIGHT_DELAY_MINUTES = 10
DEFAULT_DAYLIGHT_OFF_DELAY_MINUTES = 2
DEFAULT_SUN_ELEVATION_MIN = 3.0
DEFAULT_SUN_ELEVATION_FALLBACK = 10.0
DEFAULT_HOME_ENTITY = "zone.home"
DEFAULT_HOLIDAY_STATE = "on"
DEFAULT_NIGHT_START_HOUR = 23
DEFAULT_NIGHT_END_HOUR = 6
DEFAULT_DAYLIGHT_MANUAL_EMPTY_MINUTES = 40

DEFAULT_OVERRIDE_MAX_MINUTES = 120
DEFAULT_OVERRIDE_EMPTY_DAY_MINUTES = 60
DEFAULT_OVERRIDE_EMPTY_NIGHT_MINUTES = 10
DEFAULT_PRESENCE_DEBOUNCE_SECONDS = 20
DEFAULT_RELEASE_ON_LIGHT_OFF = False
DEFAULT_DETECT_MANUAL_CHANGES = True
DEFAULT_DAYLIGHT_SAVING = True
DEFAULT_DISABLE_AL_FOR_AMBIENT = True
DEFAULT_REASSERT_AMBIENT_SCENE = True

# Light profiles (states for room active profile sensor)
PROFILE_AUTO = "auto"
PROFILE_OVERRIDE = "override"
PROFILE_LOCKED = "locked"
PROFILE_DAYLIGHT_PAUSED = "daylight_paused"
PROFILE_DAYLIGHT_MANUAL = "daylight_manual"
PROFILE_AMBIENT_EVENING = "ambient_evening"
PROFILE_AMBIENT_NIGHT = "ambient_night"
PROFILE_INHIBITED = "inhibited"
PROFILE_AWAY = "away"

# Global modes
MODE_DAYLIGHT = "daylight"
MODE_NORMAL = "normal"
MODE_AMBIENT_EVENING = "ambient_evening"
MODE_AMBIENT_NIGHT = "ambient_night"
MODE_AWAY = "away"
MODE_HOLIDAY = "holiday"

# Timing constants (monkeypatchable in tests)
REASSERT_DELAY_SECONDS = 1.0
INTEGRATION_ACTION_GRACE_SECONDS = 3.0
TICK_INTERVAL_SECONDS = 30
