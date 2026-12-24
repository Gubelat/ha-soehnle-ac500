"""Base entity."""

from __future__ import annotations

from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AC500Coordinator
from .protocol import AC500Status


class AC500Entity(CoordinatorEntity[AC500Coordinator]):
    """Base for all AC500 entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: AC500Coordinator, key: str) -> None:
        """Initialize; unique IDs match those of versions up to 0.0.5."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            connections={(CONNECTION_BLUETOOTH, entry.data[CONF_ADDRESS].upper())},
            name=entry.data.get(CONF_NAME, entry.title),
            manufacturer="Soehnle",
            model="Airfresh Clean Connect 500",
        )

    @property
    def status(self) -> AC500Status | None:
        """Return the last status."""
        return self.coordinator.data

    @property
    def available(self) -> bool:
        """Stay available through short interruptions."""
        return self.coordinator.client.available
