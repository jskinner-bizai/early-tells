"""Turn positions into the names coaches use.

Callout names and coordinates come from the community project valorant-api.com. A position
belongs to its nearest callout, which matches how players describe where someone was.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

SITE_REACH = 3000.0
CALLOUTS: dict[str, list[tuple[str, float, float]]] = {
    name: [(label, x, y) for label, x, y in rows]
    for name, rows in json.loads((Path(__file__).parent / "callouts.json").read_text(encoding="utf-8")).items()
}


def distance2(x: float, y: float, row: tuple[str, float, float]) -> float:
    return (row[1] - x) ** 2 + (row[2] - y) ** 2


@cache
def sites(map_name: str) -> list[tuple[str, float, float]]:
    return [(label.split()[0], x, y) for label, x, y in CALLOUTS.get(map_name, []) if label.endswith(" Site")]


@cache
def callout(map_name: str, x: float, y: float) -> str | None:
    rows = CALLOUTS.get(map_name)
    return min(rows, key=lambda row: distance2(x, y, row))[0] if rows else None


def site_of(map_name: str, x: float, y: float) -> str | None:
    """The site a bomb was planted on, or None when the position is nowhere near one."""
    options = sites(map_name)
    if not options:
        return None
    best = min(options, key=lambda row: distance2(x, y, row))
    return best[0] if distance2(x, y, best) <= SITE_REACH**2 else None
