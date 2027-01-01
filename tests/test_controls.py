"""Load the integration in Home Assistant with a fake adapter."""

import json
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.daikin_altherma_lan import AlthermaClient

DOMAIN = "daikin_altherma_lan"
UID = "aa:bb:cc:dd:ee:ff"

UNITS = {"0": "function/Adapter", "1": "function/SpaceHeating", "2": "function/DomesticHotWaterTank"}
MODES = ["heating", "cooling", "auto"]


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    return


@pytest.fixture
def adapter():
    """State of the fake adapter; `writes` records what was sent to it."""
    return {
        "writes": [],
        "data": {
            "0/UnitStatus/ErrorState": 0,
            "1/UnitProfile": {"Operation": {"Power": ["on", "standby"], "OperationMode": MODES}},
            "1/Operation/Power": "standby",
            "1/Operation/OperationMode": "heating",
            "1/Sensor/IndoorTemperature": 21.5,
            "1/Holiday/HolidayState": 0,
            "2/UnitProfile": {"Operation": {"Power": ["on", "standby"]}},
            "2/Operation/Power": "on",
            "2/Operation/Powerful": 0,
            "2/Operation/TargetTemperature": 48.0,
            "2/Sensor/TankTemperature": 46.0,
        },
    }


@pytest.fixture
async def ids(hass, adapter):
    """Set up the integration and return entity ids by unique id suffix."""

    async def discover(self):
        return UNITS, list(adapter["data"])

    async def info(self):
        return {"man": "Daikin", "mod": "BRP069A61"}

    async def fetch(self, paths):
        return dict(adapter["data"])

    async def set_value(self, path, value):
        json.dumps(value)
        adapter["writes"].append((path, value))
        adapter["data"][path] = value

    with (
        patch.object(AlthermaClient, "discover", discover),
        patch.object(AlthermaClient, "get_device_info", info),
        patch.object(AlthermaClient, "fetch", fetch),
        patch.object(AlthermaClient, "set_value", set_value),
    ):
        entry = MockConfigEntry(domain=DOMAIN, data={"host": "adapter.test"}, unique_id=UID)
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        entries = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        yield {e.unique_id.removeprefix(f"{UID}_"): e.entity_id for e in entries}
        assert await hass.config_entries.async_unload(entry.entry_id)


async def call(hass, domain, service, entity_id, **data):
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)


async def test_units_link_to_adapter(hass, ids, caplog):
    entities, devices = er.async_get(hass), dr.async_get(hass)
    adapter_id = entities.async_get(ids["0_gateway_error"]).device_id
    assert devices.async_get(adapter_id).via_device_id is None
    for key in ("1_climate", "2_water_heater"):
        device = devices.async_get(entities.async_get(ids[key]).device_id)
        assert device.via_device_id == adapter_id
    messages = [record.getMessage() for record in caplog.get_records("setup")]
    assert messages
    assert not [m for m in messages if "via_device" in m]


async def test_power_switch_only_changes_power(hass, adapter, ids):
    power, mode, climate = ids["1_power"], ids["1_operation_mode"], ids["1_climate"]
    assert hass.states.get(power).state == "off"

    await call(hass, "switch", "turn_on", power)
    assert adapter["writes"] == [("1/Operation/Power", "on")]
    assert hass.states.get(power).state == "on"
    assert hass.states.get(mode).state == "heating"
    assert hass.states.get(climate).state == "heat"

    await call(hass, "switch", "turn_off", power)
    assert adapter["writes"][-1] == ("1/Operation/Power", "standby")
    assert hass.states.get(power).state == "off"
    assert hass.states.get(climate).state == "off"


async def test_mode_select_only_changes_mode(hass, adapter, ids):
    power, mode = ids["1_power"], ids["1_operation_mode"]
    assert hass.states.get(mode).attributes["options"] == MODES

    for option in ("cooling", "auto", "heating"):
        await call(hass, "select", "select_option", mode, option=option)
        assert adapter["writes"][-1] == ("1/Operation/OperationMode", option)
        assert hass.states.get(mode).state == option
        assert hass.states.get(power).state == "off"
    assert len(adapter["writes"]) == 3


async def test_powerful_still_writes_numbers(hass, adapter, ids):
    await call(hass, "switch", "turn_on", ids["2_dhw_powerful"])
    await call(hass, "switch", "turn_off", ids["2_dhw_powerful"])
    assert adapter["writes"] == [("2/Operation/Powerful", 1), ("2/Operation/Powerful", 0)]
