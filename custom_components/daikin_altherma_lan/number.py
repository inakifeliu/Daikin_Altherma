"""Leaving water temperature offsets (weather curve shift)."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import AlthermaEntity

OFFSETS = {
    "lwt_offset_heating": "LeavingWaterTemperatureOffsetHeating",
    "lwt_offset_cooling": "LeavingWaterTemperatureOffsetCooling",
    "lwt_offset_auto": "LeavingWaterTemperatureOffsetAuto",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    unit = coordinator.heating_unit
    if unit is None:
        return
    operation = coordinator.profile(unit).get("Operation", {})
    async_add_entities(
        AlthermaOffsetNumber(coordinator, unit, key, name, operation.get(name, {}))
        for key, name in OFFSETS.items()
        if coordinator.has(f"{unit}/Operation/{name}") and operation.get(name, {}).get("settable", True)
    )


class AlthermaOffsetNumber(AlthermaEntity, NumberEntity):
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode = NumberMode.BOX
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, coordinator: AlthermaCoordinator, unit: str, key: str, name: str, limits: dict
    ) -> None:
        super().__init__(coordinator, unit, key)
        self._attr_translation_key = key
        self._path = f"Operation/{name}"
        self._attr_native_min_value = float(limits.get("minValue", -10))
        self._attr_native_max_value = float(limits.get("maxValue", 10))
        self._attr_native_step = float(limits.get("stepValue", 1))

    @property
    def native_value(self) -> float | None:
        return self.val(self._path)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write(f"{self.unit}/{self._path}", float(value))
