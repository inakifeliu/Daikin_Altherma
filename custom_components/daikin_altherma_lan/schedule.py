"""Decoding of the adapter's DHW schedule strings.

A program looks like ``$NULL|1|1250,1;2300,0;,;,;1250,1;...``: name, active
flag, then 7 days x 4 action slots of ``HHMM,value`` (empty slots are ``,``).
"""

from __future__ import annotations

from typing import Any

from .const import WEEKDAYS

SLOTS_PER_DAY = 4


def fmt_time(hhmm: int | str) -> str:
    hhmm = int(hhmm)
    return f"{hhmm // 100:02d}:{hhmm % 100:02d}"


def parse_program(raw: str) -> dict[str, Any]:
    name, active, slots = (raw.split("|", 2) + ["", "", ""])[:3]
    actions = slots.split(";")
    days: dict[str, list[dict[str, Any]]] = {}
    for i, day in enumerate(WEEKDAYS):
        entries = []
        for slot in actions[i * SLOTS_PER_DAY : (i + 1) * SLOTS_PER_DAY]:
            start, _, value = slot.partition(",")
            if start:
                entries.append({"time": fmt_time(start), "value": int(value) if value.isdigit() else value})
        days[day] = entries
    return {
        "name": None if name in ("", "$NULL") else name,
        "active": active == "1",
        "days": days,
    }


def parse_programs(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, dict):
        return []
    return [parse_program(p) for p in value.get("data", []) if isinstance(p, str)]
