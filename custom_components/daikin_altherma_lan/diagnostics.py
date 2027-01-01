"""Diagnostics: full dump of what the adapter exposes."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import AlthermaConfigEntry

REDACT_SUFFIXES = ("ChildLock/PinCode", "NetworkSettings")


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: AlthermaConfigEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data
    data = {
        path: "**REDACTED**" if path.endswith(REDACT_SUFFIXES) else value
        for path, value in (coordinator.data or {}).items()
    }
    return {
        "units": coordinator.units,
        "device_info": coordinator.device_info_raw,
        "data": data,
    }
