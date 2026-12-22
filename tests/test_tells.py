import pytest
from conftest import Feed, season

from earlytells.feed import load_rounds
from earlytells.maps import CALLOUTS, callout, site_of, sites
from earlytells.tells import chance_of, report


def rounds_of(make, tmp_path, feeds):
    return load_rounds(make(feeds), tmp_path / "cache", workers=1, say=lambda *_: None)


def the_dart(result):
    return next((t for t in result.tells if t.ability == "recon-bolt"), None)


def test_a_repeating_tell_holds_up(make, tmp_path):
    tell = the_dart(report(rounds_of(make, tmp_path, season("A")), 15))
    assert (tell.place, tell.site, tell.seen, tell.hits) == ("A Main", "A", 12, 12)
    assert (tell.later_seen, tell.later_hits, tell.verdict) == (8, 8, "held")


def test_a_tell_that_stops_working_is_called_out(make, tmp_path):
    tell = the_dart(report(rounds_of(make, tmp_path, season("B")), 15))
    assert (tell.later_hits, tell.verdict) == (0, "failed")


def test_newer_matches_never_change_what_was_found(make, tmp_path):
    kept = the_dart(report(rounds_of(make, tmp_path / "x", season("A")), 15))
    gone = the_dart(report(rounds_of(make, tmp_path / "y", season("B")), 15))
    assert (kept.seen, kept.hits, kept.base, kept.chance) == (gone.seen, gone.hits, gone.base, gone.chance)


def test_a_cast_after_the_window_is_not_seen(make, tmp_path):
    feeds = []
    for day in range(10):
        feed = Feed(f"s{day}", day)
        for n in range(1, 5):
            feed.round(f"g{day}", n, [(18, "recon-bolt", "A Main", "attacker")] if n % 2 else [], (45, "A" if n % 2 else "B"))
        feeds.append(feed)
    rounds = rounds_of(make, tmp_path, feeds)
    assert the_dart(report(rounds, 15)) is None
    assert the_dart(report(rounds, 20)) is not None


def test_a_plant_during_the_window_is_not_a_read(make, tmp_path):
    feeds = []
    for day in range(10):
        feed = Feed(f"s{day}", day)
        for n in range(1, 5):
            feed.round(f"g{day}", n, [(2, "recon-bolt", "A Main", "attacker")], (17, "A"))
        feeds.append(feed)
    result = report(rounds_of(make, tmp_path, feeds), 15)
    assert (result.older, result.tells, result.enough) == (0, [], False)


def test_defender_casts_are_not_tells(make, tmp_path):
    feeds = []
    for day in range(10):
        feed = Feed(f"s{day}", day)
        for n in range(1, 5):
            feed.round(f"g{day}", n, [(2, "recon-bolt", "A Main", "defender")] if n % 2 else [], (45, "A" if n % 2 else "B"))
        feeds.append(feed)
    assert report(rounds_of(make, tmp_path, feeds), 15).tells == []


def test_too_few_matches_says_so(make, tmp_path):
    assert report(rounds_of(make, tmp_path, season(days=2)), 15).enough is False


def test_chance_matches_a_hand_sum():
    assert chance_of(3, 3, 0.5) == pytest.approx(0.125)
    assert chance_of(4, 3, 0.5) == pytest.approx(5 / 16)


@pytest.mark.parametrize("name", CALLOUTS)
def test_every_site_is_its_own_nearest(name):
    assert len(sites(name)) in (2, 3)
    for site, x, y in sites(name):
        assert site_of(name, x, y) == site


def test_places_have_the_names_players_use():
    assert callout("ascent", 5300, -4700) == "A Main"
    assert callout("a map from next year", 0, 0) is None
    assert site_of("ascent", 60, 20000) is None
