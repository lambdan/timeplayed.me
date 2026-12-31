import datetime

import pytest

from tpbackend.discord import controller
from tpbackend.discord.bot import default_avatar_url
from tpbackend.operations import add_session
from tpbackend.permissions import DEFAULT_PERMISSIONS, Permission
from tpbackend.storage import Activity, LiveActivity, User
from tpbackend.utils2 import now


def with_permission(*permissions: Permission) -> list[str]:
    return [*DEFAULT_PERMISSIONS, *permissions]


def play(user, game, platform, seconds=3600, hours_ago=1):
    """an activity that ended hours_ago, so several don't overlap"""
    timestamp = now() - datetime.timedelta(hours=hours_ago)
    activity, error = add_session(
        user=user, game=game, seconds=seconds, platform=platform, timestamp=timestamp
    )
    assert error is None
    return activity


class TestAnonymous:
    def test_shown_by_default(self, api, make_user):
        user, _ = make_user(name="alice", discord_id="1234")
        r = api.get(f"/user/{user.get_id()}")
        assert r.status_code == 200
        assert r.json()["name"] == "alice"
        assert r.json()["discord_id"] == "1234"

    def test_hidden(self, api, make_user, make_game, make_platform):
        user, client = make_user(
            name="badname",
            discord_id="1234",
            permissions=with_permission(Permission.ANONYMOUS),
        )
        play(user, make_game(), make_platform())
        hidden = f"User {user.get_id()}"

        for r in (
            api.get(f"/user/{user.get_id()}"),
            api.get(f"/user-stats/{user.get_id()}"),
            client.get("/who_am_i"),
        ):
            assert r.status_code == 200
            assert r.json()["name"] == hidden
            assert r.json()["discord_id"] is None

        r = api.get("/users")
        assert r.status_code == 200
        assert [u["name"] for u in r.json()] == [hidden]

    def test_not_found_by_real_name(self, api, make_user, make_game, make_platform):
        user, _ = make_user(
            name="badname", permissions=with_permission(Permission.ANONYMOUS)
        )
        play(user, make_game(), make_platform())
        assert api.get("/users", params={"search": "badname"}).json() == []
        assert api.get("/users-stats", params={"search": "badname"}).json() == []

    def test_admin_sees_everything(self, make_user):
        user, _ = make_user(
            name="badname",
            discord_id="1234",
            permissions=with_permission(Permission.ANONYMOUS),
        )
        _, admin = make_user(name="admin", permissions=[Permission.ADMIN])
        r = admin.get(f"/admin/user/{user.get_id()}")
        assert r.status_code == 200
        assert r.json()["name"] == "badname"
        assert r.json()["discord_id"] == "1234"

    def test_avatar_shown_by_default(self, make_user, monkeypatch):
        monkeypatch.setattr(
            controller, "avatar_from_discord_user_id", lambda _: "https://real"
        )
        make_user(discord_id="1234")
        assert controller.get_avatar_url("1234") == "https://real"

    def test_unknown_avatar_not_cached(self, make_user, monkeypatch):
        cached = []
        monkeypatch.setattr(controller, "avatar_from_discord_user_id", lambda _: None)
        monkeypatch.setattr(
            controller, "cache_set", lambda *args, **kw: cached.append(args)
        )
        make_user(discord_id="1234")
        assert controller.get_avatar_url("1234") == default_avatar_url("1234")
        assert cached == []

    def test_avatar_hidden(self, make_user, monkeypatch):
        monkeypatch.setattr(
            controller, "avatar_from_discord_user_id", lambda _: "https://real"
        )
        make_user(discord_id="1234", permissions=with_permission(Permission.ANONYMOUS))
        assert controller.get_avatar_url("1234") == default_avatar_url("1234")

    def test_avatar_hidden_by_admin(self, make_user, monkeypatch):
        monkeypatch.setattr(
            controller, "avatar_from_discord_user_id", lambda _: "https://real"
        )
        make_user(
            discord_id="1234", permissions=with_permission(Permission.HIDE_AVATAR)
        )
        assert controller.get_avatar_url("1234") == default_avatar_url("1234")

    def test_avatar_route_redirects_to_default(self, api, make_user):
        make_user(discord_id="1234", permissions=with_permission(Permission.ANONYMOUS))
        r = api.get("/discord/1234/avatar", allow_redirects=False)
        assert r.status_code == 307
        assert r.headers["location"] == default_avatar_url("1234")


