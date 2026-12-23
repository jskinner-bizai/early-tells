import json
import threading
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest
from conftest import BLUE, RED, season

from earlytells.app import NotFound, Scout
from earlytells.feed import load_rounds, read_names
from earlytells.server import serve


@pytest.fixture
def scout(make, tmp_path):
    root = make(season())
    return Scout(load_rounds(root, tmp_path / "cache", workers=1, say=lambda *_: None), read_names(root))


@pytest.fixture
def ask(scout):
    server = serve(scout, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host, port = server.server_address

    def get(path):
        try:
            with urlopen(f"http://{host}:{port}{path}") as answer:
                return answer.status, answer.read()
        except HTTPError as problem:
            return problem.code, problem.read()

    get.host = host
    yield get
    server.shutdown()
    server.server_close()


def test_sheet_names_the_agent_player_and_site(scout):
    tell = next(t for t in scout.sheet(RED, "ascent", 15)["tells"] if t["place"] == "A Main")
    assert (tell["agent"], tell["ability"], tell["place"], tell["site"], tell["player"]) == ("Sova", "recon bolt", "A Main", "A", "ace")
    assert tell["second"] == 4.0


def test_home_totals_match_the_sheet(scout):
    card = scout.home(15)["scorecard"]
    tells = scout.sheet(RED, "ascent", 15)["tells"]
    assert card["tells"] == len(tells)
    assert card["new_hits"] == sum(t["later_hits"] for t in tells)
    assert card["tells"] == card["held"] + card["weak"] + card["failed"] + card["unproven"]


def test_our_own_teams_are_marked(scout):
    assert not any(t["us"] for t in scout.home(15)["teams"])
    ours = Scout(scout.rounds, scout.names, us="red")
    assert [t["name"] for t in ours.home(15)["teams"] if t["us"]] == ["Red"]
    assert ours.sheet(RED, "ascent", 15)["team"]["us"] is True
    ours.names.teams[BLUE] = "Redwood"
    assert ours.is_us(BLUE) is False


def test_practice_only_uses_rounds_with_an_answer(scout):
    rounds = scout.practice(RED, "ascent", 15, seed=1)
    assert len(rounds) == 8 and all(r["site"] and r["counts"] for r in rounds)
    with pytest.raises(NotFound):
        scout.practice(BLUE, "ascent", 15)


def test_the_server_only_listens_on_this_computer(ask):
    assert ask.host == "127.0.0.1"


def test_pages_and_answers(ask):
    assert ask("/")[0] == 200
    status, body = ask(f"/api/sheet?team={RED}&map=ascent&window=15")
    assert status == 200 and json.loads(body)["team"]["name"] == "Red"


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("/api/sheet?team=nobody&map=ascent", 404),
        ("/api/sheet?map=ascent", 400),
        ("/api/home?window=999", 400),
        ("/api/home?window=soon", 400),
        ("/api/round?id=missing", 404),
        ("/api/unknown", 404),
        ("/../pyproject.toml", 404),
        ("/%2e%2e/pyproject.toml", 404),
        ("/../cache/rounds.pickle", 404),
    ],
)
def test_bad_requests_get_a_plain_answer(ask, path, status):
    got, body = ask(path)
    assert got == status and json.loads(body)["error"]
