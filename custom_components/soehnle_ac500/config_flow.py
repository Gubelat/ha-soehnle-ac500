"""Config flow."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS, CONF_NAME

from .const import DOMAIN

DEFAULT_NAME = "Soehnle Airfresh AC500"
_ADDRESS = re.compile(r"[0-9A-F]{2}(:[0-9A-F]{2}){5}")


class SoehnleAC500ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a purifier, discovered or by address."""

    VERSION = 1

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle a discovered purifier."""
        address = discovery_info.address.upper()
        await self.async_set_unique_id(address)
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"] = {"name": f"AC500 ({address})"}
        self._set_confirm_only()
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm a discovered purifier."""
        address = self.unique_id
        assert address is not None
        if user_input is None:
            return self.async_show_form(
                step_id="confirm", description_placeholders={"address": address}
            )
        return self.async_create_entry(
            title=DEFAULT_NAME, data={CONF_ADDRESS: address, CONF_NAME: DEFAULT_NAME}
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle manual setup."""
        errors: dict[str, str] = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper()
            if _ADDRESS.fullmatch(address):
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                name = user_input[CONF_NAME]
                return self.async_create_entry(
                    title=name, data={CONF_ADDRESS: address, CONF_NAME: name}
                )
            errors[CONF_ADDRESS] = "invalid_address"

        seen = next(
            (
                info.address.upper()
                for info in async_discovered_service_info(self.hass, connectable=True)
                if info.name == "AC500"
            ),
            None,
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_ADDRESS): str,
                vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or {CONF_ADDRESS: seen or ""}
            ),
            errors=errors,
        )
