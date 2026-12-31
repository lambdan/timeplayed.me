import datetime

import pytest

from tpbackend.discord import presence as discord_presence
from tpbackend.discord import sessions
from tpbackend.discord.presence import Playing
from tpbackend.permissions import DEFAULT_PERMISSIONS, Permission
from tpbackend.storage import (
    Activity,
    DiscordPresence,
    Game,
    LiveActivity,
    Platform,
    User,
)
from tpbackend.utils2 import dt_to_ts, now


def minutes_ago(n: float) -> datetime.datetime:
    return now() - datetime.timedelta(minutes=n)


def ts(dt: datetime.datetime) -> int:
    return dt_to_ts(dt)


def presence(discord_user_id: str, game_name: str, platform: str, **kwargs):
    defaults = dict(
        discord_user_name="someone",
        started=minutes_ago(30),
        last_seen=minutes_ago(1),
    )
    return DiscordPresence.create(
        discord_user_id=discord_user_id,
        game_name=game_name,
        platform=platform,
        **(defaults | kwargs),
    )


@pytest.fixture
def ps5(make_platform):
    return make_platform("ps5")


def players(client) -> int:
    r = client.get("/playing")
    assert r.status_code == 200, r.text
    # only the number, nothing about who or what
    assert list(r.json()) == ["players"]
    return r.json()["players"]


class TestPlaying:
    def test_nothing(self, api):
        assert players(api) == 0

    def test_manual(self, api, make_user, make_game, ps5):
        alice, _ = make_user(name="alice", permissions=DEFAULT_PERMISSIONS)
        bob, _ = make_user(name="bob", permissions=DEFAULT_PERMISSIONS)
        game = make_game()
        for user in (alice, bob):
            LiveActivity.create(
                user=user, game=game, platform=ps5, started=minutes_ago(10)
            )
        assert players(api) == 2

    def test_manual_inactive_is_left_out(self, api, make_user, make_game, ps5):
        # started long ago, and they haven't been seen since: likely closed the tab
        user, client = make_user(permissions=DEFAULT_PERMISSIONS)
        LiveActivity.create(
            user=user, game=make_game(), platform=ps5, started=minutes_ago(9 * 60)
        )
        assert players(api) == 0
        # so they can still stop or abort it, which also makes them active again
        assert client.get("/activity/live").status_code == 200
        assert players(api) == 1

    def test_manual_long_but_active_is_there(self, api, make_user, make_game, ps5):
        user, _ = make_user(
            permissions=DEFAULT_PERMISSIONS, last_active=minutes_ago(7 * 60)
        )
        LiveActivity.create(
            user=user, game=make_game(), platform=ps5, started=minutes_ago(20 * 60)
        )
        assert players(api) == 1

    def test_discord(self, api, make_user, make_game, ps5):
        make_user(discord_id="555", permissions=DEFAULT_PERMISSIONS)
        make_game("Some Game")
        presence("555", "Some Game", "ps5")
        assert players(api) == 1

    def test_discord_skipped(self, api, make_user, make_game, ps5):
        make_user(name="a", discord_id="1", permissions=DEFAULT_PERMISSIONS)
        make_user(name="b", discord_id="2", permissions=[])
        make_game("Known")
        make_game("Hidden", hidden=True)
        # stored nowhere
        presence("1", "\u3164", "ps5")
        # hidden game
        presence("1", "Hidden", "ps5")
        # not seen for a while, the bot was down
        presence("1", "Known", "ps5", last_seen=minutes_ago(10))
        # no discord_tracking
        presence("2", "Known", "ps5")
        # no user yet
        presence("3", "Known", "ps5")
        assert players(api) == 0

    def test_new_user_and_game_count_right_away(self, api):
        discord_presence.update(
            "777", "newguy", [Playing("Brand New Game", "switch2", None)], now()
        )

        assert User.get_or_none(User.discord_id == "777")
        # created when the session is stored
        assert Game.select().count() == 0
        assert Platform.select().count() == 0
        assert players(api) == 1

    def test_too_short_session_creates_no_game(self, api, monkeypatch):
        monkeypatch.setattr(sessions, "MINIMUM_SESSION_LENGTH", 30)
        start = now()
        playing = [Playing("Some Launcher", "pc", None)]
        discord_presence.update("777", "newguy", playing, start)
        discord_presence.update(
            "777", "newguy", [], start + datetime.timedelta(seconds=10)
        )

        assert DiscordPresence.select().count() == 0
        assert Game.select().count() == 0
        assert players(api) == 0

    def test_child_of_hidden_game_is_skipped(self, api, make_user, make_game, ps5):
        user, _ = make_user(permissions=DEFAULT_PERMISSIONS)
        parent = make_game("Parent", hidden=True)
        child = make_game("Child", parent=parent)
        LiveActivity.create(
            user=user, game=child, platform=ps5, started=minutes_ago(10)
        )
        assert players(api) == 0

    def test_player_is_counted_once(self, api, make_user, make_game, ps5):
        user, _ = make_user(discord_id="555", permissions=DEFAULT_PERMISSIONS)
        game = make_game("Some Game")
        make_game("Other Game")
        LiveActivity.create(user=user, game=game, platform=ps5, started=minutes_ago(10))
        presence("555", "Some Game", "ps5")
        presence("555", "Other Game", "ps5")
        assert players(api) == 1


