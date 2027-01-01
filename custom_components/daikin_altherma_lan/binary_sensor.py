"""Binary sensors (unit status flags) for the Daikin Altherma LAN integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import ADAPTER, DHW, HEATING, AlthermaEntity, as_bool, unit_of


@dataclass(frozen=True, kw_only=True)
class AlthermaBinaryDescription(BinarySensorEntityDescription):
    unit_kind: str
    path: str


def _b(key: str, kind: str, path: str, **kw) -> AlthermaBinaryDescription:
    return AlthermaBinaryDescription(key=key, translation_key=key, unit_kind=kind, path=path, **kw)


PROBLEM = BinarySensorDeviceClass.PROBLEM
RUNNING = BinarySensorDeviceClass.RUNNING
DIAG = EntityCategory.DIAGNOSTIC

BINARY_SENSORS: tuple[AlthermaBinaryDescription, ...] = (
    _b("error", HEATING, "UnitStatus/ErrorState", device_class=PROBLEM),
    _b("active", HEATING, "UnitStatus/ActiveState", device_class=RUNNING),
    _b("warning", HEATING, "UnitStatus/WarningState", device_class=PROBLEM),
    _b("emergency", HEATING, "UnitStatus/EmergencyState", device_class=PROBLEM),
    _b("installer_mode", HEATING, "UnitStatus/InstallerState", entity_category=DIAG),
    _b("holiday_mode", HEATING, "UnitStatus/HolidayState"),
    _b("target_overruled", HEATING, "UnitStatus/TargetTemperatureOverruledState"),
    _b("dhw_error", DHW, "UnitStatus/ErrorState", device_class=PROBLEM),
    _b("dhw_active", DHW, "UnitStatus/ActiveState", device_class=RUNNING),
    _b("dhw_reheat", DHW, "UnitStatus/ReheatState", device_class=RUNNING),
    _b("dhw_warning", DHW, "UnitStatus/WarningState", device_class=PROBLEM),
    _b("dhw_emergency", DHW, "UnitStatus/EmergencyState", device_class=PROBLEM),
    _b("dhw_installer_mode", DHW, "UnitStatus/InstallerState", entity_category=DIAG),
    _b("dhw_holiday_mode", DHW, "UnitStatus/HolidayState"),
    _b("dhw_target_overruled", DHW, "UnitStatus/TargetTemperatureOverruledState"),
    _b("dhw_weather_dependent", DHW, "UnitStatus/WeatherDependentState"),
    _b("gateway_error", ADAPTER, "UnitStatus/ErrorState", device_class=PROBLEM, entity_category=DIAG),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities = []
    for desc in BINARY_SENSORS:
        unit = unit_of(coordinator, desc.unit_kind)
        if unit is not None and coordinator.has(f"{unit}/{desc.path}"):
            entities.append(AlthermaBinarySensor(coordinator, unit, desc))
    async_add_entities(entities)


class AlthermaBinarySensor(AlthermaEntity, BinarySensorEntity):
    entity_description: AlthermaBinaryDescription

    def __init__(self, coordinator: AlthermaCoordinator, unit: str, desc: AlthermaBinaryDescription) -> None:
        super().__init__(coordinator, unit, desc.key)
        self.entity_description = desc

    @property
    def is_on(self) -> bool | None:
        return as_bool(self.val(self.entity_description.path))
