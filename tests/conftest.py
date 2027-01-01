"""A fake adapter that speaks the real protocol over a local websocket."""

from copy import deepcopy
import json

from aiohttp import WSMsgType, web
from aiohttp.test_utils import TestServer
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_mock_service

from homeassistant.helpers import entity_registry as er

DOMAIN = "daikin_altherma_lan"
UID = "aa:bb:cc:dd:ee:ff"
ROOT = "/[0]/MNAE"
PHONE = "notify.phone"

UNITS = {"0": "function/Adapter", "1": "function/SpaceHeating", "2": "function/DomesticHotWaterTank"}
OK = {"ErrorState": 0, "EmergencyState": 0, "WarningState": 0}
DATA = {
    "0/UnitProfile": {},
    "0/UnitStatus/ErrorState": 0,
    "0/Error": "",
    "0/NetworkSettings": {"data": {"mac": UID, "ip": "192.0.2.1"}},
    "1/UnitProfile": {"Operation": {"Power": ["on", "standby"], "OperationMode": ["heating", "cooling", "auto"]}},
    "1/UnitIdentifier/Name": "Clima",
    "1/UnitInfo/ModelNumber": "TEST",
    "1/UnitInfo/SerialNumber": "SECRET-SERIAL",
    **{f"1/UnitStatus/{k}": v for k, v in OK.items()},
    "1/Error": "",
    "1/Operation/Power": "standby",
    "1/Operation/OperationMode": "heating",
    "1/Sensor/IndoorTemperature": 21.5,
    "1/ChildLock/PinCode": "1234",
    "1/Consumption": None,
    "2/UnitProfile": {"Operation": {"Power": ["on", "standby"]}},
    "2/UnitIdentifier/Name": "ACS",
    **{f"2/UnitStatus/{k}": v for k, v in OK.items()},
    "2/Error": "",
    "2/Operation/Power": "on",
    "2/Operation/Powerful": 0,
    "2/Operation/TargetTemperature": 48.0,
    "2/Sensor/TankTemperature": 46.0,
}


class FakeAdapter:
    def __init__(self):
        self.data = deepcopy(DATA)
        self.reads = []
        self.writes = []
        self.rsc = {}  # path -> response code to force
        self.ignore_writes = False  # accept writes but keep reporting the old value
        self.online = True
        self.host = None

    def _tree(self, rel):
        prefix = f"{rel}/" if rel else ""
        kids = dict.fromkeys(p[len(prefix) :].split("/")[0] for p in self.data if p.startswith(prefix))
        node = {"rn": rel.rsplit("/", 1)[-1], "lbl": UNITS.get(rel, "")}
        if kids:
            node["m2m:cnt"] = [{"rn": kid} for kid in kids]
        return {"m2m:cnt": node}

    def respond(self, rqp):
        to = rqp["to"]
        if to.endswith("/deviceInfo"):
            return 2000, {"m2m:dvi": {"man": "Daikin", "mod": "BRP069A61", "dlb": "SECRET-LABEL"}}
        if to.endswith("/firmware"):
            return 2000, {"m2m:fwr": {"vr": "1"}}
        rel = to.removeprefix(ROOT).strip("/")
        if rqp["op"] == 1:
            value = rqp["pc"]["m2m:cin"]["con"]
            self.writes.append((rel, value))
            if not self.ignore_writes:
                self.data[rel] = value
            return 2001, None
        if rel.endswith("/la"):
            rel = rel.removesuffix("/la")
            self.reads.append(rel)
            if rel in self.rsc:
                return self.rsc[rel], None
            if self.data.get(rel) is None:
                return 4004, None
            value = self.data[rel]
            return 2000, {"m2m:cin": {"con": json.dumps(value) if isinstance(value, dict) else value}}
        if rel in self.rsc:
            return self.rsc[rel], None
        return 2000, self._tree(rel)

    async def handle(self, request):
        if not self.online:
            raise web.HTTPServiceUnavailable
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for msg in ws:
            if msg.type != WSMsgType.TEXT or not self.online:
                break
            rqp = json.loads(msg.data)["m2m:rqp"]
            rsc, pc = self.respond(rqp)
            rsp = {"rqi": rqp["rqi"], "rsc": rsc} | ({"pc": pc} if pc else {})
            await ws.send_str(json.dumps({"m2m:rsp": rsp}))
        return ws


@pytest.fixture(autouse=True)
def _local_sockets(socket_enabled):
    return


@pytest.fixture
async def adapter(hass):
    fake = FakeAdapter()
    app = web.Application()
    app.router.add_get("/mca", fake.handle)
    server = TestServer(app, host="127.0.0.1")
    await server.start_server()
    fake.host = f"127.0.0.1:{server.port}"
    yield fake
    await server.close()


@pytest.fixture
def phone(hass):
    """A phone in Home Assistant; returns the messages it was sent."""
    hass.states.async_set(PHONE, "unknown")
    return async_mock_service(hass, "notify", "send_message")


@pytest.fixture
def options():
    return {}


@pytest.fixture
async def entry(hass, adapter, options):
    entry = MockConfigEntry(domain=DOMAIN, data={"host": adapter.host}, options=options, unique_id=UID)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    yield entry
    if entry.state.recoverable:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


@pytest.fixture
def ids(hass, entry):
    """Entity ids by unique id suffix."""
    entries = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    return {e.unique_id.removeprefix(f"{UID}_"): e.entity_id for e in entries}


@pytest.fixture
def poll(hass, entry):
    async def _poll(times=1):
        for _ in range(times):
            await entry.runtime_data.async_refresh()
            await hass.async_block_till_done()

    return _poll
