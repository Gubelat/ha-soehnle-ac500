"""Fan entity."""

from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.percentage import (
    ordered_list_item_to_percentage,
    percentage_to_ordered_list_item,
)

from . import protocol
from .coordinator import AC500ConfigEntry
from .entity_base import AC500Entity

SPEEDS = list(range(protocol.SPEED_COUNT))
PRESET_AUTO = "auto"
PRESET_NIGHT = "night"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AC500ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the fan."""
    async_add_entities([AC500Fan(entry.runtime_data, "fan")])


class AC500Fan(AC500Entity, FanEntity):
    """The purifier as a fan."""

    _attr_name = None
    _attr_speed_count = protocol.SPEED_COUNT
    _attr_preset_modes = [PRESET_AUTO, PRESET_NIGHT]
    _attr_supported_features = (
        FanEntityFeature.SET_SPEED
        | FanEntityFeature.PRESET_MODE
        | FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
    )

    @property
    def is_on(self) -> bool | None:
        """Return whether the purifier runs."""
        return self.status.power if self.status else None

    @property
    def percentage(self) -> int | None:
        """Return the speed."""
        if self.status is None or self.status.speed not in SPEEDS:
            return None
        if not self.status.power:
            return 0
        return ordered_list_item_to_percentage(SPEEDS, self.status.speed)

    @property
    def preset_mode(self) -> str | None:
        """Return the active mode."""
        if self.status is None or not self.status.power:
            return None
        if self.status.night:
            return PRESET_NIGHT
        return PRESET_AUTO if self.status.auto else None

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Turn on, optionally at a speed or in a mode."""
        if preset_mode is not None:
            await self.async_set_preset_mode(preset_mode)
        elif percentage is not None:
            await self.async_set_percentage(percentage)
        else:
            await self.coordinator.client.command(
                lambda _: [protocol.power(True)], lambda s: s.power
            )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self.coordinator.client.command(protocol.goal_off, lambda s: not s.power)

    async def async_set_percentage(self, percentage: int) -> None:
        """Set a fixed speed, which ends automatic and night mode."""
        if percentage == 0:
            await self.async_turn_off()
            return
        index = percentage_to_ordered_list_item(SPEEDS, percentage)
        await self.coordinator.client.command(
            lambda s: protocol.goal_speed(s, index),
            lambda s: s.power and not s.auto and not s.night and s.speed == index,
        )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set a mode."""
        if preset_mode == PRESET_NIGHT:
            await self.coordinator.client.command(
                protocol.goal_night, protocol.is_night
            )
            return
        await self.coordinator.client.command(protocol.goal_auto, protocol.is_auto)
