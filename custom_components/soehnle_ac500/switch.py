"""Switches."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import protocol
from .coordinator import AC500ConfigEntry, AC500Coordinator
from .entity_base import AC500Entity
from .protocol import AC500Status


@dataclass(frozen=True, kw_only=True)
class AC500SwitchDescription(SwitchEntityDescription):
    """Describes a switch."""

    value: Callable[[AC500Status], bool]
    command: Callable[[bool], bytes]
    turn_on: Callable[[AC500Status], list[bytes]] | None = None
    turn_off: Callable[[AC500Status], list[bytes]] | None = None
    is_reached: Callable[[AC500Status], bool] | None = None  # after turning on


SWITCHES = (
    AC500SwitchDescription(
        key="power",
        value=lambda s: s.power,
        command=protocol.power,
        turn_off=protocol.goal_off,
    ),
    AC500SwitchDescription(key="uvc", value=lambda s: s.uvc, command=protocol.uvc),
    AC500SwitchDescription(
        key="night",
        value=lambda s: s.night,
        command=protocol.night,
        turn_on=protocol.goal_night,
        is_reached=protocol.is_night,
    ),
    AC500SwitchDescription(
        key="auto",
        value=lambda s: s.auto,
        command=protocol.auto,
        turn_on=protocol.goal_auto,
        is_reached=protocol.is_auto,
    ),
    AC500SwitchDescription(
        key="buzzer",
        value=lambda s: s.buzzer,
        command=protocol.buzzer,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AC500ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switches."""
    async_add_entities(AC500Switch(entry.runtime_data, d) for d in SWITCHES)


class AC500Switch(AC500Entity, SwitchEntity):
    """One on/off function."""

    entity_description: AC500SwitchDescription

    def __init__(
        self, coordinator: AC500Coordinator, description: AC500SwitchDescription
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return the state."""
        return self.entity_description.value(self.status) if self.status else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on."""
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._set(False)

    async def _set(self, on: bool) -> None:
        description = self.entity_description

        def frames(status: AC500Status) -> list[bytes]:
            goal = description.turn_on if on else description.turn_off
            return goal(status) if goal is not None else [description.command(on)]

        def done(status: AC500Status) -> bool:
            if on and description.is_reached is not None:
                return description.is_reached(status)
            return description.value(status) == on

        await self.coordinator.client.command(frames, done)
