"""Switches: heating/cooling and DHW power, DHW powerful, holiday mode and child lock."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import DHW, HEATING, AlthermaEntity, as_bool, unit_of


@dataclass(frozen=True, kw_only=True)
class AlthermaSwitchDescription(SwitchEntityDescription):
    unit_kind: str
    path: str
    on_value: Any = 1
    off_value: Any = 0


SWITCHES: tuple[AlthermaSwitchDescription, ...] = (
    AlthermaSwitchDescription(
        key="power", translation_key="power", unit_kind=HEATING, path="Operation/Power",
        on_value="on", off_value="standby", icon="mdi:power",
    ),
    AlthermaSwitchDescription(
        key="dhw_power", translation_key="dhw_power", unit_kind=DHW, path="Operation/Power",
        on_value="on", off_value="standby", icon="mdi:power",
    ),
    AlthermaSwitchDescription(
        key="dhw_powerful", translation_key="dhw_powerful", unit_kind=DHW, path="Operation/Powerful"
    ),
    # Writes to these two are not confirmed on every firmware: disabled by default.
    AlthermaSwitchDescription(
        key="holiday", translation_key="holiday", unit_kind=HEATING, path="Holiday/HolidayState",
        entity_category=EntityCategory.CONFIG, entity_registry_enabled_default=False,
    ),
    AlthermaSwitchDescription(
        key="child_lock", translation_key="child_lock", unit_kind=HEATING, path="ChildLock/LockedState",
        entity_category=EntityCategory.CONFIG, entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities = []
    for desc in SWITCHES:
        unit = unit_of(coordinator, desc.unit_kind)
        if unit is not None and coordinator.has(f"{unit}/{desc.path}"):
            entities.append(AlthermaSwitch(coordinator, unit, desc))
    async_add_entities(entities)


class AlthermaSwitch(AlthermaEntity, SwitchEntity):
    entity_description: AlthermaSwitchDescription

    def __init__(self, coordinator: AlthermaCoordinator, unit: str, desc: AlthermaSwitchDescription) -> None:
        super().__init__(coordinator, unit, desc.key)
        self.entity_description = desc

    @property
    def is_on(self) -> bool | None:
        return as_bool(self.val(self.entity_description.path))

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_write(
            f"{self.unit}/{self.entity_description.path}", self.entity_description.on_value
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_write(
            f"{self.unit}/{self.entity_description.path}", self.entity_description.off_value
        )
