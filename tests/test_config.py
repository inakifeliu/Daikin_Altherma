"""Config, reconfigure and options flows, and setup failures."""

import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState

from .conftest import DOMAIN, PHONE, UID


async def test_user_flow(hass, adapter):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    bad = await hass.config_entries.flow.async_configure(flow["flow_id"], {"host": "127.0.0.1:1"})
    assert bad["errors"] == {"base": "cannot_connect"}
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {"host": adapter.host})
    await hass.async_block_till_done()
    assert done["type"] == "create_entry"
    assert done["result"].unique_id == UID
    assert await hass.config_entries.async_unload(done["result"].entry_id)


async def test_reconfigure(hass, adapter):
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "127.0.0.1:1"}, unique_id=UID)
    entry.add_to_hass(hass)
    flow = await entry.start_reconfigure_flow(hass)
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {"host": adapter.host})
    await hass.async_block_till_done()
    assert done["reason"] == "reconfigure_successful"
    assert entry.data["host"] == adapter.host
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_reconfigure_refuses_another_adapter(hass, adapter):
    entry = MockConfigEntry(domain=DOMAIN, data={"host": "127.0.0.1:1"}, unique_id="11:22:33:44:55:66")
    entry.add_to_hass(hass)
    flow = await entry.start_reconfigure_flow(hass)
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {"host": adapter.host})
    assert done["reason"] == "wrong_device"
    assert entry.data["host"] == "127.0.0.1:1"


async def test_options_are_applied(hass, entry):
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    done = await hass.config_entries.options.async_configure(
        flow["flow_id"],
        {
            "notify_targets": [PHONE],
            "notify_resolved": True,
            "notify_warnings": False,
            "notify_offline": False,
            "scan_interval": 60,
        },
    )
    await hass.async_block_till_done()
    assert done["type"] == "create_entry"
    assert entry.runtime_data.update_interval.total_seconds() == 60
    assert entry.runtime_data.notifier.targets == [PHONE]


@pytest.mark.parametrize("path", ["1/Operation", "1/UnitProfile"])
async def test_setup_is_retried_if_the_tree_is_incomplete(hass, adapter, path):
    adapter.rsc[path] = 5000
    entry = MockConfigEntry(domain=DOMAIN, data={"host": adapter.host}, unique_id=UID)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    adapter.rsc.clear()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
