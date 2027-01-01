"""Gateway reboot and test notification buttons."""

from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import AlthermaError
from .const import DOMAIN
from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import AlthermaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: AlthermaConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    if coordinator.adapter_unit is not None:
        async_add_entities(
            [
                AlthermaRebootButton(coordinator, coordinator.adapter_unit),
                AlthermaTestNotificationButton(coordinator, coordinator.adapter_unit),
            ]
        )


class AlthermaRebootButton(AlthermaEntity, ButtonEntity):
    _attr_translation_key = "reboot"
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: AlthermaCoordinator, unit: str) -> None:
        super().__init__(coordinator, unit, "reboot")

    async def async_press(self) -> None:
        try:
            await self.coordinator.client.reboot()
        except AlthermaError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.client.close()


class AlthermaTestNotificationButton(AlthermaEntity, ButtonEntity):
    """Sends a test message to the devices chosen in the options."""

    _attr_translation_key = "test_notification"
    _attr_icon = "mdi:cellphone-message"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: AlthermaCoordinator, unit: str) -> None:
        super().__init__(coordinator, unit, "test_notification")

    @property
    def available(self) -> bool:
        return True

    async def async_press(self) -> None:
        notifier = self.coordinator.notifier
        if notifier is None or not notifier.targets:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_notify_targets")
        if not await notifier.async_send_test():
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="notify_failed")
