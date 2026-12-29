import datetime

import pytest

from tpbackend.storage import Activity

HOUR = 3600


@pytest.fixture
def play(make_platform):
    platform = make_platform()

    def _play(game, *users, days_ago=1, hours=1, hidden=False):
        ended = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
            days=days_ago
        )
        for user in users:
            Activity.create(
                user=user,
                game=game,
                platform=platform,
                seconds=hours * HOUR,
                timestamp=ended,
                hidden=hidden,
            )

    return _play


@pytest.fixture
def users(make_user):
    return [make_user(name)[0] for name in ("alice", "bob", "carol")]


def names(response) -> list[str]:
    assert response.status_code == 200
    return [game["name"] for game in response.json()]


class TestTrending:
    def test_biggest_rise_in_players_first(self, api, make_game, play, users):
        alice, bob, carol = users
        up_one = make_game("Up one")
        play(up_one, alice, days_ago=40)
        play(up_one, alice, bob, hours=50)
        up_three = make_game("Up three")
        play(up_three, alice, bob, carol)
        same = make_game("Same")
        play(same, alice, bob, days_ago=40)
        play(same, bob, carol)
        play(make_game("One player"), alice)

        r = api.get("/charts/games/trending")
        assert names(r) == ["Up three", "Up one"]
        counts = [
            (g["previous_user_count"], g["stats"]["user_count"]) for g in r.json()
        ]
        assert counts == [(0, 3), (1, 2)]
        assert names(api.get("/charts/games/trending?limit=1")) == ["Up three"]

    def test_days(self, api, make_game, play, users):
        play(make_game("Last week"), *users, days_ago=5)
        assert names(api.get("/charts/games/trending?days=7")) == ["Last week"]
        assert names(api.get("/charts/games/trending?days=3")) == []
        assert api.get("/charts/games/trending?days=0").status_code == 422

    def test_children_count_in_their_parent(self, api, make_game, play, users):
        alice, bob, _ = users
        parent = make_game("Parent")
        play(parent, alice)
        play(make_game("Child", parent=parent), alice, bob)

        r = api.get("/charts/games/trending")
        assert names(r) == ["Parent"]
        assert r.json()[0]["stats"]["user_count"] == 2


class TestVisibility:
    def test_private_users_and_hidden(self, api, make_game, make_user, play):
        private = [
            make_user(name, permissions=["private"])[0] for name in ("dave", "erin")
        ]
        public = [make_user(name)[0] for name in ("frank", "grace")]
        play(make_game("Private"), *private)
        play(make_game("Hidden activity"), *public, hidden=True)
        play(make_game("Hidden game", hidden=True), *public)
        play(make_game("Public"), *public)
        assert names(api.get("/charts/games/trending")) == ["Public"]

    def test_nsfw(self, api, viewer, make_game, play, users):
        play(make_game("NSFW", nsfw=True), *users)
        assert names(api.get("/charts/games/trending")) == []
        assert names(viewer.get("/charts/games/trending")) == []
