"""Builds a tiny made-up data set in the same shape as the real one. No match data is stored here."""

import csv
import json
from datetime import UTC, datetime, timedelta

import pytest
import zstandard

RED, BLUE = "100", "200"
SPOTS = {"A Main": (5322, -4710), "B Main": (-1984, -5841), "A": (6154, -6626), "B": (-2344, -7549)}


def write(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(zstandard.compress("\n".join(json.dumps(x) for x in lines).encode()))


def table(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        out = csv.DictWriter(handle, rows[0].keys())
        out.writeheader()
        out.writerows(rows)


class Feed:
    def __init__(self, series, day):
        self.series, self.now, self.lines, self.casts = series, datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=day), [], []

    def add(self, kind, actor, target=None, state=None, after=0.0):
        stamp = (self.now + timedelta(seconds=after)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        event = {"id": f"{self.series}-{len(self.lines)}", "type": kind, "actor": actor, "target": target or {}, "seriesState": state or {}}
        self.lines.append({"occurredAt": stamp, "events": [event]})
        return event["id"]

    def round(self, game, number, casts=(), plant=None, attackers=RED, map_name="ascent"):
        """casts: (seconds, ability, place, side). plant: (seconds, site) or None."""
        defenders = BLUE if attackers == RED else RED
        teams = [{"id": attackers, "side": "attacker"}, {"id": defenders, "side": "defender"}]
        games = [{"id": game, "started": True, "finished": False, "map": {"name": map_name}}]
        self.add("round-ended-freezetime", {"id": f"round-{number}", "state": {"teams": teams}}, state={"games": games})
        for after, ability, place, side in casts:
            x, y = SPOTS[place]
            state = {"side": side, "teamId": attackers, "game": {"position": {"x": 0, "y": 0}}}
            key = self.add("player-used-ability", {"id": "p1", "state": state}, {"id": ability}, after=after)
            self.casts.append({"grid_event_id": key, "interpolated": {"position": {"x": x, "y": y, "z": 0}}})
        if plant:
            x, y = SPOTS[plant[1]]
            self.add("player-completed-plantBomb", {"id": "p1", "state": {"game": {"position": {"x": x, "y": y}}}}, after=plant[0])
        self.add("team-won-round", {"id": attackers, "state": {}}, after=80)
        self.now += timedelta(seconds=120)


def build(root, feeds, invalid=()):
    index, games, rosters = [], [], []
    for feed in feeds:
        name = f"val/events_{feed.series}_grid.jsonl.zst"
        extra = f"val-ability-supplements/{feed.series}.jsonl.zst"
        write(root / name, feed.lines)
        write(root / extra, feed.casts or [{}])
        index.append({"series_id": feed.series, "event": "Test Cup", "stage": "x", "scheduled_start": feed.lines[0]["occurredAt"],
                      "teams": "Red vs Blue", "file": name, "ability_supplement": extra})
        for game in {g["id"] for line in feed.lines for e in line["events"] for g in e["seriesState"].get("games", [])}:
            if game not in invalid:
                games.append({"title": "val", "game_id": game, "session_valid": "True"})
            rosters.append({"title": "val", "game_id": game, "player_id": "p1", "character_name": "sova"})
    table(root / "val/series.csv", index)
    table(root / "meta/games.csv", games)
    table(root / "meta/rosters.csv", rosters)
    table(root / "meta/teams.csv", [{"title": "val", "team_id": RED, "name": "Red"}, {"title": "val", "team_id": BLUE, "name": "Blue"}])
    table(root / "meta/players.csv", [{"title": "val", "player_id": "p1", "name": "ace"}])
    return root


def season(newer_goes="A", days=10):
    """Ten series. A dart from A Main means A in the first six, and `newer_goes` after that."""
    feeds = []
    for day in range(days):
        feed = Feed(f"s{day}", day)
        goes = "A" if day < 6 else newer_goes
        for n in range(1, 5):
            tell = n % 2 == 1
            casts = [(4, "recon-bolt", "A Main", "attacker")] if tell else [(4, "cloudburst", "B Main", "attacker")]
            feed.round(f"g{day}", n, casts, (45, goes if tell else "B"))
        feeds.append(feed)
    return feeds


@pytest.fixture
def make(tmp_path):
    return lambda feeds, **kw: build(tmp_path / "data", feeds, **kw)
