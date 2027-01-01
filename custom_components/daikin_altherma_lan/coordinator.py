"""Polling coordinator for the Daikin Altherma LAN adapter."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AlthermaClient, AlthermaError
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    FUNC_ADAPTER,
    FUNC_DHW,
    FUNC_SPACE_HEATING,
)

_LOGGER = logging.getLogger(__name__)

type AlthermaConfigEntry = ConfigEntry[AlthermaCoordinator]


class AlthermaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Reads every leaf container of the adapter on each poll."""

    config_entry: AlthermaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: AlthermaConfigEntry, client: AlthermaClient) -> None:
        interval = entry.options.get(CONF_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval) if interval else DEFAULT_SCAN_INTERVAL,
        )
        self.client = client
        self.units: dict[str, str] = {}
        self.paths: list[str] = []
        self.device_info_raw: dict[str, Any] = {}
        self.adapter_device_id: str | None = None

    async def _async_setup(self) -> None:
        try:
            self.units, self.paths = await self.client.discover()
            self.device_info_raw = await self.client.get_device_info()
        except AlthermaError as err:
            raise UpdateFailed(f"Discovery failed: {err}") from err
        _LOGGER.debug("Discovered units %s with %d containers", self.units, len(self.paths))

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.fetch(self.paths)
        except AlthermaError as err:
            raise UpdateFailed(str(err)) from err

    # ---------------------------------------------------------------- helpers

    def unit_for(self, function: str) -> str | None:
        return next((u for u, lbl in self.units.items() if lbl == function), None)

    @property
    def adapter_unit(self) -> str | None:
        return self.unit_for(FUNC_ADAPTER)

    @property
    def heating_unit(self) -> str | None:
        return self.unit_for(FUNC_SPACE_HEATING)

    @property
    def dhw_unit(self) -> str | None:
        return self.unit_for(FUNC_DHW)

    def has(self, path: str) -> bool:
        return path in self.paths

    def value(self, path: str) -> Any:
        return (self.data or {}).get(path)

    def profile(self, unit: str) -> dict[str, Any]:
        prof = self.value(f"{unit}/UnitProfile")
        return prof if isinstance(prof, dict) else {}

    async def async_write(self, path: str, value: Any) -> None:
        """Write a value and update local state optimistically.

        The adapter takes a few seconds to reflect a change, so the next regular
        poll confirms it instead of an immediate refresh that would flicker.
        """
        try:
            await self.client.set_value(path, value)
        except AlthermaError as err:
            raise HomeAssistantError(str(err)) from err
        if self.data is not None:
            self.async_set_updated_data({**self.data, path: value})
