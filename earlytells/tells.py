"""Find tells in a team's older matches, then grade them on newer ones.

A tell is one ability cast from one callout early in an attacking round. It is only ever
found in the older matches. The number a coach should trust comes from the newer ones.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import comb

from .feed import Round
from .maps import callout, site_of

OLDER_SHARE = 0.6
MIN_SEEN = 8
MIN_RATE = 0.65
MAX_CHANCE = 0.05
MIN_LATER = 5
LEAD = 5.0
Signal = tuple[str, str]


@dataclass(slots=True)
class Tell:
    ability: str
    place: str
    site: str
    seen: int
    hits: int
    base: float
    chance: float
    later_seen: int
    later_hits: int
    later_base: float
    no_plant: int
    rounds: list[Round]

    @property
    def verdict(self) -> str:
        """Held means right more than half the time and better than the usual site rate."""
        if self.later_seen < MIN_LATER:
            return "unproven"
        rate = self.later_hits / self.later_seen
        if rate <= self.later_base:
            return "failed"
        return "held" if rate > 0.5 else "weak"


@dataclass(slots=True)
class Report:
    tells: list[Tell]
    older: int
    newer: int
    older_series: int
    newer_series: int
    base: dict[str, float]
    enough: bool


def signals(rnd: Round, window: float) -> set[Signal]:
    found = set()
    for cast in rnd.casts:
        if cast.side == "attacker" and cast.t <= window:
            place = callout(rnd.map, cast.x, cast.y)
            if place:
                found.add((cast.ability, place))
    return found


def outcome(rnd: Round) -> str | None:
    return site_of(rnd.map, *rnd.plant_xy) if rnd.plant_xy else None


def counted(rnd: Round, window: float) -> bool:
    """A plant right after the window is not a read, so those rounds are left out."""
    return rnd.plant_t is not None and rnd.plant_t > window + LEAD and outcome(rnd) is not None


def chance_of(seen: int, hits: int, base: float) -> float:
    """How often a team with no tell would still show this many hits or more."""
    return sum(comb(seen, k) * base**k * (1 - base) ** (seen - k) for k in range(hits, seen + 1))


def shares(rounds: list[Round]) -> dict[str, float]:
    sites = Counter(site for r in rounds if (site := outcome(r)))
    total = sum(sites.values())
    return {site: n / total for site, n in sorted(sites.items())} if total else {}


def split_series(rounds: list[Round]) -> tuple[set[str], set[str]]:
    order = list(dict.fromkeys(r.series for r in sorted(rounds, key=lambda r: (r.date, r.series))))
    cut = int(len(order) * OLDER_SHARE)
    return set(order[:cut]), set(order[cut:])


def report(rounds: list[Round], window: float) -> Report:
    """Tells for one team attacking on one map."""
    older_ids, newer_ids = split_series(rounds)
    planted = [r for r in rounds if counted(r, window)]
    older = [r for r in planted if r.series in older_ids]
    newer = [r for r in planted if r.series in newer_ids]
    base, later_base = shares(older), shares(newer)
    enough = len(older_ids) >= 2 and len(newer_ids) >= 1 and len(older) >= 20
    found: list[Tell] = []
    if enough:
        seen_in: dict[Signal, list[Round]] = defaultdict(list)
        for rnd in rounds:
            for signal in signals(rnd, window):
                seen_in[signal].append(rnd)
        for (ability, place), where in seen_in.items():
            tell = grade(ability, place, where, older_ids, base, later_base, window)
            if tell:
                found.append(tell)
    rank = {"held": 0, "unproven": 1, "weak": 2, "failed": 3}
    found.sort(key=lambda t: (rank[t.verdict], t.chance, t.ability, t.place))
    return Report(found, len(older), len(newer), len(older_ids), len(newer_ids), shares(planted), enough)


def grade(ability, place, where, older_ids, base, later_base, window) -> Tell | None:
    old = [site for r in where if r.series in older_ids and counted(r, window) and (site := outcome(r))]
    if len(old) < MIN_SEEN:
        return None
    # Ties go to the first site in the alphabet, so the same data always gives the same sheet.
    site, hits = min(Counter(old).items(), key=lambda pair: (-pair[1], pair[0]))
    chance = chance_of(len(old), hits, base[site])
    if hits / len(old) < MIN_RATE or chance > MAX_CHANCE:
        return None
    new = [outcome(r) for r in where if r.series not in older_ids and counted(r, window)]
    return Tell(
        ability, place, site, len(old), hits, base[site], chance, len(new), new.count(site),
        later_base.get(site, 0.0), sum(r.plant_t is None for r in where), where,
    )


def scorecard(by_team_map: dict[tuple[str, str], list[Round]], window: float) -> dict:
    """The honest total: every tell found anywhere, graded only on newer matches."""
    total = Counter()
    expected = 0.0
    for rounds in by_team_map.values():
        result = report(rounds, window)
        total["pairs"] += 1
        total["enough"] += result.enough
        total["with_tells"] += bool(result.tells)
        for tell in result.tells:
            total["tells"] += 1
            total[tell.verdict] += 1
            total["old_seen"] += tell.seen
            total["old_hits"] += tell.hits
            total["new_seen"] += tell.later_seen
            total["new_hits"] += tell.later_hits
            expected += tell.later_seen * tell.later_base
    keys = ("pairs", "enough", "with_tells", "tells", "held", "weak", "failed", "unproven", "old_seen", "old_hits", "new_seen", "new_hits")
    return {k: total[k] for k in keys} | {"new_expected": round(expected, 1)}