class TestSettings:
    @pytest.mark.parametrize(
        "setting, permission",
        [
            ("anonymous", Permission.ANONYMOUS),
            ("private", Permission.PRIVATE),
        ],
    )
    def test_on_and_off(self, make_user, setting, permission):
        user, client = make_user()
        r = client.put("/settings", json={setting: True})
        assert r.status_code == 200, r.text
        assert permission in r.json()["permissions"]
        assert User.get_by_id(user.get_id()).has_permission(permission)

        r = client.put("/settings", json={setting: False})
        assert r.status_code == 200, r.text
        assert permission not in r.json()["permissions"]

    def test_left_out_changes_nothing(self, make_user):
        user, client = make_user(permissions=with_permission(Permission.PRIVATE))
        r = client.put("/settings", json={"anonymous": True})
        assert r.status_code == 200, r.text
        assert User.get_by_id(user.get_id()).has_permission(Permission.PRIVATE)

    def test_hidden_avatar_stays(self, make_user):
        user, client = make_user(permissions=with_permission(Permission.HIDE_AVATAR))
        r = client.put("/settings", json={"anonymous": False})
        assert r.status_code == 200, r.text
        assert Permission.HIDE_AVATAR in r.json()["permissions"]

    def test_quarantined_stays(self, make_user):
        user, client = make_user(permissions=with_permission(Permission.QUARANTINED))
        r = client.put("/settings", json={"private": False})
        assert r.status_code == 200, r.text
        assert Permission.QUARANTINED in r.json()["permissions"]
        assert User.get_by_id(user.get_id()).is_private()