class TestUserPlaying:
    @pytest.fixture
    def alice(self, make_user):
        return make_user(
            name="alice", discord_id="555", permissions=DEFAULT_PERMISSIONS
        )

    @staticmethod
    def playing(client, user):
        r = client.get(f"/user/{user.get_id()}/playing")
        assert r.status_code == 200, r.text
        return r.json()

    def test_requires_login(self, api, alice):
        user, _ = alice
        assert api.get(f"/user/{user.get_id()}/playing").status_code == 401

    def test_unknown_user(self, viewer):
        assert viewer.get("/user/999/playing").status_code == 404

    def test_nothing(self, viewer, alice):
        assert self.playing(viewer, alice[0]) == []

    def test_manual_and_discord(self, viewer, alice, make_user, make_game, ps5):
        user, client = alice
        manual, discord = make_game("Manual"), make_game("Discord")
        live = LiveActivity.create(
            user=user, game=manual, platform=ps5, started=minutes_ago(50)
        )
        discord_started = minutes_ago(40)
        presence("555", "Discord", "ps5", discord_started=discord_started)
        # someone else
        other, _ = make_user(name="other", permissions=DEFAULT_PERMISSIONS)
        LiveActivity.create(
            user=other, game=make_game("Other"), platform=ps5, started=minutes_ago(5)
        )

        expected = [
            {
                "game_id": discord.get_id(),
                "game_name": None,
                "platform_id": ps5.get_id(),
                "started": ts(discord_started),
            },
            {
                "game_id": manual.get_id(),
                "game_name": None,
                "platform_id": ps5.get_id(),
                "started": live.get_started_timestamp(),
            },
        ]
        assert self.playing(viewer, user) == expected
        assert self.playing(client, user) == expected

    def test_tracked_both_ways_is_there_once(self, viewer, alice, make_game, ps5):
        user, _ = alice
        game = make_game("Some Game")
        LiveActivity.create(user=user, game=game, platform=ps5, started=minutes_ago(10))
        presence("555", "Some Game", "ps5")
        assert [p["game_id"] for p in self.playing(viewer, user)] == [game.get_id()]

    @pytest.mark.parametrize("flagged", ["own", "parent"])
    def test_nsfw_only_for_themselves(self, viewer, alice, make_game, ps5, flagged):
        user, client = alice
        if flagged == "own":
            game = make_game("Naughty", nsfw=True)
        else:
            game = make_game("Naughty", parent=make_game("Parent", nsfw=True))
        LiveActivity.create(user=user, game=game, platform=ps5, started=minutes_ago(10))
        presence("555", "Naughty", "ps5")
        assert self.playing(viewer, user) == []
        assert [p["game_id"] for p in self.playing(client, user)] == [game.get_id()]

    def test_hidden_is_left_out(self, viewer, alice, make_game, ps5):
        user, _ = alice
        make_game("Overlay", hidden=True)
        presence("555", "Overlay", "ps5")
        assert self.playing(viewer, user) == []

    def test_new_game_has_discords_name(self, viewer, alice):
        user, client = alice
        discord_started = minutes_ago(40)
        presence(
            "555", "New Game with Medal", "switch2", discord_started=discord_started
        )
        expected = [
            {
                "game_id": None,
                "game_name": "New Game",
                "platform_id": None,
                "started": ts(discord_started),
            }
        ]
        assert self.playing(viewer, user) == expected
        assert self.playing(client, user) == expected

    def test_pending_game_has_no_name(self, viewer, alice, make_game, ps5):
        user, _ = alice
        make_game("Rude Name", approved=False)
        presence("555", "Rude Name", "ps5")
        [playing] = self.playing(viewer, user)
        r = viewer.get(f"/game/{playing['game_id']}")
        assert r.json()["name"] == "<pending game>"

    @pytest.mark.parametrize("permission", [Permission.PRIVATE, Permission.QUARANTINED])
    def test_private(self, viewer, make_user, make_game, ps5, permission):
        user, client = make_user(
            name="secret", permissions=[*DEFAULT_PERMISSIONS, permission]
        )
        LiveActivity.create(
            user=user, game=make_game(), platform=ps5, started=minutes_ago(10)
        )
        r = viewer.get(f"/user/{user.get_id()}/playing")
        assert r.status_code == 404
        assert len(self.playing(client, user)) == 1

    def test_quarantined_viewer(self, alice, make_user):
        _, client = make_user(
            name="bob", permissions=[*DEFAULT_PERMISSIONS, Permission.QUARANTINED]
        )
        r = client.get(f"/user/{alice[0].get_id()}/playing")
        assert r.status_code == 404


