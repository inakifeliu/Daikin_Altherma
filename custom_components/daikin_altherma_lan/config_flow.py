"""Config flow for the Daikin Altherma LAN integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import BooleanSelector, EntitySelector, EntitySelectorConfig

from .api import AlthermaClient, AlthermaError
from .const import (
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RESOLVED,
    CONF_NOTIFY_TARGETS,
    CONF_NOTIFY_WARNINGS,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)


class AlthermaConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _async_identify(self, host: str) -> tuple[str | None, str]:
        """Return (unique id, model) of the adapter at a host."""
        client = AlthermaClient(async_get_clientsession(self.hass), host)
        try:
            info = await client.get_device_info()
            net = await client.get_latest("0/NetworkSettings") or {}
        finally:
            await client.close()
        mac = (net.get("data") or {}).get("mac")
        return format_mac(mac) if mac else info.get("dlb"), info.get("mod", "LAN")

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                unique_id, model = await self._async_identify(host)
            except AlthermaError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(unique_id or host)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(title=f"Daikin Altherma ({model})", data={CONF_HOST: host})

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the address of an adapter that is already set up."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                unique_id, _ = await self._async_identify(host)
            except AlthermaError:
                errors["base"] = "cannot_connect"
            else:
                if unique_id:
                    await self.async_set_unique_id(unique_id)
                    self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(entry, data_updates={CONF_HOST: host})

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> AlthermaOptionsFlow:
        return AlthermaOptionsFlow()


class AlthermaOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options

        def current(key: str, default: Any) -> Any:
            return options.get(key, default)

        interval = current(CONF_SCAN_INTERVAL, int(DEFAULT_SCAN_INTERVAL.total_seconds()))
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_NOTIFY_TARGETS, default=current(CONF_NOTIFY_TARGETS, [])): EntitySelector(
                        EntitySelectorConfig(domain="notify", multiple=True)
                    ),
                    vol.Required(CONF_NOTIFY_RESOLVED, default=current(CONF_NOTIFY_RESOLVED, True)): BooleanSelector(),
                    vol.Required(CONF_NOTIFY_WARNINGS, default=current(CONF_NOTIFY_WARNINGS, False)): BooleanSelector(),
                    vol.Required(CONF_NOTIFY_OFFLINE, default=current(CONF_NOTIFY_OFFLINE, False)): BooleanSelector(),
                    vol.Required(CONF_SCAN_INTERVAL, default=interval): vol.All(int, vol.Range(min=10, max=600)),
                }
            ),
        )
