"""Messages to the chosen notify entities when the heat pump reports a problem."""

from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.translation import async_get_translations

from .const import (
    CONF_NOTIFY_OFFLINE,
    CONF_NOTIFY_RESOLVED,
    CONF_NOTIFY_TARGETS,
    CONF_NOTIFY_WARNINGS,
    DOMAIN,
)
from .coordinator import AlthermaConfigEntry, AlthermaCoordinator
from .entity import as_bool, error_code, unit_device_info

_LOGGER = logging.getLogger(__name__)

ERROR, EMERGENCY, WARNING = "error", "emergency", "warning"
FLAGS = {
    ERROR: "UnitStatus/ErrorState",
    EMERGENCY: "UnitStatus/EmergencyState",
    WARNING: "UnitStatus/WarningState",
}
# The code may arrive a moment after the error flag
CODE_DELAY = 5
OFFLINE_DELAY = 600


def notification_store(hass: HomeAssistant, entry: AlthermaConfigEntry) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")


class AlthermaNotifier:
    """Sends one message per problem and remembers it across restarts."""

    def __init__(self, hass: HomeAssistant, entry: AlthermaConfigEntry, coordinator: AlthermaCoordinator) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = coordinator
        self.targets: list[str] = entry.options.get(CONF_NOTIFY_TARGETS, [])
        self._resolved: bool = entry.options.get(CONF_NOTIFY_RESOLVED, True)
        self._warnings: bool = entry.options.get(CONF_NOTIFY_WARNINGS, False)
        self._offline: bool = entry.options.get(CONF_NOTIFY_OFFLINE, False)
        self._store = notification_store(hass, entry)
        # What has been notified: {"units": {unit: {"flags": [...], "code": str}}, "offline": bool}
        self._sent: dict[str, Any] = {"units": {}, "offline": False}
        self._awaiting_code: set[str] = set()
        self._lock = asyncio.Lock()
        self._cancel_offline: CALLBACK_TYPE | None = None
        self._cancel_refresh: CALLBACK_TYPE | None = None
        self._send_failed = False

    async def async_start(self) -> None:
        if stored := await self._store.async_load():
            self._sent = stored
        # Wait for the start to finish, so that the notify entities are ready
        self.entry.async_on_unload(async_at_started(self.hass, self._started))
        self.entry.async_on_unload(self._cancel_timers)

    @callback
    def _started(self, _hass: HomeAssistant) -> None:
        self.entry.async_on_unload(self.coordinator.async_add_listener(self._updated))
        self._updated()

    @callback
    def _cancel_timers(self) -> None:
        for cancel in (self._cancel_offline, self._cancel_refresh):
            if cancel:
                cancel()
        self._cancel_offline = self._cancel_refresh = None

    @callback
    def _updated(self) -> None:
        if not self.coordinator.last_update_success:
            if self._offline and self.targets and not self._cancel_offline and not self._sent["offline"]:
                self._cancel_offline = async_call_later(self.hass, OFFLINE_DELAY, self._async_offline)
            return
        if self._cancel_offline:
            self._cancel_offline()
            self._cancel_offline = None
        self.entry.async_create_task(self.hass, self._async_check(), "altherma notifications")

    async def _async_offline(self, _now: datetime) -> None:
        self._cancel_offline = None
        async with self._lock:
            if await self._async_send("title_offline", await self._text("offline")):
                self._sent["offline"] = True
                await self._store.async_save(self._sent)

    async def _async_refresh(self, _now: datetime) -> None:
        self._cancel_refresh = None
        await self.coordinator.async_request_refresh()

    # ---------------------------------------------------------------- checks

    def _problems(self, unit: str) -> tuple[list[str], str] | None:
        """Active flags and error code of a unit, or None if they are not known."""
        value = self.coordinator.value
        if as_bool(value(f"{unit}/{FLAGS[ERROR]}")) is None:
            return None
        flags = [
            flag
            for flag, path in FLAGS.items()
            if as_bool(value(f"{unit}/{path}")) and (flag != WARNING or self._warnings)
        ]
        return flags, error_code(value(f"{unit}/Error"))

    def _unit_name(self, unit: str) -> str:
        return unit_device_info(self.coordinator, unit).name

    async def _async_check(self) -> None:
        """Compare the state of the units with what has already been notified."""
        async with self._lock:
            if not self.targets:
                # Forget, so that an active problem is sent once a device is chosen
                if self._sent["units"] or self._sent["offline"]:
                    self._sent = {"units": {}, "offline": False}
                    await self._store.async_save(self._sent)
                return

            if self._sent["offline"] and (
                not self._resolved or await self._async_send("title_online", await self._text("online"))
            ):
                self._sent["offline"] = False
                await self._store.async_save(self._sent)

            sent = self._sent["units"]
            alerts: dict[str, dict[str, Any]] = {}
            cleared: list[str] = []
            lines: list[str] = []
            severe = False
            for unit in self.coordinator.units:
                if (problems := self._problems(unit)) is None:
                    continue
                flags, code = problems
                old = sent.get(unit, {"flags": [], "code": ""})
                if not flags:
                    self._awaiting_code.discard(unit)
                    if old["flags"] == [WARNING] and not self._warnings:
                        del sent[unit]  # the option was turned off: nothing was resolved
                        await self._store.async_save(self._sent)
                    elif unit in sent:
                        cleared.append(unit)
                    continue
                if ERROR in flags and ERROR not in old["flags"] and not code and unit not in self._awaiting_code:
                    self._awaiting_code.add(unit)
                    if not self._cancel_refresh:
                        self._cancel_refresh = async_call_later(self.hass, CODE_DELAY, self._async_refresh)
                    continue
                if set(flags) - set(old["flags"]) or (code and code != old["code"]):
                    lines += await self._lines(unit, flags, code)
                    severe = severe or flags != [WARNING]
                    alerts[unit] = {"flags": flags, "code": code}
                elif flags != old["flags"]:
                    old["flags"] = flags
                    await self._store.async_save(self._sent)

            if alerts and await self._async_send("title_error" if severe else "title_warning", "\n".join(lines)):
                sent.update(alerts)
                await self._store.async_save(self._sent)

            if cleared:
                names = ", ".join(self._unit_name(unit) for unit in cleared)
                if not self._resolved or await self._async_send("title_resolved", await self._text("resolved", unit=names)):
                    for unit in cleared:
                        del sent[unit]
                    await self._store.async_save(self._sent)

    async def _lines(self, unit: str, flags: list[str], code: str) -> list[str]:
        name = self._unit_name(unit)
        lines = []
        if code:
            lines.append(await self._text("error_code", unit=name, code=code))
        elif ERROR in flags:
            lines.append(await self._text("error_without_code", unit=name))
        if EMERGENCY in flags:
            lines.append(await self._text("emergency", unit=name))
        if WARNING in flags:
            lines.append(await self._text("warning", unit=name))
        return lines

    # --------------------------------------------------------------- sending

    async def async_send_test(self) -> bool:
        return await self._async_send("title_test", await self._text("test"))

    async def _text(self, key: str, **placeholders: str) -> str:
        """Message in the language of Home Assistant."""
        texts = await async_get_translations(self.hass, self.hass.config.language, "common", {DOMAIN})
        return texts[f"component.{DOMAIN}.common.{key}"].format(**placeholders)

    async def _async_send(self, title_key: str, message: str) -> bool:
        """Send to every target. True if at least one took it; otherwise it is retried."""
        title = await self._text(title_key)
        delivered = False
        problems = []
        for target in self.targets:
            state = self.hass.states.get(target)
            if state is None or state.state == STATE_UNAVAILABLE:
                problems.append(f"{target} is not available")
                continue
            try:
                await self.hass.services.async_call(
                    "notify",
                    "send_message",
                    {"title": title, "message": message},
                    target={"entity_id": target},
                    blocking=True,
                )
                delivered = True
            except HomeAssistantError as err:
                problems.append(f"{target}: {err}")
        if problems and not self._send_failed:
            _LOGGER.warning("Could not send the notification: %s", "; ".join(problems))
        self._send_failed = bool(problems)
        return delivered
