"""Coordinator: passes pushed states from the Bluetooth client to entities."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .ble_client import AC500Client
from .protocol import AC500Status

_LOGGER = logging.getLogger(__name__)

type AC500ConfigEntry = ConfigEntry[AC500Coordinator]


class AC500Coordinator(DataUpdateCoordinator[AC500Status | None]):
    """Push coordinator for one purifier."""

    config_entry: AC500ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: AC500ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=entry.title)
        self.client = AC500Client(
            hass, entry.data[CONF_ADDRESS].strip().upper(), self._push
        )

    @callback
    def _push(self) -> None:
        self.data = self.client.status
        self.async_update_listeners()
