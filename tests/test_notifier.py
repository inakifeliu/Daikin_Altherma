"""Messages sent to the phone."""

from datetime import timedelta

import pytest
from pytest_homeassistant.common import async_fire_time_changed

from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .conftest import PHONE


@pytest.fixture
def options():
    return {"notify_targets": [PHONE]}


@pytest.fixture(autouse=True)
def _phone_first(phone):
    return


def bodies(phone):
    return [(c.data["title"], c.data["message"]) for c in phone]


def fail(adapter, unit="1", code="7H-01", flag="ErrorState"):
    adapter.data[f"{unit}/UnitStatus/{flag}"] = 1
    adapter.data[f"{unit}/Error"] = code


def clear(adapter, unit="1"):
    for flag in ("ErrorState", "EmergencyState", "WarningState"):
        adapter.data[f"{unit}/UnitStatus/{flag}"] = 0
    adapter.data[f"{unit}/Error"] = ""


async def advance(hass, seconds):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_error_is_sent_once_and_then_resolved(hass, phone, adapter, poll):
    await poll()
    assert not phone
    fail(adapter)
    await poll(3)
    assert bodies(phone) == [("Heat pump error", "Clima: error code 7H-01")]
    assert phone[0].data["entity_id"] == PHONE
    fail(adapter, code="U4")
    await poll(2)
    assert bodies(phone)[1:] == [("Heat pump error", "Clima: error code U4")]
    clear(adapter)
    await poll(2)
    assert bodies(phone)[2:] == [("Heat pump error resolved", "Clima: there are no more errors.")]


async def test_same_error_on_two_units_is_one_message(phone, adapter, poll):
    fail(adapter, "1")
    fail(adapter, "2")
    await poll()
    assert len(phone) == 1
    assert set(phone[0].data["message"].split("\n")) == {"Clima: error code 7H-01", "ACS: error code 7H-01"}


async def test_waits_for_a_late_code(hass, phone, adapter, poll):
    fail(adapter, code="")
    await poll()
    assert not phone
    adapter.data["1/Error"] = "7H-01"
    await poll()
    assert bodies(phone) == [("Heat pump error", "Clima: error code 7H-01")]


async def test_error_without_code(hass, phone, adapter, poll):
    fail(adapter, code="")
    await poll(3)
    assert bodies(phone) == [("Heat pump error", "Clima: error without a code")]


async def test_emergency(phone, adapter, poll):
    fail(adapter, "2", code="", flag="EmergencyState")
    await poll(2)
    assert bodies(phone) == [("Heat pump error", "ACS: emergency state")]


async def test_warnings_are_off_by_default(phone, adapter, poll):
    fail(adapter, code="", flag="WarningState")
    await poll(2)
    assert not phone


async def test_remembered_after_a_restart(hass, phone, adapter, entry, poll):
    fail(adapter)
    await poll()
    assert len(phone) == 1
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(phone) == 1
    clear(adapter)
    await poll()
    assert len(phone) == 2


async def test_unknown_state_is_not_resolved(phone, adapter, poll):
    fail(adapter)
    await poll()
    adapter.rsc["1/UnitStatus/ErrorState"] = 5000
    await poll(5)
    assert len(phone) == 1


async def test_retried_while_the_phone_is_unavailable(hass, phone, adapter, poll):
    hass.states.async_set(PHONE, "unavailable")
    fail(adapter)
    await poll(2)
    assert not phone
    hass.states.async_set(PHONE, "unknown")
    await poll(2)
    assert len(phone) == 1


async def test_message_language(hass, phone, adapter, poll):
    hass.config.language = "ca"
    fail(adapter)
    await poll()
    assert bodies(phone) == [("Error a l'aerotèrmia", "Clima: codi d'error 7H-01")]


async def test_button(hass, phone, ids):
    await hass.services.async_call("button", "press", {"entity_id": ids["0_test_notification"]}, blocking=True)
    assert bodies(phone)[0][0] == "Heat pump test"


class TestOptions:
    @pytest.fixture
    def options(self):
        return {
            "notify_targets": [PHONE], "notify_resolved": False, "notify_warnings": True, "notify_offline": True,
        }

    async def test_warning_and_no_resolved_message(self, phone, adapter, poll):
        fail(adapter, code="", flag="WarningState")
        await poll(2)
        assert bodies(phone) == [("Heat pump warning", "Clima: heat pump warning")]
        clear(adapter)
        await poll()
        fail(adapter, code="", flag="WarningState")
        await poll()
        assert len(phone) == 2

    async def test_offline(self, hass, phone, adapter, poll):
        adapter.online = False
        await poll()
        await advance(hass, 300)
        assert not phone
        await advance(hass, 601)
        assert [title for title, _ in bodies(phone)] == ["Heat pump offline"]

    async def test_short_cut_is_not_sent(self, hass, phone, adapter, poll):
        adapter.online = False
        await poll()
        adapter.online = True
        await poll()
        await advance(hass, 700)
        assert not phone


class TestNoDevice:
    @pytest.fixture
    def options(self):
        return {}

    async def test_nothing_is_sent(self, hass, phone, adapter, ids, poll):
        fail(adapter)
        await poll(2)
        assert not phone
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call("button", "press", {"entity_id": ids["0_test_notification"]}, blocking=True)
