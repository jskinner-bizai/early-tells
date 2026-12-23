"""Answers the questions the screen asks. No web code in here, so it is easy to test."""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from functools import lru_cache
from statistics import median

from .feed import Names, Round
from .maps import CALLOUTS, callout, sites
from .tells import Tell, counted, outcome, report, scorecard

WINDOWS = (10, 15, 20)
CELL = 150


class NotFound(LookupError):
    """The team, map or round asked for is not in the data."""


def spoken(ability: str) -> str:
    return ability.replace("-", " ").replace("_", " ")


class Scout:
    def __init__(self, rounds: list[Round], names: Names, us: str = "Cloud9"):
        self.names = names
        self.us = us.casefold()
        self.rounds = [r for r in rounds if r.map in CALLOUTS]
        self.by_pair: dict[tuple[str, str], list[Round]] = defaultdict(list)
        self.by_id: dict[str, Round] = {}
        for rnd in self.rounds:
            self.by_pair[rnd.attackers, rnd.map].append(rnd)
            self.by_id[self.key(rnd)] = rnd
        self.report = lru_cache(maxsize=None)(lambda team, name, window: report(self.by_pair[team, name], window))

    @staticmethod
    def key(rnd: Round) -> str:
        return f"{rnd.game}:{rnd.number}"

    def team(self, team_id: str) -> str:
        return self.names.teams.get(team_id, f"Team {team_id}")

    def is_us(self, team_id: str) -> bool:
        """Our own teams, such as Cloud9 and Cloud9 GC. A coach wants to see what they give away too."""
        return bool(self.us) and f"{self.team(team_id)} ".casefold().startswith(f"{self.us} ")

    def agent(self, rnd: Round, player: str) -> str:
        return self.names.agents.get((rnd.game, player), "").title()

    def home(self, window: int) -> dict:
        teams: dict[str, dict] = {}
        for (team_id, name), rounds in self.by_pair.items():
            result = self.report(team_id, name, window)
            team = teams.setdefault(team_id, {"id": team_id, "name": self.team(team_id), "us": self.is_us(team_id), "maps": [], "last": ""})
            team["last"] = max(team["last"], rounds[-1].date[:10])
            verdicts = Counter(t.verdict for t in result.tells)
            team["maps"].append(
                {"map": name, "rounds": len(rounds), "enough": result.enough, "held": verdicts["held"], "tells": len(result.tells)}
            )
        for team in teams.values():
            team["maps"].sort(key=lambda m: (-m["held"], -m["tells"], -m["rounds"]))
        order = sorted(teams.values(), key=lambda t: t["name"].casefold())
        return {"teams": order, "scorecard": self.score(window), "windows": WINDOWS, "window": window}

    @lru_cache(maxsize=8)
    def score(self, window: int) -> dict:
        return scorecard(self.by_pair, window)

    @lru_cache(maxsize=32)
    def board(self, name: str) -> dict:
        """The map, drawn from where players have actually stood. No game artwork involved."""
        cells = Counter()
        for rnd in self.rounds:
            if rnd.map == name:
                cells.update((round(c.x / CELL), round(c.y / CELL)) for c in rnd.casts)
        places = CALLOUTS[name]
        ends = {label: (x, y) for label, x, y in places if label.endswith("Spawn")}
        return {
            "cell": CELL,
            "floor": [list(c) for c, n in cells.items() if n >= 2],
            "sites": sites(name),
            "callouts": [p for p in places if not p[0].endswith((" Site", " Spawn"))],
            "attack": ends["Attacker Spawn"],
            "defend": ends["Defender Spawn"],
        }

    def sheet(self, team_id: str, name: str, window: int) -> dict:
        if (team_id, name) not in self.by_pair:
            raise NotFound("That team has no attacking rounds on that map.")
        rounds = self.by_pair[team_id, name]
        result = self.report(team_id, name, window)
        return {
            "team": {"id": team_id, "name": self.team(team_id), "us": self.is_us(team_id)},
            "map": name,
            "window": window,
            "enough": result.enough,
            "rounds": len(rounds),
            "series": len({r.series for r in rounds}),
            "older": {"series": result.older_series, "rounds": result.older},
            "newer": {"series": result.newer_series, "rounds": result.newer},
            "first": rounds[0].date[:10],
            "last": rounds[-1].date[:10],
            "base": result.base,
            "tells": [self.tell(t, window) for t in result.tells],
            "practice": [self.key(r) for r in rounds if counted(r, window)],
            "board": self.board(name),
        }

    def tell(self, tell: Tell, window: int) -> dict:
        casts = [
            (rnd, cast)
            for rnd in tell.rounds
            for cast in rnd.casts
            if cast.side == "attacker" and cast.ability == tell.ability and cast.t <= window and callout(rnd.map, cast.x, cast.y) == tell.place
        ]
        player, times = Counter(c.player for _, c in casts).most_common(1)[0]
        agent = Counter(self.agent(r, c.player) for r, c in casts).most_common(1)[0][0]
        return {
            "id": f"{tell.ability}@{tell.place}",
            "agent": agent,
            "ability": spoken(tell.ability),
            "place": tell.place,
            "site": tell.site,
            "player": self.names.players.get(player, ""),
            "player_share": round(times / len(casts), 2),
            "second": round(median(c.t for _, c in casts), 1),
            "seen": tell.seen,
            "hits": tell.hits,
            "base": round(tell.base, 3),
            "later_seen": tell.later_seen,
            "later_hits": tell.later_hits,
            "later_base": round(tell.later_base, 3),
            "no_plant": tell.no_plant,
            "verdict": tell.verdict,
            "rounds": [self.brief(r, window) for r in reversed(tell.rounds)],
        }

    def brief(self, rnd: Round, window: int) -> dict:
        return {
            "id": self.key(rnd),
            "date": rnd.date[:10],
            "against": self.team(rnd.defenders),
            "number": rnd.number,
            "site": outcome(rnd),
            "counts": counted(rnd, window),
            "won": rnd.winner == rnd.attackers,
        }

    def round(self, round_id: str, window: int) -> dict:
        rnd = self.by_id.get(round_id)
        if rnd is None:
            raise NotFound("That round is not in the data.")
        return self.brief(rnd, window) | {
            "event": rnd.event,
            "plant_t": rnd.plant_t,
            "plant": rnd.plant_xy,
            "casts": [
                {
                    "t": c.t, "x": c.x, "y": c.y, "ability": spoken(c.ability), "agent": self.agent(rnd, c.player),
                    "player": self.names.players.get(c.player, ""), "place": callout(rnd.map, c.x, c.y),
                }
                for c in rnd.casts
                if c.side == "attacker"
            ],
        }

    def practice(self, team_id: str, name: str, window: int, size: int = 8, seed: int | None = None) -> list[dict]:
        """Real rounds to call before the plant is shown."""
        options = [r for r in self.by_pair.get((team_id, name), []) if counted(r, window)]
        if not options:
            raise NotFound("There are no planted rounds to practise on.")
        picked = random.Random(seed).sample(options, min(size, len(options)))
        return [self.round(self.key(r), window) for r in picked]
