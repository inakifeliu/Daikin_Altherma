"""Holiday start and end dates."""

from __future__ import annotations

from datetime import date

from homeassistant.components.date import DateEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import AlthermaEntity

DATES = {"holiday_start": "Holiday/StartDate", "holiday_end": "Holiday/EndDate"}


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    unit = coordinator.heating_unit
    if unit is None:
        return
    async_add_entities(
        AlthermaDate(coordinator, unit, key, path)
        for key, path in DATES.items()
        if coordinator.has(f"{unit}/{path}")
    )


class AlthermaDate(AlthermaEntity, DateEntity):
    _attr_entity_category = EntityCategory.CONFIG
    # Writes not confirmed on every firmware
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: AlthermaCoordinator, unit: str, key: str, path: str) -> None:
        super().__init__(coordinator, unit, key)
        self._attr_translation_key = key
        self._path = path

    @property
    def native_value(self) -> date | None:
        try:
            return date.fromisoformat(self.val(self._path))
        except (TypeError, ValueError):
            return None

    async def async_set_value(self, value: date) -> None:
        await self.coordinator.async_write(f"{self.unit}/{self._path}", value.isoformat())
