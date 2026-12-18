from conftest import Api
from tpbackend.operations import add_session
from tpbackend.storage import User


class TestWhoAmI:
    def test_requires_token(self, api):
        assert api.get("/who_am_i").status_code in (401, 403)

    def test_bad_token(self, make_user):
        make_user()
        assert Api("not-a-real-token").get("/who_am_i").status_code == 401

    def test_who_am_i(self, make_user):
        user, client = make_user(name="alice")
        r = client.get("/who_am_i")
        assert r.status_code == 200
        assert r.json()["id"] == user.get_id()
        assert r.json()["name"] == "alice"

    def test_has_permissions(self, make_user):
        _, client = make_user(name="alice", permissions=["commands", "admin"])
        r = client.get("/who_am_i")
        assert r.status_code == 200
        assert r.json()["permissions"] == ["commands", "admin"]


class TestNewUser:
    def test_fresh_user_works_everywhere(self, make_game, make_platform):
        # how the discord bot and oblivionis sync create users, used right away
        user, created = User.get_or_create(discord_id="123", defaults={"name": "new"})
        assert created
        game = make_game()

        ps5 = make_platform("ps5")
        activity, error = add_session(user=user, game=game, seconds=60, platform=ps5)
        assert error is None and activity
        assert activity.get_platform() == ps5


class TestSyncDisplayName:
    def test_blank_falls_back_to_username(self):
        user = User.create(name="discordguy", display_name="Old Name")
        user.sync_display_name("\u3164\u3164")
        user = User.get_by_id(user.get_id())
        assert user.display_name is None
        assert user.get_display_name() == "discordguy"

    def test_synced(self):
        user = User.create(name="discordguy")
        user.sync_display_name(" New Name ")
        assert User.get_by_id(user.get_id()).get_display_name() == "New Name"


class TestUsers:
    def test_everyone_by_default(self, api, make_user):
        ids = [make_user(name=f"user{i}")[0].get_id() for i in range(3)]
        r = api.get("/users")
        assert r.status_code == 200, r.text
        assert [u["id"] for u in r.json()] == ids


class TestLastActive:
    def test_set_by_requests(self, make_user):
        user, client = make_user()
        assert user.get_last_active() is None
        assert client.get("/who_am_i").status_code == 200
        first = User.get_by_id(user.get_id()).get_last_active()
        assert first is not None
        # written at most every few minutes
        assert client.get("/who_am_i").status_code == 200
        assert User.get_by_id(user.get_id()).get_last_active() == first

    def test_not_set_without_logging_in(self, api, make_user):
        user, _ = make_user()
        assert api.get("/playing").status_code == 200
        assert User.get_by_id(user.get_id()).get_last_active() is None

    def test_by_discord_id(self, make_user):
        user, _ = make_user(discord_id="777")
        other, _ = make_user(name="other", discord_id="778")
        User.mark_active_by_discord_id("777")
        first = User.get_by_id(user.get_id()).get_last_active()
        assert first is not None
        assert User.get_by_id(other.get_id()).get_last_active() is None
        # written at most every few minutes
        User.mark_active_by_discord_id("777")
        assert User.get_by_id(user.get_id()).get_last_active() == first
