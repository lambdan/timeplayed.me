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
        user, _ = make_user(name="alice", display_name="Alice", discord_id="1234")
        r = api.get(f"/user/{user.get_id()}")
        assert r.status_code == 200
        assert r.json()["name"] == "alice"
        assert r.json()["display_name"] == "Alice"
        assert r.json()["discord_id"] == "1234"

    def test_hidden(self, api, make_user, make_game, make_platform):
        user, client = make_user(
            name="badname",
            display_name="Bad Name",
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
            assert r.json()["display_name"] == hidden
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

    def test_force_username(self, api, make_user, make_game, make_platform):
        user, client = make_user(
            name="goodname",
            display_name="Bad Name",
            discord_id="1234",
            permissions=with_permission(Permission.FORCE_USERNAME),
        )
        play(user, make_game(), make_platform())

        for r in (
            api.get(f"/user/{user.get_id()}"),
            api.get(f"/user-stats/{user.get_id()}"),
            client.get("/who_am_i"),
        ):
            assert r.status_code == 200
            assert r.json()["name"] == "goodname"
            assert r.json()["display_name"] == "goodname"
            assert r.json()["discord_id"] == "1234"

        r = api.get("/users", params={"sort": "name"})
        assert [u["display_name"] for u in r.json()] == ["goodname"]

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

    def test_admin_overrides_stay(self, make_user):
        user, client = make_user(
            permissions=with_permission(
                Permission.FORCE_USERNAME, Permission.HIDE_AVATAR
            )
        )
        r = client.put("/settings", json={"anonymous": False})
        assert r.status_code == 200, r.text
        assert Permission.FORCE_USERNAME in r.json()["permissions"]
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
        """a public and a private user who played the same game"""
        game = make_game()
        platform = make_platform()
        public, public_client = make_user(name="public")
        private, client = make_user(
            name="secret",
            display_name="Secret",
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
            ("/activity/newest", {"user": uid}),
            ("/activity/oldest", {"user": uid}),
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
        for client in (api, world["client"]):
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
        for client in (api, world["client"], world["public_client"]):
            r = client.get("/users", params={"limit": 100})
            assert [u["id"] for u in r.json()] == [public_id]
            r = client.get("/users-stats")
            assert [u["id"] for u in r.json()] == [public_id]
        for client in (world["client"], world["public_client"]):
            r = client.get("/users-stats", params={"game": world["game"].get_id()})
            assert [u["id"] for u in r.json()] == [public_id]
            r = client.get("/activities")
            assert [a["id"] for a in r.json()] == [world["public_activity"].get_id()]
            r = client.get("/activity/newest")
            assert r.json()["id"] == world["public_activity"].get_id()

    def test_their_activity(self, world):
        aid = world["private_activity"].get_id()
        other = world["public_client"]
        assert other.get(f"/activity/{aid}").status_code == 404
        assert world["client"].get(f"/activity/{aid}").status_code == 200
        assert other.get(f"/activities/{aid}").json() == []
        assert len(world["client"].get(f"/activities/{aid}").json()) == 1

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
        assert api.get("/playing").json() == {"players": 0}
        assert world["client"].get("/playing").json() == {"players": 0}

    def test_not_in_sitemap(self, api, world):
        r = api.get("/sitemap.xml")
        assert f"/user/{world['private'].get_id()}<" not in r.text
        assert f"/user/{world['public'].get_id()}<" in r.text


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
            ("/activities/{activity}", {}),
            ("/activity/{activity}", {}),
            ("/activity/newest", {}),
            ("/activity/oldest", {"user": "{user}"}),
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
            ("/charts/playtime/by_day", {"user": "{user}"}),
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

    def test_heatmap_ignores_the_time_zone(self, api, world):
        def days(client, **params):
            params["tz"] = "Europe/Stockholm"
            r = client.get("/charts/playtime/by_day", params=params)
            assert r.status_code == 200, r.text
            return r.json()["labels"]

        assert days(api, user=world["user"]) == ["2026-03-01", "2026-03-02"]
        assert days(world["client"], user=world["user"]) == ["2026-03-02"]
        # not about one user
        assert days(api, game=world["game"]) == ["2026-03-02"]
