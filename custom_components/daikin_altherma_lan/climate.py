"""Climate entity for space heating/cooling."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import AlthermaEntity, as_bool

MODE_TO_HVAC = {"heating": HVACMode.HEAT, "cooling": HVACMode.COOL, "auto": HVACMode.HEAT_COOL}
HVAC_TO_MODE = {v: k for k, v in MODE_TO_HVAC.items()}


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    unit = coordinator.heating_unit
    if unit is not None and coordinator.has(f"{unit}/Operation/Power"):
        async_add_entities([AlthermaClimate(coordinator, unit)])


class AlthermaClimate(AlthermaEntity, ClimateEntity):
    """Space heating/cooling.

    In leaving-water-temperature control (the usual Altherma setup) the adapter
    exposes no room setpoint; the curve is shifted with the offset numbers.
    A room setpoint is offered only when the unit reports one.
    """

    _attr_name = None
    _attr_translation_key = "space_heating"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 0.5

    def __init__(self, coordinator: AlthermaCoordinator, unit: str) -> None:
        super().__init__(coordinator, unit, "climate")
        modes = coordinator.profile(unit).get("Operation", {}).get("OperationMode", ["heating"])
        self._attr_hvac_modes = [HVACMode.OFF] + [MODE_TO_HVAC[m] for m in modes if m in MODE_TO_HVAC]
        self._has_target = coordinator.has(f"{unit}/Operation/TargetTemperature")
        features = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
        if self._has_target:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE
        self._attr_supported_features = features

    @property
    def _is_on(self) -> bool | None:
        return as_bool(self.val("Operation/Power"))

    @property
    def hvac_mode(self) -> HVACMode | None:
        if self._is_on is None:
            return None
        if not self._is_on:
            return HVACMode.OFF
        return MODE_TO_HVAC.get(self.val("Operation/OperationMode"))

    @property
    def hvac_action(self) -> HVACAction | None:
        if self._is_on is None:
            return None
        if not self._is_on:
            return HVACAction.OFF
        if not as_bool(self.val("UnitStatus/ActiveState")):
            return HVACAction.IDLE
        current = self.val("Operation/OperationModeCurrent") or self.val("Operation/OperationMode")
        return HVACAction.COOLING if current == "cooling" else HVACAction.HEATING

    @property
    def native_current_temperature(self) -> float | None:
        return self.val("Sensor/IndoorTemperature")

    @property
    def native_target_temperature(self) -> float | None:
        return self.val("Operation/TargetTemperature") if self._has_target else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "leaving_water_temperature": self.val("Sensor/LeavingWaterTemperatureCurrent"),
            "outdoor_temperature": self.val("Sensor/OutdoorTemperature"),
            "control_mode": self.val("UnitStatus/ControlModeState"),
        }

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.async_turn_off()
            return
        mode = HVAC_TO_MODE[hvac_mode]
        if self.val("Operation/OperationMode") != mode:
            await self.coordinator.async_write(f"{self.unit}/Operation/OperationMode", mode)
        if not self._is_on:
            await self.async_turn_on()

    async def async_turn_on(self) -> None:
        await self.coordinator.async_write(f"{self.unit}/Operation/Power", "on")

    async def async_turn_off(self) -> None:
        await self.coordinator.async_write(f"{self.unit}/Operation/Power", "standby")

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is not None and self._has_target:
            await self.coordinator.async_write(f"{self.unit}/Operation/TargetTemperature", float(temp))
