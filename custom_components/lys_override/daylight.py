"""Daylight calculation with value and time hysteresis."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(slots=True)
class DaylightSnapshot:
    """Snapshot of the evaluated daylight state."""

    is_daylight: bool
    source: str
    sensor_value: float | None
    sun_elevation: float | None
    threshold_on: float
    threshold_off: float
    pending_target: bool | None = None
    pending_since: datetime | None = None


class DaylightHysteresis:
    """Computes daylight state from lux/irradiance and sun elevation with hysteresis.

    Prevents lights from flickering in overcast/changeable weather by applying:
    - Value hysteresis (separate ON and OFF thresholds)
    - Time hysteresis (required sustained duration before switching state)
    - Sun elevation floor (never daylight below minimum sun elevation)
    - Sun elevation fallback when lux/irradiance sensors are missing or unavailable
    """

    def __init__(
        self,
        on_threshold: float,
        off_threshold: float,
        on_delay_minutes: int,
        off_delay_minutes: int,
        sun_elevation_min: float,
        sun_elevation_fallback: float,
    ) -> None:
        self.on_threshold = on_threshold
        self.off_threshold = min(off_threshold, on_threshold)
        self.on_delay = timedelta(minutes=max(0, on_delay_minutes))
        self.off_delay = timedelta(minutes=max(0, off_delay_minutes))
        self.sun_elevation_min = sun_elevation_min
        self.sun_elevation_fallback = sun_elevation_fallback

        self._initialized = False
        self._is_daylight = False
        self._pending_target: bool | None = None
        self._pending_since: datetime | None = None
        self._last_snapshot = DaylightSnapshot(
            is_daylight=False,
            source="uninitialized",
            sensor_value=None,
            sun_elevation=None,
            threshold_on=self.on_threshold,
            threshold_off=self.off_threshold,
        )

    @property
    def snapshot(self) -> DaylightSnapshot:
        return self._last_snapshot

    def evaluate(
        self,
        sensor_value: float | None,
        sun_elevation: float | None,
        now: datetime,
    ) -> DaylightSnapshot:
        """Evaluate new inputs and return updated snapshot."""
        raw_target, source = self._compute_raw(sensor_value, sun_elevation)

        if not self._initialized:
            self._initialized = True
            self._is_daylight = raw_target
            self._pending_target = None
            self._pending_since = None
        elif raw_target == self._is_daylight:
            # Stable — cancel any pending transition
            self._pending_target = None
            self._pending_since = None
        else:
            required_delay = self.on_delay if raw_target else self.off_delay
            # Sun dipping below minimum elevation is a hard boundary — switch immediately
            if (
                not raw_target
                and sun_elevation is not None
                and sun_elevation < self.sun_elevation_min
            ):
                required_delay = timedelta(0)

            if required_delay <= timedelta(0):
                self._is_daylight = raw_target
                self._pending_target = None
                self._pending_since = None
            else:
                if self._pending_target != raw_target or self._pending_since is None:
                    self._pending_target = raw_target
                    self._pending_since = now
                elif now - self._pending_since >= required_delay:
                    self._is_daylight = raw_target
                    self._pending_target = None
                    self._pending_since = None

        self._last_snapshot = DaylightSnapshot(
            is_daylight=self._is_daylight,
            source=source,
            sensor_value=sensor_value,
            sun_elevation=sun_elevation,
            threshold_on=self.on_threshold,
            threshold_off=self.off_threshold,
            pending_target=self._pending_target,
            pending_since=self._pending_since,
        )
        return self._last_snapshot

    def _compute_raw(
        self,
        sensor_value: float | None,
        sun_elevation: float | None,
    ) -> tuple[bool, str]:
        if sun_elevation is not None and sun_elevation < self.sun_elevation_min:
            return False, "sun_below_min"

        if sensor_value is not None:
            if self._is_daylight:
                # Stay in daylight until value drops at or below off_threshold
                return sensor_value > self.off_threshold, "sensor"
            return sensor_value >= self.on_threshold, "sensor"

        # Fallback to sun elevation when no numeric sensor reading is available
        if sun_elevation is None:
            return False, "unavailable"

        fallback_off = max(self.sun_elevation_min, self.sun_elevation_fallback - 2.0)
        if self._is_daylight:
            return sun_elevation > fallback_off, "sun_fallback"
        return sun_elevation >= self.sun_elevation_fallback, "sun_fallback"
