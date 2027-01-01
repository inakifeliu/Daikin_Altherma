"""Sensors for the Daikin Altherma LAN integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import WEEKDAYS
from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import ADAPTER, DHW, HEATING, AlthermaEntity, error_code, unit_of
from .schedule import fmt_time


def _empty_none(v: Any) -> Any:
    return None if v in ("", "--") else v


def _error_code(v: Any) -> str | None:
    """Error code as sent by the adapter, which leaves it empty when there is none."""
    return None if v is None else error_code(v) or "no_error"


def _gateway_time(v: Any) -> datetime | None:
    try:
        return datetime.strptime(v, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    except (TypeError, ValueError):
        return None


def _next_schedule(v: Any) -> str | None:
    data = (v or {}).get("data") if isinstance(v, dict) else None
    return fmt_time(data["StartTime"]) if data and "StartTime" in data else None


def _next_schedule_attrs(v: Any) -> dict[str, Any]:
    data = (v or {}).get("data") if isinstance(v, dict) else None
    if not data:
        return {}
    day = data.get("Day")
    return {
        "day": WEEKDAYS[day] if isinstance(day, int) and 0 <= day < 7 else day,
        "action_value": data.get("TargetTemperature"),
        "operation_mode": data.get("OperationMode"),
    }


def _errorlog(field: str) -> Callable[[Any], Any]:
    return lambda v: v.get(field) if isinstance(v, dict) else None


def _network_ip(v: Any) -> str | None:
    return (v.get("data") or {}).get("ip") if isinstance(v, dict) else None


def _network_attrs(v: Any) -> dict[str, Any]:
    data = (v.get("data") or {}) if isinstance(v, dict) else {}
    return {k: data.get(k) for k in ("subnet", "gw", "dns", "dhcp", "mac")}


def _consumption(mode: str, period: str) -> Callable[[Any], Any]:
    """Sum the current half of a consumption array.

    D holds 24 two-hour buckets (yesterday + today), M holds 24 months
    (last year + this year). Only the second half is the current period.
    """

    def fn(v: Any) -> float | None:
        try:
            values = v["Electrical"][mode][period]
        except (KeyError, TypeError):
            return None
        current = [x for x in values[len(values) // 2 :] if isinstance(x, (int, float))]
        return round(float(sum(current)), 2) if current else None

    return fn


@dataclass(frozen=True, kw_only=True)
class AlthermaSensorDescription(SensorEntityDescription):
    unit_kind: str
    path: str
    value_fn: Callable[[Any], Any] = _empty_none
    attrs_fn: Callable[[Any], dict[str, Any]] | None = None
    requires_value: bool = False


def _temp(key: str, kind: str, path: str, **kw: Any) -> AlthermaSensorDescription:
    return AlthermaSensorDescription(
        key=key,
        translation_key=key,
        unit_kind=kind,
        path=path,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        **kw,
    )


def _text(key: str, kind: str, path: str, **kw: Any) -> AlthermaSensorDescription:
    return AlthermaSensorDescription(key=key, translation_key=key, unit_kind=kind, path=path, **kw)


def _diag(key: str, kind: str, path: str, **kw: Any) -> AlthermaSensorDescription:
    return _text(key, kind, path, entity_category=EntityCategory.DIAGNOSTIC, **kw)


def _energy(mode: str, period: str, name: str) -> AlthermaSensorDescription:
    return AlthermaSensorDescription(
        key=f"energy_{mode.lower()}_{name}",
        translation_key=f"energy_{mode.lower()}_{name}",
        unit_kind=HEATING,
        path="Consumption",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=_consumption(mode, period),
        requires_value=True,
    )


SENSORS: tuple[AlthermaSensorDescription, ...] = (
    # Space heating / cooling
    _temp("indoor_temperature", HEATING, "Sensor/IndoorTemperature"),
    _temp("outdoor_temperature", HEATING, "Sensor/OutdoorTemperature"),
    _temp("leaving_water_temperature", HEATING, "Sensor/LeavingWaterTemperatureCurrent"),
    _temp("lwt_target_heating", HEATING, "Operation/LeavingWaterTemperatureHeating"),
    _temp("lwt_target_cooling", HEATING, "Operation/LeavingWaterTemperatureCooling"),
    _temp("lwt_target_auto", HEATING, "Operation/LeavingWaterTemperatureAuto"),
    _text("operation_mode_current", HEATING, "Operation/OperationModeCurrent"),
    _text("weather_dependent_state", HEATING, "UnitStatus/WeatherDependentState"),
    _text("control_mode", HEATING, "UnitStatus/ControlModeState"),
    _text("error_code", HEATING, "Error", value_fn=_error_code),
    _diag("indoor_software", HEATING, "UnitInfo/Version/IndoorSoftware"),
    _diag("indoor_settings", HEATING, "UnitInfo/Version/IndoorSettings"),
    _diag("outdoor_software", HEATING, "UnitInfo/Version/OutdoorSoftware"),
    _diag("remocon_software", HEATING, "UnitInfo/Version/RemoconSoftware"),
    _diag("remocon_settings", HEATING, "UnitInfo/Version/RemoconSettings"),
    _energy("Heating", "D", "today"),
    _energy("Heating", "M", "this_year"),
    _energy("Cooling", "D", "today"),
    _energy("Cooling", "M", "this_year"),
    # Domestic hot water
    _temp("tank_temperature", DHW, "Sensor/TankTemperature"),
    _temp("dhw_setpoint", DHW, "Operation/DomesticHotWaterTemperatureHeating"),
    _text("dhw_control_mode", DHW, "UnitStatus/ControlMode"),
    _text("dhw_next_schedule", DHW, "Schedule/Next", value_fn=_next_schedule, attrs_fn=_next_schedule_attrs),
    _text("dhw_error_code", DHW, "Error", value_fn=_error_code),
    # Adapter
    _diag("ip_address", ADAPTER, "NetworkSettings", value_fn=_network_ip, attrs_fn=_network_attrs),
    _diag(
        "p1p2_rx_errors", ADAPTER, "ErrorLog",
        value_fn=_errorlog("p1p2_rx_error"), attrs_fn=lambda v: v if isinstance(v, dict) else {},
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    _diag("p1p2_tx_errors", ADAPTER, "ErrorLog", value_fn=_errorlog("p1p2_tx_error"),
          state_class=SensorStateClass.TOTAL_INCREASING),
    _diag("websocket_disconnects", ADAPTER, "ErrorLog", value_fn=_errorlog("websock_disconnected"),
          state_class=SensorStateClass.TOTAL_INCREASING),
    _diag("gateway_error_code", ADAPTER, "Error", value_fn=_error_code),
    _diag("gateway_time", ADAPTER, "DateTime", value_fn=_gateway_time,
          device_class=SensorDeviceClass.TIMESTAMP, entity_registry_enabled_default=False),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities = []
    for desc in SENSORS:
        unit = unit_of(coordinator, desc.unit_kind)
        path = f"{unit}/{desc.path}"
        if unit is None or not coordinator.has(path):
            continue
        if desc.requires_value and desc.value_fn(coordinator.value(path)) is None:
            continue
        entities.append(AlthermaSensor(coordinator, unit, desc))
    async_add_entities(entities)


class AlthermaSensor(AlthermaEntity, SensorEntity):
    entity_description: AlthermaSensorDescription

    def __init__(self, coordinator: AlthermaCoordinator, unit: str, desc: AlthermaSensorDescription) -> None:
        super().__init__(coordinator, unit, desc.key)
        self.entity_description = desc

    @property
    def _raw(self) -> Any:
        return self.val(self.entity_description.path)

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self._raw)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        return fn(self._raw) if fn else None
