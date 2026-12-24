"""Pairing button."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    """Set up the pairing button."""
    async_add_entities([AC500PairButton(entry.runtime_data, "pair")])


class AC500PairButton(AC500Entity, ButtonEntity):
    """Runs the app's one-time handshake, confirmed on the purifier."""

    _attr_entity_category = EntityCategory.CONFIG

    @property
    def available(self) -> bool:
        """Always available: it is meant for a purifier that won't cooperate."""
        return True

    async def async_press(self) -> None:
        """Pair."""
        await self.coordinator.client.pair()
