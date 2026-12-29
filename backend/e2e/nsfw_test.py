"""NSFW games only exist for logged in users who have played them"""

import datetime

import pytest

from tpbackend.operations import add_session
from tpbackend.permissions import DEFAULT_PERMISSIONS, Permission
from tpbackend.storage import DiscordPresence, LiveActivity
from tpbackend.utils2 import now

ALICE_SECONDS = 1000
BOB_SECONDS = 500
SAFE_SECONDS = 60


def play(user, game, platform, seconds, hours_ago):
    timestamp = now() - datetime.timedelta(hours=hours_ago)
    activity, error = add_session(
        user=user, game=game, seconds=seconds, platform=platform, timestamp=timestamp
    )
    assert error is None
    return activity


@pytest.fixture(params=["own", "parent"])
def world(request, make_user, make_game, make_platform):
    """
    alice and bob played the same NSFW game, alice also a normal one. Carol played
    nothing. "parent": it's not flagged itself, its parent is
    """
    parent = None
    if request.param == "parent":
        parent = make_game("Naughty Parent", nsfw=True)
    nsfw = make_game("Naughty", nsfw=parent is None, parent=parent)
    safe = make_game("Safe")
    ps5 = make_platform("ps5")
    alice, alice_client = make_user("alice")
    bob, bob_client = make_user("bob")
    _, carol_client = make_user("carol")
    return dict(
        nsfw=nsfw,
        parent=parent,
        safe=safe,
        platform=ps5,
        alice=alice,
        bob=bob,
        alice_client=alice_client,
        bob_client=bob_client,
        carol_client=carol_client,
        alice_activity=play(alice, nsfw, ps5, ALICE_SECONDS, hours_ago=1),
        bob_activity=play(bob, nsfw, ps5, BOB_SECONDS, hours_ago=2),
        safe_activity=play(alice, safe, ps5, SAFE_SECONDS, hours_ago=3),
    )


@pytest.fixture(params=["logged out", "not a player"])
def outsider(request, api, world):
    if request.param == "logged out":
        return api
    return world["carol_client"]


def ids(r) -> list[int]:
    assert r.status_code == 200, r.text
    return [x["id"] for x in r.json()]


def chart_seconds(client, **params) -> int:
    r = client.get("/charts/playtime/by_day", params=params)
    assert r.status_code == 200, r.text
    return sum(sum(d["data"]) for d in r.json()["datasets"])


class TestOutsiders:
    def test_game(self, outsider, world):
        game_id = world["nsfw"].get_id()
        assert outsider.get(f"/game-stats/{game_id}").status_code == 404
        assert ids(outsider.get(f"/games-stats/{game_id}")) == []
        r = outsider.get(f"/game-stats/{game_id}", params={"include_children": True})
        assert r.status_code == 404

    @pytest.mark.parametrize("path", ["/games", "/games-stats"])
    def test_game_lists(self, outsider, world, path):
        safe_id = world["safe"].get_id()
        assert ids(outsider.get(path)) == [safe_id]
        assert ids(outsider.get(path, params={"search": "naughty"})) == []

    def test_game_lists_filtered(self, outsider, world):
        safe_id = world["safe"].get_id()
        for params in (
            {"include_children": True},
            {"platform": world["platform"].get_id()},
        ):
            assert ids(outsider.get("/games-stats", params=params)) == [safe_id]
        params = {"user": world["alice"].get_id()}
        r = world["carol_client"].get("/games-stats", params=params)
        assert ids(r) == [safe_id]

    def test_activities(self, world):
        client = world["carol_client"]
        safe_id = world["safe_activity"].get_id()
        nsfw_ids = [world["alice_activity"].get_id(), world["bob_activity"].get_id()]
        assert ids(client.get("/activities")) == [safe_id]
        params = {"user": world["alice"].get_id()}
        assert ids(client.get("/activities", params=params)) == [safe_id]
        params["include_hidden"] = True
        assert ids(client.get("/activities", params=params)) == [safe_id]
        params = {"game": world["nsfw"].get_id()}
        assert ids(client.get("/activities", params=params)) == []
        for which in ("newest", "oldest"):
            r = client.get(f"/activity/{which}")
            assert r.json()["id"] == safe_id
            r = client.get(f"/activity/{which}", params=params)
            assert r.status_code == 404
        for id in nsfw_ids:
            assert client.get(f"/activity/{id}").status_code == 404
            assert ids(client.get(f"/activities/{id}")) == []

    def test_totals(self, outsider, world):
        for params in ({}, {"users": str(world["alice"].get_id())}):
            totals = outsider.get("/total", params=params).json()
            assert totals["seconds"] == SAFE_SECONDS
            assert totals["game_count"] == 1
            assert totals["user_count"] == 1
        params = {"games": str(world["nsfw"].get_id())}
        assert outsider.get("/total", params=params).json()["seconds"] == 0

    def test_charts(self, outsider, world):
        assert chart_seconds(outsider) == SAFE_SECONDS
        assert chart_seconds(outsider, user=world["alice"].get_id()) == SAFE_SECONDS
        assert chart_seconds(outsider, game=world["nsfw"].get_id()) == 0

    def test_users(self, outsider, world):
        alice_id, bob_id = world["alice"].get_id(), world["bob"].get_id()
        r = outsider.get(f"/user-stats/{alice_id}")
        assert r.json()["stats"]["seconds"] == SAFE_SECONDS
        assert r.json()["stats"]["game_count"] == 1
        assert outsider.get(f"/user-stats/{bob_id}").json()["stats"]["seconds"] == 0
        for path in ("/users-stats", f"/users-stats/{alice_id},{bob_id}"):
            seconds = {
                u["id"]: u["stats"]["seconds"] for u in outsider.get(path).json()
            }
            assert seconds[alice_id] == SAFE_SECONDS
            assert seconds[bob_id] == 0

    def test_who_played_it(self, world):
        client = world["carol_client"]
        params = {"game": world["nsfw"].get_id()}
        assert ids(client.get("/users-stats", params=params)) == []
        r = client.get(f"/user-stats/{world['bob'].get_id()}", params=params)
        assert r.status_code == 404

    def test_platforms(self, outsider, world):
        platform_id = world["platform"].get_id()
        for params in ({}, {"include_child_platforms": True}):
            r = outsider.get(f"/platform-stats/{platform_id}", params=params)
            assert r.json()["stats"]["seconds"] == SAFE_SECONDS
            assert r.json()["stats"]["user_count"] == 1
            assert r.json()["stats"]["game_count"] == 1
            [platform] = outsider.get("/platforms-stats", params=params).json()
            assert platform["stats"]["seconds"] == SAFE_SECONDS
        params = {"game": world["nsfw"].get_id()}
        assert ids(outsider.get("/platforms-stats", params=params)) == []


