"""Water heater entity for the domestic hot water tank."""

from __future__ import annotations

from typing import Any

from homeassistant.components.water_heater import (
    STATE_HEAT_PUMP,
    STATE_OFF,
    STATE_PERFORMANCE,
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.const import ATTR_TEMPERATURE, PRECISION_WHOLE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import AlthermaEntity, as_bool


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    unit = coordinator.dhw_unit
    if unit is not None and coordinator.has(f"{unit}/Operation/Power"):
        async_add_entities([AlthermaWaterHeater(coordinator, unit)])


class AlthermaWaterHeater(AlthermaEntity, WaterHeaterEntity):
    """off = standby, heat_pump = normal, performance = Powerful (boost)."""

    _attr_name = None
    _attr_translation_key = "dhw"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_precision = PRECISION_WHOLE
    _attr_supported_features = (
        WaterHeaterEntityFeature.TARGET_TEMPERATURE
        | WaterHeaterEntityFeature.OPERATION_MODE
        | WaterHeaterEntityFeature.ON_OFF
    )

    def __init__(self, coordinator: AlthermaCoordinator, unit: str) -> None:
        super().__init__(coordinator, unit, "water_heater")
        op = coordinator.profile(unit).get("Operation", {})
        limits = op.get("DomesticHotWaterTemperatureHeating", {})
        self._attr_min_temp = float(limits.get("minValue", 30))
        self._attr_max_temp = float(limits.get("maxValue", 60))
        self._has_powerful = coordinator.has(f"{unit}/Operation/Powerful")
        self._attr_operation_list = [STATE_OFF, STATE_HEAT_PUMP] + (
            [STATE_PERFORMANCE] if self._has_powerful else []
        )

    @property
    def native_current_temperature(self) -> float | None:
        return self.val("Sensor/TankTemperature")

    @property
    def native_target_temperature(self) -> float | None:
        return self.val("Operation/TargetTemperature")

    @property
    def current_operation(self) -> str | None:
        if (is_on := as_bool(self.val("Operation/Power"))) is None:
            return None
        if not is_on:
            return STATE_OFF
        if self._has_powerful and as_bool(self.val("Operation/Powerful")):
            return STATE_PERFORMANCE
        return STATE_HEAT_PUMP

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "control_mode": self.val("UnitStatus/ControlMode"),
            "reheat": as_bool(self.val("UnitStatus/ReheatState")),
        }

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None:
            await self.coordinator.async_write(f"{self.unit}/Operation/TargetTemperature", float(round(temp)))

    async def async_set_operation_mode(self, operation_mode: str) -> None:
        if operation_mode == STATE_OFF:
            await self.async_turn_off()
            return
        if self.val("Operation/Power") != "on":
            await self.async_turn_on()
        if self._has_powerful:
            want = 1 if operation_mode == STATE_PERFORMANCE else 0
            if as_bool(self.val("Operation/Powerful")) != bool(want):
                await self.coordinator.async_write(f"{self.unit}/Operation/Powerful", want)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_write(f"{self.unit}/Operation/Power", "on")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_write(f"{self.unit}/Operation/Power", "standby")