class TestPrivate:
    """private users are left out of everything, but their own user page"""

    @pytest.fixture(params=[Permission.PRIVATE, Permission.QUARANTINED])
    def world(self, request, make_user, make_game, make_platform):
        """
        a public and a private user who played the same game. sees_others: who can see
        everyone else, quarantined users can't (see TestQuarantined)
        """
        game = make_game()
        platform = make_platform()
        public, public_client = make_user(name="public")
        private, client = make_user(
            name="secret",
            permissions=with_permission(request.param),
        )
        public_activity = play(public, game, platform, seconds=600, hours_ago=3)
        private_activity = play(private, game, platform, seconds=1000, hours_ago=1)
        return dict(
            game=game,
            platform=platform,
            public=public,
            private=private,
            client=client,
            public_client=public_client,
            public_activity=public_activity,
            private_activity=private_activity,
            sees_others=(
                [public_client, client]
                if request.param == Permission.PRIVATE
                else [public_client]
            ),
        )

    def test_own_page(self, api, world):
        uid = world["private"].get_id()
        client = world["client"]
        other = world["public_client"]
        for path in (f"/user/{uid}", f"/user-stats/{uid}"):
            assert api.get(path).status_code == 404, path
            assert other.get(path).status_code == 404, path
            r = client.get(path)
            assert r.status_code == 200, path
            assert r.json()["name"] == "secret"
        assert client.get(f"/user-stats/{uid}").json()["stats"]["seconds"] == 1000

        # what the user page asks for, filtered to them
        paths = [
            ("/activities", {"user": uid}),
            ("/games-stats", {"user": uid}),
            ("/platforms-stats", {"user": uid}),
            ("/charts/playtime/by_day", {"user": uid}),
            ("/total", {"users": str(uid)}),
        ]
        for path, params in paths:
            assert api.get(path, params=params).status_code in (401, 404), path
            assert other.get(path, params=params).status_code == 404, path
            r = client.get(path, params=params)
            assert r.status_code == 200, path
        r = client.get("/games-stats", params={"user": uid})
        assert r.json()[0]["stats"]["seconds"] == 1000
        r = client.get("/total", params={"users": str(uid)})
        assert r.json()["seconds"] == 1000
        r = client.get("/activities", params={"user": uid})
        assert [a["id"] for a in r.json()] == [world["private_activity"].get_id()]

    def test_left_out_of_totals(self, api, world):
        game = world["game"]
        platform = world["platform"]
        # not even for themselves, only their own page has their numbers
        for client in (api, *world["sees_others"]):
            r = client.get(f"/game-stats/{game.get_id()}")
            assert r.json()["stats"]["seconds"] == 600
            assert r.json()["stats"]["user_count"] == 1
            assert r.json()["stats"]["activity_count"] == 1
            r = client.get(f"/platform-stats/{platform.get_id()}")
            assert r.json()["stats"]["seconds"] == 600
            assert r.json()["stats"]["user_count"] == 1
            r = client.get("/total")
            assert r.json()["seconds"] == 600
            assert r.json()["user_count"] == 1
            r = client.get("/total", params={"games": str(game.get_id())})
            assert r.json()["seconds"] == 600
            r = client.get("/charts/playtime/by_day", params={"game": game.get_id()})
            assert sum(sum(d["data"]) for d in r.json()["datasets"]) == 600

    def test_game_only_they_played(self, api, world, make_game):
        game = make_game("Secret Game")
        play(world["private"], game, world["platform"], hours_ago=10)
        r = api.get(f"/game-stats/{game.get_id()}")
        assert r.status_code == 200, r.text
        assert r.json()["stats"]["seconds"] == 0
        assert r.json()["stats"]["user_count"] == 0

    def test_left_out_of_lists(self, api, world):
        public_id = world["public"].get_id()
        for client in (api, *world["sees_others"]):
            r = client.get("/users", params={"limit": 100})
            assert [u["id"] for u in r.json()] == [public_id]
            r = client.get("/users-stats")
            assert [u["id"] for u in r.json()] == [public_id]
        for client in world["sees_others"]:
            r = client.get("/users-stats", params={"game": world["game"].get_id()})
            assert [u["id"] for u in r.json()] == [public_id]
            r = client.get("/activities")
            assert [a["id"] for a in r.json()] == [world["public_activity"].get_id()]

    def test_their_activity(self, world):
        aid = world["private_activity"].get_id()
        other = world["public_client"]
        assert other.get(f"/activity/{aid}").status_code == 404
        assert world["client"].get(f"/activity/{aid}").status_code == 200

    def test_not_found_by_id_or_search(self, api, world):
        uid = world["private"].get_id()
        public_id = world["public"].get_id()
        r = api.get(f"/users/{uid},{public_id}")
        assert [u["id"] for u in r.json()] == [public_id]
        r = api.get(f"/users-stats/{uid},{public_id}")
        assert [u["id"] for u in r.json()] == [public_id]
        assert api.get("/users", params={"search": "secret"}).json() == []

    def test_not_playing(self, api, world, make_game):
        LiveActivity.create(
            user=world["private"],
            game=make_game(),
            platform=world["platform"],
            started=now(),
        )
        for client in (api, *world["sees_others"]):
            assert client.get("/playing").json() == {"players": 0}

    def test_not_in_sitemap(self, api, world):
        r = api.get("/sitemap.xml")
        assert f"/user/{world['private'].get_id()}<" not in r.text
        assert f"/user/{world['public'].get_id()}<" in r.text


