"""Async client for the Daikin BRP069A61/A62 LAN adapter (oneM2M over websocket).

This module has no Home Assistant dependency so it can be tested standalone.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any
from uuid import uuid4

import aiohttp

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = 10
ROOT = "/[0]"
MNAE = f"{ROOT}/MNAE"

OP_CREATE = 1
OP_RETRIEVE = 2
OP_UPDATE = 3

RSC_OK = (2000, 2001, 2004)
# The container does not exist or is empty, or the adapter denies access to it
RSC_ABSENT = (4004, 4103)


class AlthermaError(Exception):
    """Generic gateway error."""


class AlthermaConnectionError(AlthermaError):
    """The gateway could not be reached."""


def _parse_con(con: Any) -> Any:
    """Return content as native value; JSON objects stored as strings are decoded."""
    if isinstance(con, str) and con[:1] in ("{", "["):
        try:
            return json.loads(con)
        except ValueError:
            return con
    return con


class AlthermaClient:
    """Minimal oneM2M client for the Daikin LAN adapter."""

    def __init__(self, session: aiohttp.ClientSession, host: str) -> None:
        self._session = session
        self.host = host
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._lock = asyncio.Lock()

    @property
    def url(self) -> str:
        return f"ws://{self.host}/mca"

    async def close(self) -> None:
        if self._ws is not None and not self._ws.closed:
            await self._ws.close()
        self._ws = None

    async def _ensure_connected(self) -> aiohttp.ClientWebSocketResponse:
        if self._ws is None or self._ws.closed:
            self._ws = await self._session.ws_connect(
                self.url, timeout=aiohttp.ClientWSTimeout(ws_close=REQUEST_TIMEOUT)
            )
        return self._ws

    async def request(self, to: str, op: int = OP_RETRIEVE, **extra: Any) -> dict:
        """Send one request and wait for the matching response."""
        async with self._lock:
            last_err: Exception | None = None
            for _ in range(2):
                rqi = uuid4().hex[:10]
                body = {"m2m:rqp": {"fr": "/ha", "rqi": rqi, "op": op, "to": to, **extra}}
                try:
                    async with asyncio.timeout(REQUEST_TIMEOUT):
                        ws = await self._ensure_connected()
                        await ws.send_str(json.dumps(body))
                        while True:
                            msg = await ws.receive()
                            if msg.type != aiohttp.WSMsgType.TEXT or not msg.data:
                                raise AlthermaConnectionError(f"websocket closed ({msg.type})")
                            data = json.loads(msg.data)
                            rsp = data.get("m2m:rsp", data)
                            if rsp.get("rqi") == rqi:
                                return rsp
                except (aiohttp.ClientError, TimeoutError, AlthermaConnectionError, ValueError) as err:
                    _LOGGER.debug("Request to %s failed (%s), reconnecting", to, repr(err))
                    last_err = err
                    await self.close()
            raise AlthermaConnectionError(f"{to}: {last_err!r}") from last_err

    # ------------------------------------------------------------------ reads

    async def get_latest(self, path: str) -> Any:
        """Return the latest content of a container under MNAE, or None if empty."""
        rsp = await self.request(f"{MNAE}/{path}/la")
        if rsp.get("rsc") in RSC_ABSENT:
            return None
        if rsp.get("rsc") != 2000:
            raise AlthermaError(f"Reading {path} failed: rsc={rsp.get('rsc')}")
        cin = rsp.get("pc", {}).get("m2m:cin")
        return _parse_con(cin.get("con")) if cin else None

    async def get_device_info(self) -> dict:
        info: dict[str, Any] = {}
        rsp = await self.request(f"{ROOT}/MNCSE-node/deviceInfo")
        info.update(rsp.get("pc", {}).get("m2m:dvi", {}))
        rsp = await self.request(f"{ROOT}/MNCSE-node/firmware")
        fw = rsp.get("pc", {}).get("m2m:fwr", {})
        info["firmware"] = fw.get("vr")
        info["firmware_update"] = fw.get("ud")
        return info

    async def discover(self) -> tuple[dict[str, str], list[str]]:
        """Walk the MNAE tree.

        Returns ({unit: label}, [leaf container paths relative to MNAE]).
        Raises when a node fails, so a half-read tree is never used.
        """
        units: dict[str, str] = {}
        leaves: list[str] = []

        async def walk(rel: str) -> None:
            rsp = await self.request(f"{MNAE}/{rel}" if rel else MNAE, rcn=4)
            if rel and rsp.get("rsc") in RSC_ABSENT:
                return
            if rsp.get("rsc") != 2000:
                raise AlthermaError(f"Discovering {rel or 'MNAE'} failed: rsc={rsp.get('rsc')}")
            node = next(iter(rsp.get("pc", {}).values()), {})
            if rel and "/" not in rel:
                units[rel] = node.get("lbl", "")
            kids = [c["rn"] for c in node.get("m2m:cnt", [])]
            if rel and not kids:
                leaves.append(rel)
            for kid in kids:
                await walk(f"{rel}/{kid}" if rel else kid)

        await walk("")
        if not units:
            raise AlthermaError("The adapter reports no units")
        return units, leaves

    async def fetch(self, paths: list[str]) -> dict[str, Any]:
        """Read several containers; the ones that fail are left out of the result."""
        values: dict[str, Any] = {}
        for path in paths:
            try:
                values[path] = await self.get_latest(path)
            except AlthermaConnectionError:
                raise
            except AlthermaError as err:
                _LOGGER.debug("%s", err)
        return values

    # ----------------------------------------------------------------- writes

    async def set_value(self, path: str, value: Any) -> None:
        """Write a new content instance to a container under MNAE."""
        if isinstance(value, (dict, list)):
            value = json.dumps(value, separators=(",", ":"))
        rsp = await self.request(
            f"{MNAE}/{path}",
            op=OP_CREATE,
            ty=4,
            pc={"m2m:cin": {"con": value, "cnf": "text/plain:0"}},
        )
        if rsp.get("rsc") not in RSC_OK:
            raise AlthermaError(f"Writing {value!r} to {path} failed: rsc={rsp.get('rsc')}")

    async def reboot(self) -> None:
        rsp = await self.request(
            f"{ROOT}/MNCSE-node/reboot", op=OP_UPDATE, pc={"m2m:rbo": {"rbo": True}}
        )
        if rsp.get("rsc") not in RSC_OK:
            raise AlthermaError(f"Reboot failed: rsc={rsp.get('rsc')}")
