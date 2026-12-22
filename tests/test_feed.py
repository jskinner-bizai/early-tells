from conftest import BLUE, RED, Feed, season

from earlytells.feed import load_rounds


def quiet(*_):
    pass


def read(root, tmp_path):
    return load_rounds(root, tmp_path / "cache", workers=1, say=quiet)


def test_reads_casts_plant_and_winner(make, tmp_path):
    feed = Feed("s1", 0)
    feed.round("g1", 1, [(4, "recon-bolt", "A Main", "attacker"), (6, "smoke", "B Main", "defender")], (45, "A"))
    (rnd,) = read(make([feed]), tmp_path)
    assert (rnd.map, rnd.attackers, rnd.defenders, rnd.winner) == ("ascent", RED, BLUE, RED)
    assert [(c.t, c.side, c.ability) for c in rnd.casts] == [(4.0, "attacker", "recon-bolt"), (6.0, "defender", "smoke")]
    assert rnd.plant_t == 45.0


def test_uses_the_exact_position_from_the_supplement(make, tmp_path):
    feed = Feed("s1", 0)
    feed.round("g1", 1, [(4, "recon-bolt", "A Main", "attacker")])
    (rnd,) = read(make([feed]), tmp_path)
    assert (rnd.casts[0].x, rnd.casts[0].y) == (5322, -4710)


def test_falls_back_to_the_feed_position(make, tmp_path):
    feed = Feed("s1", 0)
    feed.round("g1", 1, [(4, "recon-bolt", "A Main", "attacker")])
    feed.casts.clear()
    (rnd,) = read(make([feed]), tmp_path)
    assert (rnd.casts[0].x, rnd.casts[0].y) == (0, 0)


def test_drops_maps_that_were_rolled_back(make, tmp_path):
    feed = Feed("s1", 0)
    feed.round("abandoned", 1)
    feed.round("replayed", 1)
    rounds = read(make([feed], invalid={"abandoned"}), tmp_path)
    assert [r.game for r in rounds] == ["replayed"]


def test_follows_teams_when_sides_switch(make, tmp_path):
    feed = Feed("s1", 0)
    feed.round("g1", 1, attackers=RED)
    feed.round("g1", 13, attackers=BLUE)
    assert [r.attackers for r in read(make([feed]), tmp_path)] == [RED, BLUE]


def test_ignores_casts_long_after_the_start(make, tmp_path):
    feed = Feed("s1", 0)
    feed.round("g1", 1, [(4, "a", "A Main", "attacker"), (70, "b", "A Main", "attacker")])
    (rnd,) = read(make([feed]), tmp_path)
    assert [c.ability for c in rnd.casts] == ["a"]


def test_second_load_uses_the_cache(make, tmp_path):
    root = make(season())
    first = read(root, tmp_path)
    for path in (root / "val").glob("*.zst"):
        path.write_bytes(b"broken")
    assert read(root, tmp_path) == first