class TestQuarantined:
    """quarantined users see the whole site, but only with their own stats"""

    @pytest.fixture
    def world(self, make_user, make_game, make_platform):
        """alice only played her own game, bob (quarantined) the shared one too"""
        shared, alices = make_game("Shared"), make_game("Alice's")
        platform = make_platform()
        alice, alice_client = make_user(name="alice")
        bob, client = make_user(
            name="bob", permissions=with_permission(Permission.QUARANTINED)
        )
        alice_activity = play(alice, shared, platform, seconds=600, hours_ago=5)
        play(alice, alices, platform, seconds=600, hours_ago=3)
        bob_activity = play(bob, shared, platform, seconds=1000, hours_ago=1)
        return dict(
            shared=shared.get_id(),
            alices=alices.get_id(),
            platform=platform.get_id(),
            alice=alice.get_id(),
            bob=bob.get_id(),
            alice_activity=alice_activity.get_id(),
            bob_activity=bob_activity.get_id(),
            alice_client=alice_client,
            client=client,
        )

    @pytest.mark.parametrize(
        "path, params",
        [
            ("/user/{alice}", {}),
            ("/user-stats/{alice}", {}),
            ("/activities", {"user": "{alice}"}),
            ("/activity/{alice_activity}", {}),
            ("/games-stats", {"user": "{alice}"}),
            ("/game-stats/{shared}", {"user": "{alice}"}),
            ("/platforms-stats", {"user": "{alice}"}),
            ("/total", {"users": "{alice}"}),
            ("/total", {"users": "{alice},{bob}"}),
            ("/charts/playtime/by_day", {"user": "{alice}"}),
        ],
    )
    def test_others_dont_exist(self, world, path, params):
        path = path.format(**world)
        params = {name: value.format(**world) for name, value in params.items()}
        r = world["client"].get(path, params=params)
        assert r.status_code == 404, r.text

    def test_lists_only_have_themselves(self, world):
        client = world["client"]
        ids = f"{world['alice']},{world['bob']}"
        for path, params in [
            ("/users", {}),
            (f"/users/{ids}", {}),
            ("/users-stats", {}),
            (f"/users-stats/{ids}", {}),
            ("/users-stats", {"game": world["shared"]}),
            ("/users-stats", {"platform": world["platform"]}),
        ]:
            r = client.get(path, params=params)
            assert [u["id"] for u in r.json()] == [world["bob"]], path
        assert client.get("/users", params={"search": "alice"}).json() == []
        r = client.get("/activities")
        assert [a["id"] for a in r.json()] == [world["bob_activity"]]

    def test_only_their_own_stats(self, world):
        client = world["client"]
        for path in (
            f"/game-stats/{world['shared']}",
            f"/platform-stats/{world['platform']}",
        ):
            stats = client.get(path).json()["stats"]
            assert stats["seconds"] == 1000, path
            assert stats["user_count"] == 1, path
        total = client.get("/total").json()
        assert total["seconds"] == 1000
        assert total["user_count"] == 1
        r = client.get("/charts/playtime/by_day")
        assert sum(r.json()["datasets"][0]["data"]) == 1000

    def test_unplayed_games_are_empty(self, world):
        r = world["client"].get(f"/game-stats/{world['alices']}")
        assert r.status_code == 200, r.text
        assert r.json()["stats"]["seconds"] == 0
        assert r.json()["stats"]["user_count"] == 0
        assert r.json()["stats"]["last_activity"] is None
        seconds = {
            game["id"]: game["stats"]["seconds"]
            for game in world["client"].get("/games-stats").json()
        }
        assert seconds == {world["shared"]: 1000, world["alices"]: 0}

    def test_others_are_not_affected(self, api, world):
        for client in (api, world["alice_client"]):
            assert client.get("/total").json()["seconds"] == 1200
            r = client.get("/users")
            assert [u["id"] for u in r.json()] == [world["alice"]]

    def test_only_counts_themselves_playing(self, api, world):
        def players():
            return [c.get("/playing").json()["players"] for c in (world["client"], api)]

        def start(user_id):
            LiveActivity.create(
                user=user_id,
                game=world["shared"],
                platform=world["platform"],
                started=now(),
            )

        start(world["alice"])
        assert players() == [0, 1]
        start(world["bob"])
        assert players() == [1, 1]


