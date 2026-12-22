"""Read GRID series feeds and boil each round down to what a coach needs.

A round keeps the attackers' and defenders' early ability casts, the bomb plant and the winner.
Everything else in the feed is skipped before it is parsed, which is what makes a full pass quick.
"""

from __future__ import annotations

import csv
import os
import pickle
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import orjson
import zstandard

CACHE_VERSION = 3
KEEP_SECONDS = 40.0
WANTED = (
    b'"player-used-ability"',
    b'"round-ended-freezetime"',
    b'"player-completed-plantBomb"',
    b'"team-won-round"',
)


@dataclass(slots=True)
class Cast:
    t: float
    player: str
    side: str
    ability: str
    x: float
    y: float


@dataclass(slots=True)
class Round:
    series: str
    date: str
    event: str
    game: str
    map: str
    number: int
    attackers: str
    defenders: str
    casts: list[Cast] = field(default_factory=list)
    plant_t: float | None = None
    plant_xy: tuple[float, float] | None = None
    winner: str | None = None


def seconds(stamp: str) -> float:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def read_lines(path: Path) -> Iterator[bytes]:
    with open(path, "rb") as handle:
        reader = zstandard.ZstdDecompressor().stream_reader(handle)
        rest = b""
        while chunk := reader.read(1 << 20):
            *whole, rest = (rest + chunk).split(b"\n")
            yield from whole
        if rest:
            yield rest


def cast_positions(path: Path) -> dict[str, tuple[float, float]]:
    """Exact caster position per GRID event id, from the ability supplement."""
    found = {}
    if path.is_file():
        for line in read_lines(path):
            if not line.strip():
                continue
            row = orjson.loads(line)
            spot: dict[str, float] | None = (row.get("interpolated") or {}).get("position")
            if spot and row.get("grid_event_id"):
                found[row["grid_event_id"]] = (spot["x"], spot["y"])
    return found


def feed_position(actor: dict) -> tuple[float, float] | None:
    spot: dict[str, float] | None = (actor.get("game") or {}).get("position")
    return (spot["x"], spot["y"]) if spot else None


def read_series(data_dir: Path, row: dict[str, str], valid_games: set[str]) -> list[Round]:
    """All rounds of one series. Maps that were abandoned and rolled back are dropped."""
    positions = cast_positions(data_dir / row["ability_supplement"]) if row["ability_supplement"] else {}
    rounds: list[Round] = []
    current: Round | None = None
    start = 0.0
    for line in read_lines(data_dir / row["file"]):
        if not any(key in line for key in WANTED):
            continue
        envelope = orjson.loads(line)
        now = seconds(envelope["occurredAt"])
        for event in envelope["events"]:
            kind, actor = event["type"], event["actor"].get("state") or {}
            if kind == "round-ended-freezetime":
                current, start = open_round(row, event, valid_games), now
                if current:
                    rounds.append(current)
            elif current is None:
                continue
            elif kind == "player-used-ability":
                spot = positions.get(event["id"]) or feed_position(actor)
                if spot and now - start <= KEEP_SECONDS and actor.get("side"):
                    current.casts.append(
                        Cast(round(now - start, 2), event["actor"]["id"], actor["side"], event["target"]["id"], *spot)
                    )
            elif kind == "player-completed-plantBomb" and current.plant_t is None:
                current.plant_t, current.plant_xy = round(now - start, 2), feed_position(actor)
            elif kind == "team-won-round":
                current.winner, current = event["actor"]["id"], None
    return rounds


def open_round(row: dict[str, str], event: dict, valid_games: set[str]) -> Round | None:
    live = [g for g in event["seriesState"]["games"] if g.get("started") and not g.get("finished")]
    sides = {t.get("side"): t["id"] for t in event["actor"]["state"].get("teams", [])}
    if not live or live[-1]["id"] not in valid_games or not {"attacker", "defender"} <= sides.keys():
        return None
    game = live[-1]
    return Round(
        series=row["series_id"],
        date=row["scheduled_start"],
        event=row["event"],
        game=game["id"],
        map=(game.get("map") or {}).get("name", "").lower(),
        number=int(event["actor"]["id"].rsplit("-", 1)[-1]),
        attackers=sides["attacker"],
        defenders=sides["defender"],
    )


def rows(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@dataclass
class Names:
    teams: dict[str, str]
    players: dict[str, str]
    agents: dict[tuple[str, str], str]


def read_names(data_dir: Path) -> Names:
    meta = data_dir / "meta"
    return Names(
        teams={r["team_id"]: r["name"] for r in rows(meta / "teams.csv") if r["title"] == "val"},
        players={r["player_id"]: r["name"] for r in rows(meta / "players.csv") if r["title"] == "val"},
        agents={(r["game_id"], r["player_id"]): r["character_name"] for r in rows(meta / "rosters.csv") if r["title"] == "val"},
    )


def load_rounds(data_dir: Path, cache_dir: Path, workers: int | None = None, say=print) -> list[Round]:
    """Every round in the data set, oldest series first. The first run builds a local cache."""
    index = [r for r in rows(data_dir / "val" / "series.csv") if (data_dir / r["file"]).is_file()]
    stamp = (CACHE_VERSION, len(index), max((r["scheduled_start"] for r in index), default=""))
    cache = cache_dir / "rounds.pickle"
    if cache.is_file():
        saved, rounds = pickle.loads(cache.read_bytes())
        if saved == stamp:
            return rounds
    valid = {
        g["game_id"] for g in rows(data_dir / "meta" / "games.csv") if g["title"] == "val" and g["session_valid"].lower() == "true"
    }
    say(f"Reading {len(index)} series. This happens once and takes a few minutes.")
    rounds: list[Round] = []
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    size = len(index)
    if workers == 1:
        batches = (read_series(data_dir, r, valid) for r in index)
        rounds = collect(batches, size, say)
    else:
        with ProcessPoolExecutor(workers) as pool:
            batches = pool.map(read_series, [data_dir] * size, index, [valid] * size, chunksize=4)
            rounds = collect(batches, size, say)
    rounds.sort(key=lambda r: (r.date, r.series, r.game, r.number))
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(pickle.dumps((stamp, rounds), protocol=pickle.HIGHEST_PROTOCOL))
    return rounds


def collect(batches, size: int, say) -> list[Round]:
    rounds: list[Round] = []
    for done, batch in enumerate(batches, 1):
        rounds.extend(batch)
        if done % 100 == 0:
            say(f"  {done} of {size}")
    return rounds
