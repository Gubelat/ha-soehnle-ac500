"""Soehnle Airfresh Clean Connect 500 integration."""

from __future__ import annotations

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import PLATFORMS
from .coordinator import AC500ConfigEntry, AC500Coordinator

# Reverse-engineering sensors of versions up to 0.0.5
_OBSOLETE_PREFIXES = ("ef03_", "ef04_", "ffd", "fff1_")


async def async_setup_entry(hass: HomeAssistant, entry: AC500ConfigEntry) -> bool:
    """Set up one purifier."""
    _remove_obsolete_entities(hass, entry)
    coordinator = AC500Coordinator(hass, entry)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_create_background_task(
        hass, coordinator.client.run(), "soehnle_ac500 session"
    )

    async def _stop(_event) -> None:
        await coordinator.client.stop()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _stop))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AC500ConfigEntry) -> bool:
    """Unload one purifier."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.client.stop()
    return unloaded


def _remove_obsolete_entities(hass: HomeAssistant, entry: AC500ConfigEntry) -> None:
    registry = er.async_get(hass)
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        suffix = item.unique_id.removeprefix(f"{entry.entry_id}_")
        if suffix.startswith(_OBSOLETE_PREFIXES) or (
            item.domain == "binary_sensor" and suffix == "buzzer"
        ):
            registry.async_remove(item.entity_id)
