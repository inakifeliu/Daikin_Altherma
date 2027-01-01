"""Daikin Altherma LAN adapter (BRP069A61/A62) integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AlthermaClient
from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import unit_device_info
from .notifier import AlthermaNotifier, notification_store

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.DATE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.WATER_HEATER,
]


async def async_setup_entry(hass: HomeAssistant, entry: AlthermaConfigEntry) -> bool:
    client = AlthermaClient(async_get_clientsession(hass), entry.data[CONF_HOST])
    coordinator = AlthermaCoordinator(hass, entry, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await client.close()
        raise
    entry.runtime_data = coordinator

    # Register the adapter first so the unit devices can link to it
    if coordinator.adapter_unit is not None:
        adapter = dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id,
            **unit_device_info(coordinator, coordinator.adapter_unit).as_dict(),
        )
        coordinator.adapter_device_id = adapter.id

    coordinator.notifier = AlthermaNotifier(hass, entry, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await coordinator.notifier.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AlthermaConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.client.close()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: AlthermaConfigEntry) -> None:
    await notification_store(hass, entry).async_remove()