class TestByExactId:
    """manual tracking gets games by their id, also ones the user hasn't played yet"""

    def test_logged_out(self, api, world):
        game_id = world["nsfw"].get_id()
        assert api.get(f"/game/{game_id}").status_code == 404
        assert ids(api.get(f"/games/{game_id}")) == []
        assert api.get(f"/game/{game_id}/cover").status_code == 404
        assert api.get(f"/game/{game_id}/cover/display").status_code == 404

    def test_logged_in(self, world):
        game_id = world["nsfw"].get_id()
        for client in (world["carol_client"], world["alice_client"]):
            r = client.get(f"/game/{game_id}")
            assert r.status_code == 200, r.text
            assert r.json()["name"] == "Naughty"
            assert r.json()["nsfw"] is True
            assert ids(client.get(f"/games/{game_id}")) == [game_id]
            assert client.get(f"/game/{game_id}/cover").status_code == 200

    def test_igdb(self, api, make_user, make_game):
        make_game("Naughty", nsfw=True, igdb_id=123)
        assert api.get("/game_igdb/123").status_code == 404
        _, client = make_user()
        assert client.get("/game_igdb/123").json()["name"] == "Naughty"


class TestPlayers:
    """each sees only their own playtime"""

    @pytest.fixture(params=["alice", "bob"])
    def player(self, request, world):
        seconds = {"alice": ALICE_SECONDS, "bob": BOB_SECONDS}[request.param]
        safe_seconds = {"alice": SAFE_SECONDS, "bob": 0}[request.param]
        return dict(
            user=world[request.param],
            client=world[f"{request.param}_client"],
            activity=world[f"{request.param}_activity"],
            seconds=seconds,
            # everyone's normal playtime, and their own NSFW
            total=SAFE_SECONDS + seconds,
            own_total=safe_seconds + seconds,
        )

    def test_game(self, world, player):
        client = player["client"]
        game_id = world["nsfw"].get_id()
        for params in ({}, {"user": player["user"].get_id()}):
            r = client.get(f"/game-stats/{game_id}", params=params)
            assert r.status_code == 200, r.text
            assert r.json()["name"] == "Naughty"
            assert r.json()["stats"]["seconds"] == player["seconds"]
            assert r.json()["stats"]["user_count"] == 1
            assert r.json()["stats"]["activity_count"] == 1

    def test_other_players_are_not_shown(self, world, player):
        client = player["client"]
        params = {"game": world["nsfw"].get_id()}
        own_id = player["user"].get_id()
        assert ids(client.get("/users-stats", params=params)) == [own_id]
        own_activity = [player["activity"].get_id()]
        assert ids(client.get("/activities", params=params)) == own_activity
        assert chart_seconds(client, **params) == player["seconds"]
        [other] = [
            world[name] for name in ("alice", "bob") if world[name] != player["user"]
        ]
        other_activity = world[f"{other.get_name()}_activity"].get_id()
        assert client.get(f"/activity/{other_activity}").status_code == 404
        r = client.get(f"/user-stats/{other.get_id()}", params=params)
        assert r.status_code == 404

    def test_game_lists(self, world, player):
        client = player["client"]
        nsfw_id = world["nsfw"].get_id()
        assert nsfw_id in ids(client.get("/games"))
        assert nsfw_id in ids(client.get("/games", params={"search": "naughty"}))
        # with its children counted, a parent they haven't played is listed instead
        top = world["parent"] or world["nsfw"]
        for params in (
            {"include_children": True},
            {"include_children": True, "user": player["user"].get_id()},
        ):
            listed = {
                g["id"]: g["stats"]["seconds"]
                for g in client.get("/games-stats", params=params).json()
            }
            assert listed[top.get_id()] == player["seconds"]

    def test_totals(self, world, player):
        client = player["client"]
        user_id = player["user"].get_id()
        assert client.get("/total").json()["seconds"] == player["total"]
        r = client.get("/total", params={"users": str(user_id)})
        assert r.json()["seconds"] == player["own_total"]
        r = client.get(f"/user-stats/{user_id}")
        assert r.json()["stats"]["seconds"] == player["own_total"]
        assert chart_seconds(client) == player["total"]
        assert chart_seconds(client, user=user_id) == player["own_total"]
        r = client.get(f"/platform-stats/{world['platform'].get_id()}")
        assert r.json()["stats"]["seconds"] == player["total"]

    def test_activity(self, player):
        activity_id = player["activity"].get_id()
        assert player["client"].get(f"/activity/{activity_id}").status_code == 200
        assert ids(player["client"].get(f"/activities/{activity_id}")) == [activity_id]


