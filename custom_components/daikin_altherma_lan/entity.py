"""Base entity for the Daikin Altherma LAN integration."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, FUNC_ADAPTER, FUNC_DHW
from .coordinator import AlthermaCoordinator


HEATING, DHW, ADAPTER = "heating", "dhw", "adapter"


def unit_of(coordinator: AlthermaCoordinator, kind: str) -> str | None:
    return {
        HEATING: coordinator.heating_unit,
        DHW: coordinator.dhw_unit,
        ADAPTER: coordinator.adapter_unit,
    }[kind]


def as_bool(value: Any) -> bool | None:
    if value is None or value == "":
        return None
    return str(value).lower() in ("1", "true", "on")


def error_code(value: Any) -> str:
    """Error code without padding, or an empty string when there is none."""
    code = "" if value is None else str(value).strip()
    return "" if code == "--" else code


def unit_device_info(coordinator: AlthermaCoordinator, unit: str) -> DeviceInfo:
    """One HA device per adapter unit: gateway, space heating and DHW tank."""
    uid = coordinator.config_entry.unique_id
    function = coordinator.units.get(unit, "")
    raw = coordinator.device_info_raw

    if function == FUNC_ADAPTER:
        return DeviceInfo(
            identifiers={(DOMAIN, f"{uid}_{unit}")},
            name="Daikin LAN Adapter",
            manufacturer=raw.get("man", "Daikin"),
            model=raw.get("mod"),
            sw_version=raw.get("swv"),
            hw_version=raw.get("fwv"),
            configuration_url=f"http://{coordinator.client.host}",
        )

    name = coordinator.value(f"{unit}/UnitIdentifier/Name")
    default = "Daikin ACS" if function == FUNC_DHW else "Daikin Altherma"
    serial = coordinator.value(f"{unit}/UnitInfo/SerialNumber")
    return DeviceInfo(
        identifiers={(DOMAIN, f"{uid}_{unit}")},
        name=name or default,
        manufacturer=coordinator.value(f"{unit}/UnitInfo/Manufacturer") or "Daikin",
        model=coordinator.value(f"{unit}/UnitInfo/ModelNumber"),
        sw_version=coordinator.value(f"{unit}/UnitInfo/Version/IndoorSoftware"),
        serial_number=serial if serial and serial != "--" else None,
        via_device_id=coordinator.adapter_device_id,
    )


class AlthermaEntity(CoordinatorEntity[AlthermaCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: AlthermaCoordinator, unit: str, key: str) -> None:
        super().__init__(coordinator)
        self.unit = unit
        self._attr_unique_id = f"{coordinator.config_entry.unique_id}_{unit}_{key}"
        self._attr_device_info = unit_device_info(coordinator, unit)

    def val(self, rel: str) -> Any:
        """Value of a container relative to this entity's unit."""
        return self.coordinator.value(f"{self.unit}/{rel}")
