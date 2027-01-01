"""Heating/cooling operation mode and active DHW schedule program."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import AlthermaEntity
from .schedule import parse_programs

ACTIVE = "Schedule/Active"
LIST = "Schedule/List/Heating"
MODE = "Operation/OperationMode"


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities: list[SelectEntity] = []
    unit = coordinator.heating_unit
    if unit is not None and coordinator.has(f"{unit}/{MODE}"):
        entities.append(AlthermaModeSelect(coordinator, unit))
    unit = coordinator.dhw_unit
    if unit is not None and coordinator.has(f"{unit}/{ACTIVE}") and coordinator.has(f"{unit}/{LIST}"):
        entities.append(AlthermaScheduleSelect(coordinator, unit))
    async_add_entities(entities)


class AlthermaModeSelect(AlthermaEntity, SelectEntity):
    """Heating, cooling or auto. Changing it never turns the unit on or off."""

    _attr_translation_key = "operation_mode"
    _attr_icon = "mdi:sun-snowflake-variant"

    def __init__(self, coordinator: AlthermaCoordinator, unit: str) -> None:
        super().__init__(coordinator, unit, "operation_mode")
        modes = coordinator.profile(unit).get("Operation", {}).get("OperationMode")
        self._attr_options = list(modes or ["heating", "cooling", "auto"])

    @property
    def current_option(self) -> str | None:
        mode = self.val(MODE)
        return mode if mode in self.options else None

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_write(f"{self.unit}/{MODE}", option)


class AlthermaScheduleSelect(AlthermaEntity, SelectEntity):
    """Choose which of the stored DHW programs runs; the programs are attributes."""

    _attr_translation_key = "dhw_schedule"

    def __init__(self, coordinator: AlthermaCoordinator, unit: str) -> None:
        super().__init__(coordinator, unit, "dhw_schedule")

    @property
    def _programs(self) -> list[dict[str, Any]]:
        return parse_programs(self.val(LIST))

    @property
    def options(self) -> list[str]:
        return [f"program_{i + 1}" for i in range(len(self._programs) or 4)]

    @property
    def current_option(self) -> str | None:
        active = self.val(ACTIVE)
        idx = (active or {}).get("data", {}).get("id") if isinstance(active, dict) else None
        return f"program_{idx + 1}" if isinstance(idx, int) else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {f"program_{i + 1}": p for i, p in enumerate(self._programs)}

    async def async_select_option(self, option: str) -> None:
        idx = int(option.removeprefix("program_")) - 1
        current = self.val(ACTIVE)
        data = dict(current.get("data", {})) if isinstance(current, dict) else {}
        data["id"] = idx
        await self.coordinator.async_write(f"{self.unit}/{ACTIVE}", {"data": data})
