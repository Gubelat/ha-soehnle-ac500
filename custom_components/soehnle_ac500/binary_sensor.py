"""Connection state."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import AC500ConfigEntry
from .entity_base import AC500Entity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AC500ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the connection sensor."""
    async_add_entities([AC500Connectivity(entry.runtime_data, "connectivity")])


class AC500Connectivity(AC500Entity, BinarySensorEntity):
    """Whether a Bluetooth session is open right now."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self) -> bool:
        """Always available, so that a lost link is visible."""
        return True

    @property
    def is_on(self) -> bool:
        """Return whether a session is open."""
        return self.coordinator.client.connected

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Return why there is no session."""
        return {"problem": self.coordinator.client.problem}
