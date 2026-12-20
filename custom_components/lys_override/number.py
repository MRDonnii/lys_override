"""Number platform for Lys- & Scene-Override."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import LysOverrideCoordinator
from .entity import LysOverrideGlobalEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LysOverrideCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([GlobalDaylightThresholdNumber(coordinator)])


class GlobalDaylightThresholdNumber(LysOverrideGlobalEntity, NumberEntity):
    """Global daylight activation threshold (W/m²)."""

    _attr_icon = "mdi:white-balance-sunny"
    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = 5.0
    _attr_native_max_value = 150.0
    _attr_native_step = 5.0
    _attr_native_unit_of_measurement = "W/m²"

    def __init__(self, coordinator: LysOverrideCoordinator) -> None:
        super().__init__(coordinator, "dagslys_graense", "number")
        self._attr_unique_id = f"{coordinator.entry.entry_id}_dagslys_graense"

    @property
    def native_value(self) -> float:
        return self.coordinator.daylight_on_threshold

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_daylight_on_threshold(value)