class TestSpecialCases:
    def test_private_player(self, api, make_user, make_game, make_platform):
        user, client = make_user(permissions=[*DEFAULT_PERMISSIONS, Permission.PRIVATE])
        game = make_game("Naughty", nsfw=True)
        play(user, game, make_platform(), 100, hours_ago=1)
        # on their own page
        params = {"user": user.get_id()}
        [own] = client.get("/games-stats", params=params).json()
        assert own["stats"]["seconds"] == 100
        # like their other playtime, it's left out everywhere else
        assert client.get("/total").json()["seconds"] == 0
        r = client.get(f"/game-stats/{game.get_id()}")
        assert r.json()["stats"]["seconds"] == 0

    def test_only_hidden_activity(self, make_user, make_game, make_platform):
        # it's in their own activity list, so the game has to be found
        user, client = make_user()
        game = make_game("Naughty", nsfw=True)
        activity = play(user, game, make_platform(), 100, hours_ago=1)
        activity.hidden = True
        activity.save()
        r = client.get(f"/game-stats/{game.get_id()}")
        assert r.status_code == 200, r.text
        assert r.json()["stats"]["seconds"] == 0

    def test_nsfw_child_of_normal_game(self, api, make_user, make_game, make_platform):
        parent = make_game("Parent")
        dlc = make_game("DLC", parent=parent)
        nsfw = make_game("Naughty DLC", parent=parent, nsfw=True)
        user, client = make_user("alice")
        _, other = make_user("bob")
        platform = make_platform()
        play(user, parent, platform, 100, hours_ago=1)
        play(user, nsfw, platform, 200, hours_ago=2)

        params = {"include_children": True}
        for path in (f"/game/{parent.get_id()}", f"/game-stats/{parent.get_id()}"):
            for outsider in (api, other):
                game = outsider.get(path, params=params).json()
                assert game["children_ids"] == [dlc.get_id()]
            game = client.get(path, params=params).json()
            assert sorted(game["children_ids"]) == [dlc.get_id(), nsfw.get_id()]
        path = f"/game-stats/{parent.get_id()}"
        assert api.get(path, params=params).json()["stats"]["seconds"] == 100
        assert client.get(path, params=params).json()["stats"]["seconds"] == 300

    def test_admin_routes_show_everything(self, make_user, world):
        _, admin = make_user("admin", permissions=[Permission.ADMIN])
        game = world["parent"] or world["nsfw"]
        r = admin.get(f"/admin/game/{game.get_id()}")
        assert r.status_code == 200, r.text
        if world["parent"]:
            assert r.json()["children_ids"] == [world["nsfw"].get_id()]
        r = admin.get("/admin/activities")
        assert len(r.json()) == 3
        # the rest of the site is the same for them as for everyone
        assert admin.get("/total").json()["seconds"] == SAFE_SECONDS

    def test_not_counted_as_playing(self, api, make_user, make_game, make_platform):
        game = make_game("Naughty", nsfw=True)
        child = make_game("Child", parent=game)
        user, client = make_user(discord_id="555", permissions=DEFAULT_PERMISSIONS)
        LiveActivity.create(
            user=user, game=child, platform=make_platform("ps5"), started=now()
        )
        DiscordPresence.create(
            discord_user_id="555",
            discord_user_name="someone",
            game_name="Naughty",
            platform="ps5",
            started=now(),
            last_seen=now(),
        )
        for c in (api, client):
            assert c.get("/playing").json() == {"players": 0}
        # their own banner has both
        assert client.get("/activity/live").json()["game_id"] == child.get_id()
        [discord] = client.get("/activity/live/discord").json()
        assert discord["game_id"] == game.get_id()

    def test_left_out_of_link_previews(self, api, world):
        user_head = api.get(f"/head/user/{world['alice'].get_id()}").text
        assert "1 minute played across 1 game." in user_head
        platform_head = api.get(f"/head/platform/{world['platform'].get_id()}").text
        assert "1 minute played across 1 game by 1 player." in platform_head
