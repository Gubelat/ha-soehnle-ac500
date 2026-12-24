"""Off timer."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import protocol
from .coordinator import AC500ConfigEntry
from .entity_base import AC500Entity

OPTIONS = {"off": 0, "2h": 2, "4h": 4, "8h": 8}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AC500ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the timer."""
    async_add_entities([AC500Timer(entry.runtime_data, "timer")])


class AC500Timer(AC500Entity, SelectEntity):
    """Off timer."""

    _attr_options = list(OPTIONS)

    @property
    def current_option(self) -> str | None:
        """Return the timer."""
        if self.status is None:
            return None
        return next(
            (o for o, h in OPTIONS.items() if h == self.status.timer_hours), None
        )

    async def async_select_option(self, option: str) -> None:
        """Set the timer."""
        hours = OPTIONS[option]
        await self.coordinator.client.command(
            lambda _: [protocol.timer(hours)], lambda s: s.timer_hours == hours
        )
