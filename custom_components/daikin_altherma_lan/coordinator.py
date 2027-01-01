"""Polling coordinator for the Daikin Altherma LAN adapter."""

from __future__ import annotations

from datetime import timedelta
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any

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

if TYPE_CHECKING:
    from .notifier import AlthermaNotifier

_LOGGER = logging.getLogger(__name__)

# Never read: nothing uses it and it is private
PRIVATE = "ChildLock/PinCode"
# Read once: they do not change while the integration runs
STATIC = ("UnitProfile", "UnitIdentifier", "UnitInfo", "Reboot")
# Read once for the DHW unit: only the heating unit has entities for them
STATIC_DHW = ("ChildLock", "Holiday", "Operation/OperationMode")
# The adapter needs a few seconds to report a value that was just written
WRITE_GRACE = 15
# Failed reads in a row after which the last known value is dropped
MAX_FAILED_READS = 3

type AlthermaConfigEntry = ConfigEntry[AlthermaCoordinator]


class AlthermaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Reads the containers of the adapter: all of them once, then those that change."""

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
        self.notifier: AlthermaNotifier | None = None
        self._written: dict[str, tuple[Any, float]] = {}
        self._failed_reads: dict[str, int] = {}

    async def _async_setup(self) -> None:
        try:
            self.units, paths = await self.client.discover()
            self.paths = [p for p in paths if not p.endswith(PRIVATE)]
            self.device_info_raw = await self.client.get_device_info()
        except AlthermaError as err:
            raise UpdateFailed(f"Discovery failed: {err}") from err
        _LOGGER.debug("Discovered units %s with %d containers", self.units, len(self.paths))

    async def _async_update_data(self) -> dict[str, Any]:
        previous = self.data or {}
        paths = [p for p in self.paths if not (p in previous and self._read_once(p, previous[p]))]
        try:
            fresh = await self.client.fetch(paths)
        except AlthermaError as err:
            raise UpdateFailed(str(err)) from err
        if not fresh:
            raise UpdateFailed("The adapter did not return any value")
        if not previous and any(p.endswith("/UnitProfile") and p not in fresh for p in paths):
            raise UpdateFailed("The adapter did not return the unit profiles")
        self._track_failed_reads(paths, fresh)
        # self.data may have changed during the read: keep what was written meanwhile
        return {**(self.data or {}), **self._without_stale(fresh)}

    def _read_once(self, path: str, value: Any) -> bool:
        unit, _, rel = path.partition("/")
        if rel.startswith(STATIC):
            return True
        if rel == "Consumption":  # no energy entities are created without data
            return value is None
        return unit == self.dhw_unit and rel.startswith(STATIC_DHW)

    def _track_failed_reads(self, paths: list[str], fresh: dict[str, Any]) -> None:
        """Keep the last value of a container through brief failures, then drop it."""
        for path in paths:
            if path in fresh:
                if self._failed_reads.pop(path, 0) >= MAX_FAILED_READS:
                    _LOGGER.info("The adapter returns %s again", path)
                continue
            self._failed_reads[path] = count = self._failed_reads.get(path, 0) + 1
            if count == MAX_FAILED_READS:
                _LOGGER.warning("The adapter keeps failing to return %s", path)
            if count >= MAX_FAILED_READS:
                fresh[path] = None

    def _without_stale(self, fresh: dict[str, Any]) -> dict[str, Any]:
        """Drop values older than a recent write, so controls do not jump back."""
        now = monotonic()
        for path, (value, until) in list(self._written.items()):
            if path not in fresh:
                continue
            if fresh[path] == value or now >= until:
                del self._written[path]
            else:
                del fresh[path]
        return fresh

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

        The adapter takes a few seconds to reflect a change, so the written value
        wins over the polled one until it is confirmed or WRITE_GRACE has passed.
        """
        try:
            await self.client.set_value(path, value)
        except AlthermaError as err:
            raise HomeAssistantError(str(err)) from err
        self._written[path] = (value, monotonic() + WRITE_GRACE)
        if self.data is not None:
            self.async_set_updated_data({**self.data, path: value})