class TestLoggedOut:
    """logged out, the site never says who played what, or when"""

    @pytest.fixture
    def world(self, make_user, make_game, make_platform):
        alice, client = make_user(name="alice")
        game = make_game()
        platform = make_platform()
        # 23:00 - 01:00 UTC, all on Mar 2 in Stockholm
        activity = Activity.create(
            user=alice,
            game=game,
            platform=platform,
            seconds=2 * 3600,
            timestamp=datetime.datetime(2026, 3, 2, 1, tzinfo=datetime.timezone.utc),
        )
        return dict(
            user=alice.get_id(),
            game=game.get_id(),
            platform=platform.get_id(),
            activity=activity.get_id(),
            client=client,
        )

    @pytest.mark.parametrize(
        "path, params",
        [
            ("/activities", {}),
            ("/activities", {"user": "{user}"}),
            ("/activities", {"game": "{game}"}),
            ("/activity/{activity}", {}),
            # what a user played
            ("/games-stats", {"user": "{user}"}),
            ("/games-stats/{game}", {"user": "{user}"}),
            ("/game-stats/{game}", {"user": "{user}"}),
            ("/platforms-stats", {"user": "{user}"}),
            ("/platforms-stats/{platform}", {"user": "{user}"}),
            ("/platform-stats/{platform}", {"user": "{user}"}),
            # who played it
            ("/users-stats", {"game": "{game}"}),
            ("/users-stats", {"platform": "{platform}"}),
            ("/users-stats/{user}", {"game": "{game}"}),
            ("/users-stats/{user}", {"platform": "{platform}"}),
            ("/user-stats/{user}", {"game": "{game}"}),
            ("/user-stats/{user}", {"platform": "{platform}"}),
            ("/total", {"users": "{user}", "games": "{game}"}),
            ("/total", {"users": "{user}", "platforms": "{platform}"}),
            ("/charts/playtime/by_day", {"user": "{user}", "game": "{game}"}),
            ("/charts/playtime/by_day", {"user": "{user}", "platform": "{platform}"}),
            # when they played
            ("/users-stats", {"after": "1"}),
            ("/users-stats", {"before": "1900000000000"}),
            ("/users-stats", {"sort": "last_activity"}),
            ("/users-stats/{user}", {"after": "1"}),
            ("/users-stats/{user}", {"sort": "last_activity"}),
            ("/user-stats/{user}", {"after": "1"}),
            ("/total", {"users": "{user}", "after": "1"}),
            ("/total", {"users": "{user}", "before": "1900000000000"}),
            ("/charts/playtime/by_day", {"user": "{user}"}),
            ("/charts/playtime/by_day", {"user": "{user}", "after": "1"}),
        ],
    )
    def test_needs_login(self, api, world, path, params):
        path = path.format(**world)
        params = {name: value.format(**world) for name, value in params.items()}
        assert api.get(path, params=params).status_code == 401
        bad_token = {"Authorization": "Bearer nope"}
        assert api.get(path, params=params, headers=bad_token).status_code == 401
        r = world["client"].get(path, params=params)
        assert r.status_code == 200, r.text

    @pytest.mark.parametrize(
        "path, params",
        [
            ("/user/{user}", {}),
            ("/user-stats/{user}", {}),
            ("/users", {}),
            ("/users-stats", {"search": "alice"}),
            ("/total", {"users": "{user}"}),
            ("/total", {"games": "{game}", "after": "1"}),
            ("/charts/playtime/by_day", {"game": "{game}", "after": "1"}),
            ("/games-stats", {"platform": "{platform}", "after": "1"}),
            ("/platforms-stats", {"game": "{game}", "after": "1"}),
        ],
    )
    def test_still_public(self, api, world, path, params):
        path = path.format(**world)
        params = {name: value.format(**world) for name, value in params.items()}
        r = api.get(path, params=params)
        assert r.status_code == 200, r.text

    def test_no_last_activity_on_users(self, api, world):
        user_id = world["user"]

        def last_activities(client):
            users = [
                client.get(f"/user-stats/{user_id}").json(),
                *client.get(f"/users-stats/{user_id}").json(),
                *client.get("/users-stats").json(),
            ]
            total = client.get("/total", params={"users": user_id}).json()
            return [
                *(u["stats"]["last_activity"] for u in users),
                total["last_activity"],
            ]

        assert last_activities(api) == [None] * 4
        assert None not in last_activities(world["client"])
        # fine for everyone together, and for games
        assert api.get("/total").json()["last_activity"]
        game = api.get(f"/game-stats/{world['game']}").json()
        assert game["stats"]["last_activity"]

    def test_heatmap_time_zone(self, api, world):
        def days(client, **params):
            params["tz"] = "Europe/Stockholm"
            r = client.get("/charts/playtime/by_day", params=params)
            assert r.status_code == 200, r.text
            return r.json()["labels"]

        assert days(world["client"], user=world["user"]) == ["2026-03-02"]
        assert days(api, game=world["game"]) == ["2026-03-02"]
