"""Sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfDensity,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import AC500ConfigEntry, AC500Coordinator
from .entity_base import AC500Entity
from .protocol import AC500Status

QUALITY = (
    (12.0, "good"),
    (35.4, "moderate"),
    (55.4, "unhealthy_sensitive"),
    (150.4, "unhealthy"),
    (250.4, "very_unhealthy"),
)


def _quality(status: AC500Status) -> str:
    return next((n for limit, n in QUALITY if status.pm25 <= limit), "hazardous")


@dataclass(frozen=True, kw_only=True)
class AC500SensorDescription(SensorEntityDescription):
    """Describes a sensor."""

    value: Callable[[AC500Status], float | int | str | None]


SENSORS = (
    AC500SensorDescription(
        key="pm25",
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        suggested_display_precision=1,
        value=lambda s: s.pm25,
    ),
    AC500SensorDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value=lambda s: s.temperature,
    ),
    AC500SensorDescription(
        key="air_quality",
        device_class=SensorDeviceClass.ENUM,
        options=[*(name for _, name in QUALITY), "hazardous"],
        value=_quality,
    ),
    AC500SensorDescription(
        key="filter_used_hours",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.HOURS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda s: s.filter_used_hours,
    ),
    AC500SensorDescription(
        key="filter_remaining_hours",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.HOURS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda s: s.filter_remaining_hours,
    ),
    AC500SensorDescription(
        key="filter_pct_used",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=1,
        value=lambda s: s.filter_used_percent,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AC500ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            *(AC500Sensor(coordinator, d) for d in SENSORS),
            AC500SessionSensor(coordinator, "last_session"),
        ]
    )


class AC500Sensor(AC500Entity, SensorEntity):
    """A value from the status."""

    entity_description: AC500SensorDescription

    def __init__(
        self, coordinator: AC500Coordinator, description: AC500SensorDescription
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | int | str | None:
        """Return the value."""
        return self.entity_description.value(self.status) if self.status else None


class AC500SessionSensor(AC500Entity, SensorEntity):
    """How long the previous session lasted: shows whether the link holds."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        """Always available."""
        return True

    @property
    def native_value(self) -> int | None:
        """Return the duration."""
        return self.coordinator.client.last_session_seconds
