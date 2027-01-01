"""Entities, controls and polling."""

from unittest.mock import patch

from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.daikin_altherma_lan.diagnostics import async_get_config_entry_diagnostics

from .conftest import DOMAIN

MODES = ["heating", "cooling", "auto"]


async def call(hass, domain, service, entity_id, **data):
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)


async def test_devices_and_no_deprecations(hass, ids, caplog):
    entities, devices = er.async_get(hass), dr.async_get(hass)
    adapter_id = entities.async_get(ids["0_gateway_error"]).device_id
    for key in ("1_climate", "2_water_heater"):
        device = devices.async_get(entities.async_get(ids[key]).device_id)
        assert device.via_device_id == adapter_id
    messages = [r.getMessage() for r in caplog.get_records("setup")]
    assert messages
    assert not [m for m in messages if DOMAIN in m and ("deprecated" in m or "stop working" in m)]


async def test_temperatures(hass, ids):
    assert hass.states.get(ids["1_climate"]).attributes["current_temperature"] == 21.5
    tank = hass.states.get(ids["2_water_heater"]).attributes
    assert (tank["current_temperature"], tank["temperature"]) == (46, 48)
    await call(hass, "water_heater", "set_temperature", ids["2_water_heater"], temperature=50)
    assert hass.states.get(ids["2_water_heater"]).attributes["temperature"] == 50


async def test_power_switches(hass, adapter, ids):
    await call(hass, "switch", "turn_on", ids["1_power"])
    assert adapter.writes == [("1/Operation/Power", "on")]
    assert hass.states.get(ids["1_operation_mode"]).state == "heating"
    assert hass.states.get(ids["1_climate"]).state == "heat"
    assert hass.states.get(ids["2_dhw_power"]).state == "on"

    await call(hass, "switch", "turn_off", ids["2_dhw_power"])
    assert adapter.writes[1:] == [("2/Operation/Power", "standby")]
    assert hass.states.get(ids["2_water_heater"]).state == "off"
    assert hass.states.get(ids["1_power"]).state == "on"


async def test_mode_select_only_changes_mode(hass, adapter, ids):
    for option in ("cooling", "auto", "heating"):
        await call(hass, "select", "select_option", ids["1_operation_mode"], option=option)
        assert hass.states.get(ids["1_operation_mode"]).state == option
        assert hass.states.get(ids["1_power"]).state == "off"
    assert adapter.writes == [("1/Operation/OperationMode", o) for o in ("cooling", "auto", "heating")]


async def test_powerful_writes_numbers(hass, adapter, ids):
    await call(hass, "switch", "turn_on", ids["2_dhw_powerful"])
    await call(hass, "switch", "turn_off", ids["2_dhw_powerful"])
    assert adapter.writes == [("2/Operation/Powerful", 1), ("2/Operation/Powerful", 0)]


async def test_written_value_does_not_jump_back(hass, adapter, ids, poll):
    adapter.ignore_writes = True
    await call(hass, "switch", "turn_on", ids["1_power"])
    await poll()
    assert hass.states.get(ids["1_power"]).state == "on"
    # Never confirmed by the adapter: its value wins in the end
    with patch("custom_components.daikin_altherma_lan.coordinator.WRITE_GRACE", 0):
        await call(hass, "switch", "turn_on", ids["1_power"])
    await poll()
    assert hass.states.get(ids["1_power"]).state == "off"


async def test_change_on_the_unit_is_seen_after_a_write(hass, adapter, ids, poll):
    await call(hass, "switch", "turn_on", ids["1_power"])
    await poll()
    adapter.data["1/Operation/Power"] = "standby"
    await poll()
    assert hass.states.get(ids["1_power"]).state == "off"


async def test_static_values_are_read_once(hass, adapter, ids, poll):
    assert adapter.reads.count("1/UnitInfo/ModelNumber") == 1
    adapter.reads.clear()
    await poll()
    assert "1/Operation/Power" in adapter.reads and "1/Error" in adapter.reads
    static = ("UnitProfile", "UnitInfo", "UnitIdentifier", "Consumption", "PinCode")
    assert not [p for p in adapter.reads if any(s in p for s in static)]


async def test_brief_read_failure_keeps_value(hass, adapter, ids, poll):
    adapter.rsc["1/Sensor/IndoorTemperature"] = 5000
    await poll(2)
    assert hass.states.get(ids["1_indoor_temperature"]).state == "21.5"
    await poll()
    assert hass.states.get(ids["1_indoor_temperature"]).state == "unknown"
    adapter.rsc.clear()
    await poll()
    assert hass.states.get(ids["1_indoor_temperature"]).state == "21.5"


async def test_offline_and_back(hass, adapter, ids, poll):
    adapter.online = False
    await poll()
    assert hass.states.get(ids["1_power"]).state == "unavailable"
    adapter.online = True
    await poll()
    assert hass.states.get(ids["1_power"]).state == "off"


async def test_error_code_sensor(hass, adapter, ids, poll):
    assert hass.states.get(ids["1_error_code"]).state == "no_error"
    adapter.data["1/Error"] = "7H-01"
    await poll()
    assert hass.states.get(ids["1_error_code"]).state == "7H-01"


async def test_diagnostics_hide_private_data(hass, adapter, entry):
    dump = str(await async_get_config_entry_diagnostics(hass, entry))
    assert "BRP069A61" in dump
    for secret in ("SECRET", "1234", "192.0.2.1"):
        assert secret not in dump
    assert "1/ChildLock/PinCode" not in adapter.reads