class TestOwnDiscordPlaying:
    def test_requires_login(self, api):
        assert api.get("/activity/live/discord").status_code == 401

    def test_nothing(self, make_user):
        _, client = make_user(discord_id="555", permissions=DEFAULT_PERMISSIONS)
        r = client.get("/activity/live/discord")
        assert r.status_code == 200, r.text
        assert r.json() == []

    def test_playing(self, make_user):
        _, client = make_user(discord_id="555", permissions=DEFAULT_PERMISSIONS)
        discord_started = minutes_ago(40)
        # not in the database yet
        presence("555", "Some Game", "ps5", discord_started=discord_started)
        # someone else
        make_user(name="other", discord_id="666", permissions=DEFAULT_PERMISSIONS)
        presence("666", "Other Game", "ps5")

        assert client.get("/activity/live/discord").json() == [
            {
                "game_name": "Some Game",
                "platform": "ps5",
                "game_id": None,
                "platform_id": None,
                "started": ts(discord_started),
            }
        ]

    def test_stored_game_and_platform(self, make_user, make_game, make_platform):
        """the ids are the ones it's stored on: aliases and the user's own OS"""
        _, client = make_user(
            discord_id="555", permissions=DEFAULT_PERMISSIONS, pc_platform="linux"
        )
        game = make_game("Some Game", aliases=["Some Game Beta"])
        linux = make_platform("linux")
        presence("555", "Some Game Beta with Medal", "pc")

        [playing] = client.get("/activity/live/discord").json()
        assert playing["game_name"] == "Some Game Beta with Medal"
        assert playing["game_id"] == game.get_id()
        assert playing["platform_id"] == linux.get_id()

    def test_private_is_not_counted_but_sees_their_own(
        self, api, make_user, make_game, ps5
    ):
        _, client = make_user(
            discord_id="555", permissions=DEFAULT_PERMISSIONS + [Permission.PRIVATE]
        )
        make_game("Some Game")
        presence("555", "Some Game", "ps5")

        assert players(api) == 0
        [playing] = client.get("/activity/live/discord").json()
        assert playing["game_name"] == "Some Game"

    def test_skipped(self, make_user, make_game, ps5):
        _, client = make_user(discord_id="555", permissions=DEFAULT_PERMISSIONS)
        make_game("Known")
        make_game("Hidden", hidden=True)
        presence("555", "Hidden", "ps5")
        presence("555", "Known", "ps5", last_seen=minutes_ago(10))
        assert client.get("/activity/live/discord").json() == []

    def test_without_discord_tracking(self, make_user, make_game, ps5):
        _, client = make_user(discord_id="555", permissions=[])
        make_game("Known")
        presence("555", "Known", "ps5")
        assert client.get("/activity/live/discord").json() == []


class TestAdminLive:
    def test_list(self, make_user, make_game, ps5):
        _, admin = make_user(name="admin", permissions=["admin"])
        user, _ = make_user(name="alice")
        game = make_game("Some Game")
        started = minutes_ago(10)
        live = LiveActivity.create(user=user, game=game, platform=ps5, started=started)

        r = admin.get("/admin/live")
        assert r.status_code == 200, r.text
        assert r.json() == [
            {
                "id": live.get_id(),
                "user_id": user.get_id(),
                "user_name": "alice",
                "game_id": game.get_id(),
                "game_name": "Some Game",
                "platform_id": ps5.get_id(),
                "platform_abbreviation": "ps5",
                "started": ts(started),
            }
        ]

    def test_requires_admin(self, make_user):
        _, client = make_user(name="regular")
        assert client.get("/admin/live").status_code == 403

    def test_discard(self, make_user, make_game, ps5):
        admin_user, admin = make_user(name="admin", permissions=["admin"])
        user, _ = make_user(name="alice")
        live = LiveActivity.create(
            user=user,
            game=make_game("Echo"),
            platform=ps5,
            started=datetime.datetime(2026, 7, 30, 2, 16, tzinfo=datetime.UTC),
        )

        r = admin.delete(f"/admin/live/{live.get_id()}")
        assert r.status_code == 200, r.text
        assert LiveActivity.select().count() == 0
        # nothing stored
        assert Activity.select().count() == 0
        [entry] = User.get_by_id(user.get_id()).get_history_entries()
        assert entry.get_actor() == admin_user
        assert (
            entry.message
            == "Manual tracking discarded by admin (game: 'Echo', platform: 'ps5', started: 2026-07-30T02:16:00Z)"
        )

    def test_discard_missing(self, make_user):
        _, admin = make_user(name="admin", permissions=["admin"])
        assert admin.delete("/admin/live/123").status_code == 404
