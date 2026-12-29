import datetime

import pytest

from tpbackend.storage import Activity

UTC = datetime.timezone.utc
HOUR = 3600


def ms(dt: datetime.datetime) -> int:
    return int(dt.timestamp() * 1000)


DAY_START = datetime.datetime(2026, 3, 2, tzinfo=UTC)
DAY = {"after": ms(DAY_START), "before": ms(DAY_START + datetime.timedelta(days=1))}


@pytest.fixture
def played(make_user, make_game, make_platform):
    """
    Mar 1 22:00 - Mar 2 01:00 (1 h on Mar 2)
    Mar 2 10:00 - Mar 2 12:00 (2 h)
    Mar 2 23:00 - Mar 3 02:00 (1 h on Mar 2)
    Mar 5 10:00 - Mar 5 11:00 (not on Mar 2)
    """
    user, _ = make_user("ranger")
    game = make_game("Range Game")
    platform = make_platform("range")

    def add(started: datetime.datetime, hours: int):
        Activity.create(
            user=user,
            game=game,
            platform=platform,
            seconds=hours * HOUR,
            timestamp=started + datetime.timedelta(hours=hours),
        )

    add(datetime.datetime(2026, 3, 1, 22, tzinfo=UTC), 3)
    add(datetime.datetime(2026, 3, 2, 10, tzinfo=UTC), 2)
    add(datetime.datetime(2026, 3, 2, 23, tzinfo=UTC), 3)
    add(datetime.datetime(2026, 3, 5, 10, tzinfo=UTC), 1)
    return {"user": user.get_id(), "game": game.get_id(), "platform": platform.get_id()}


def test_game_stats_only_count_the_part_in_range(api, played):
    r = api.get(f"/game-stats/{played['game']}", params=DAY)
    assert r.status_code == 200, r.text
    assert r.json()["stats"]["seconds"] == 4 * HOUR
    assert r.json()["stats"]["activity_count"] == 3


def test_games_list_in_range(viewer, played):
    r = viewer.get("/games-stats", params={**DAY, "user": played["user"]})
    assert r.status_code == 200, r.text
    assert [g["stats"]["seconds"] for g in r.json()] == [4 * HOUR]


def test_users_list_in_range(viewer, played):
    r = viewer.get("/users-stats", params={**DAY, "game": played["game"]})
    assert r.status_code == 200, r.text
    assert [u["stats"]["seconds"] for u in r.json()] == [4 * HOUR]


def test_platforms_list_in_range(viewer, played):
    r = viewer.get("/platforms-stats", params={**DAY, "user": played["user"]})
    assert r.status_code == 200, r.text
    assert [p["stats"]["seconds"] for p in r.json()] == [4 * HOUR]


def test_total_in_range(viewer, played):
    r = viewer.get("/total", params={**DAY, "users": played["user"]})
    assert r.status_code == 200, r.text
    assert r.json()["seconds"] == 4 * HOUR
    assert r.json()["activity_count"] == 3


def test_without_range_everything_counts(api, played):
    r = api.get(f"/game-stats/{played['game']}")
    assert r.json()["stats"]["seconds"] == 9 * HOUR


def test_sort_by_playtime_in_range(viewer, played, make_game):
    """a game with more playtime overall, but less on the day, sorts after"""
    other = make_game("Other Range Game")
    Activity.create(
        user=played["user"],
        game=other,
        platform=played["platform"],
        seconds=10 * HOUR,
        timestamp=DAY_START + datetime.timedelta(hours=2),  # 2 h on the day
    )
    r = viewer.get(
        "/games-stats",
        params={**DAY, "user": played["user"], "sort": "playtime", "order": "desc"},
    )
    assert r.status_code == 200, r.text
    assert [g["stats"]["seconds"] for g in r.json()] == [4 * HOUR, 2 * HOUR]


def test_by_day_in_a_time_zone(viewer, played):
    """Mar 1 22:00 UTC is 23:00 in Stockholm, Mar 2 23:00 UTC is Mar 3 00:00 there"""
    r = viewer.get(
        "/charts/playtime/by_day",
        params={"user": played["user"], "tz": "Europe/Stockholm"},
    )
    assert r.status_code == 200, r.text
    days = dict(zip(r.json()["labels"], r.json()["datasets"][0]["data"]))
    assert days == {
        "2026-03-01": 1 * HOUR,
        "2026-03-02": 2 * HOUR + 2 * HOUR,
        "2026-03-03": 3 * HOUR,
        "2026-03-05": 1 * HOUR,
    }


def test_by_day_unknown_time_zone(api, played):
    r = api.get("/charts/playtime/by_day", params={"tz": "Mars/Olympus"})
    assert r.status_code == 400
