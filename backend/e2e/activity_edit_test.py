import datetime

from tpbackend.storage import Activity

UTC = datetime.timezone.utc


def make_activity(user, game, platform, hidden=False) -> Activity:
    return Activity.create(
        user=user,
        game=game,
        platform=platform,
        seconds=600,
        timestamp=datetime.datetime(2026, 1, 1, tzinfo=UTC),
        hidden=hidden,
    )


class TestPatchActivityPlatform:
    def test_own_activity(self, make_user, make_game, make_platform):
        user, client = make_user()
        ps4 = make_platform("ps4")
        ps5 = make_platform("ps5")
        activity = make_activity(user, make_game(), ps4)

        r = client.patch(
            f"/activity/{activity.get_id()}",
            json={"platform_id": ps5.get_id()},
        )
        assert r.status_code == 200, r.text
        assert r.json()["platform_id"] == ps5.get_id()
        changed = Activity.get_by_id(activity.get_id())
        assert changed.get_platform() == ps5
        assert any(
            f"{user.get_name()}: Platform changed from 'ps4'" in h
            for h in changed.get_history()
        )

    def test_hidden_activity(self, make_user, make_game, make_platform):
        user, client = make_user()
        ps5 = make_platform("ps5")
        activity = make_activity(user, make_game(), make_platform("ps4"), hidden=True)
        r = client.patch(
            f"/activity/{activity.get_id()}",
            json={"platform_id": ps5.get_id()},
        )
        assert r.status_code == 200, r.text

    def test_someone_elses_activity(self, make_user, make_game, make_platform):
        alice, _ = make_user("alice")
        _, bob = make_user("bob")
        ps4 = make_platform("ps4")
        activity = make_activity(alice, make_game(), ps4)

        r = bob.patch(
            f"/activity/{activity.get_id()}",
            json={"platform_id": make_platform("ps5").get_id()},
        )
        assert r.status_code == 403
        assert Activity.get_by_id(activity.get_id()).get_platform() == ps4

    def test_not_found(self, make_user, make_game, make_platform):
        user, client = make_user()
        activity = make_activity(user, make_game(), make_platform("ps4"))
        r = client.patch("/activity/999", json={"platform_id": 1})
        assert r.status_code == 404
        r = client.patch(f"/activity/{activity.get_id()}", json={"platform_id": 999})
        assert r.status_code == 404

    def test_requires_token(self, api, make_user, make_game, make_platform):
        user, _ = make_user()
        activity = make_activity(user, make_game(), make_platform("ps4"))
        r = api.patch(f"/activity/{activity.get_id()}", json={"platform_id": 1})
        assert r.status_code in (401, 403)


class TestEditPermission:
    def test_requires_manual_activity(self, make_user, make_game, make_platform):
        # everything but manual_activity
        user, client = make_user(permissions=["commands", "discord_tracking"])
        old = make_game("Old")
        ps4 = make_platform("ps4")
        activity = make_activity(user, old, ps4)
        path = f"/activity/{activity.get_id()}"

        r = client.patch(path, json={"game_id": make_game("New").get_id()})
        assert r.status_code == 403
        r = client.patch(path, json={"platform_id": make_platform("ps5").get_id()})
        assert r.status_code == 403

        unchanged = Activity.get_by_id(activity.get_id())
        assert unchanged.get_game() == old
        assert unchanged.get_platform() == ps4

        # deleting can't inflate anything, so it needs no permission
        assert client.delete(path).status_code == 200


class TestPatchActivityGame:
    def test_own_activity(self, make_user, make_game, make_platform):
        user, client = make_user()
        emulator = make_game("RetroArch")
        game = make_game("Super Mario World")
        activity = make_activity(user, emulator, make_platform())

        r = client.patch(
            f"/activity/{activity.get_id()}", json={"game_id": game.get_id()}
        )
        assert r.status_code == 200, r.text
        assert r.json()["game_id"] == game.get_id()
        changed = Activity.get_by_id(activity.get_id())
        assert changed.get_game() == game
        assert any("Game changed from 'RetroArch'" in h for h in changed.get_history())

    def test_someone_elses_activity(self, make_user, make_game, make_platform):
        alice, _ = make_user("alice")
        _, bob = make_user("bob")
        old = make_game("Old")
        activity = make_activity(alice, old, make_platform())

        r = bob.patch(
            f"/activity/{activity.get_id()}",
            json={"game_id": make_game("New").get_id()},
        )
        assert r.status_code == 403
        assert Activity.get_by_id(activity.get_id()).get_game() == old

    def test_not_found(self, make_user, make_game, make_platform):
        user, client = make_user()
        old = make_game("Old")
        activity = make_activity(user, old, make_platform())

        r = client.patch("/activity/999", json={"game_id": old.get_id()})
        assert r.status_code == 404
        r = client.patch(f"/activity/{activity.get_id()}", json={"game_id": 999})
        assert r.status_code == 404
        assert Activity.get_by_id(activity.get_id()).get_game() == old

    def test_already_playing_that_game(self, make_user, make_game, make_platform):
        """otherwise adding and changing the game over and over would stack up playtime"""
        user, client = make_user()
        old = make_game("Old")
        new = make_game("New")
        ps5 = make_platform("ps5")
        make_activity(user, new, make_platform("switch"))
        activity = make_activity(user, old, ps5)

        r = client.patch(
            f"/activity/{activity.get_id()}", json={"game_id": new.get_id()}
        )
        assert r.status_code == 400
        assert Activity.get_by_id(activity.get_id()).get_game() == old

    def test_someone_else_playing_that_game(self, make_user, make_game, make_platform):
        user, client = make_user()
        other, _ = make_user("other")
        new = make_game("New")
        ps5 = make_platform("ps5")
        make_activity(other, new, ps5)
        activity = make_activity(user, make_game("Old"), ps5)

        r = client.patch(
            f"/activity/{activity.get_id()}", json={"game_id": new.get_id()}
        )
        assert r.status_code == 200, r.text

    def test_hidden_game(self, make_user, make_game, make_platform):
        user, client = make_user()
        activity = make_activity(user, make_game(), make_platform())
        hidden = make_game("Hidden", hidden=True)
        r = client.patch(
            f"/activity/{activity.get_id()}", json={"game_id": hidden.get_id()}
        )
        assert r.status_code == 200, r.text

    def test_requires_token(self, api, make_user, make_game, make_platform):
        user, _ = make_user()
        activity = make_activity(user, make_game(), make_platform())
        r = api.patch(f"/activity/{activity.get_id()}", json={"game_id": 1})
        assert r.status_code in (401, 403)


class TestPatchActivityBoth:
    def test_game_and_platform(self, make_user, make_game, make_platform):
        user, client = make_user()
        game = make_game("Super Mario World")
        snes = make_platform("snes")
        activity = make_activity(user, make_game("RetroArch"), make_platform("pc"))

        r = client.patch(
            f"/activity/{activity.get_id()}",
            json={"game_id": game.get_id(), "platform_id": snes.get_id()},
        )
        assert r.status_code == 200, r.text
        changed = Activity.get_by_id(activity.get_id())
        assert changed.get_game() == game
        assert changed.get_platform() == snes

    def test_bad_id_changes_nothing(self, make_user, make_game, make_platform):
        user, client = make_user()
        old = make_game("Old")
        activity = make_activity(user, old, make_platform())

        r = client.patch(
            f"/activity/{activity.get_id()}",
            json={"game_id": make_game("New").get_id(), "platform_id": 999},
        )
        assert r.status_code == 404
        assert Activity.get_by_id(activity.get_id()).get_game() == old

    def test_null_and_empty(self, make_user, make_game, make_platform):
        user, client = make_user()
        old = make_game("Old")
        ps4 = make_platform("ps4")
        activity = make_activity(user, old, ps4)
        path = f"/activity/{activity.get_id()}"

        assert client.patch(path, json={"game_id": None}).status_code == 400
        assert client.patch(path, json={"platform_id": None}).status_code == 400
        r = client.patch(path, json={})
        assert r.status_code == 200, r.text
        unchanged = Activity.get_by_id(activity.get_id())
        assert unchanged.get_game() == old
        assert unchanged.get_platform() == ps4


class TestPatchActivitySeconds:
    # make_activity ends then, and is 600 seconds long
    ENDED = datetime.datetime(2026, 1, 1, tzinfo=UTC)
    STARTED = ENDED - datetime.timedelta(seconds=600)

    def test_cuts_the_end(self, make_user, make_game, make_platform):
        user, client = make_user()
        activity = make_activity(user, make_game(), make_platform())

        r = client.patch(f"/activity/{activity.get_id()}", json={"seconds": 400})
        assert r.status_code == 200, r.text
        assert r.json()["seconds"] == 400
        changed = Activity.get_by_id(activity.get_id())
        assert changed.get_seconds() == 400
        assert changed.get_started() == self.STARTED
        assert changed.get_ended() == self.STARTED + datetime.timedelta(seconds=400)
        assert any(
            f"{user.get_name()}: Seconds changed from 600 to 400" in h
            for h in changed.get_history()
        )

    def test_cuts_the_start(self, make_user, make_game, make_platform):
        user, client = make_user()
        activity = make_activity(user, make_game(), make_platform())

        r = client.patch(
            f"/activity/{activity.get_id()}", json={"seconds": 400, "cut": "start"}
        )
        assert r.status_code == 200, r.text
        changed = Activity.get_by_id(activity.get_id())
        assert changed.get_started() == self.ENDED - datetime.timedelta(seconds=400)
        assert changed.get_ended() == self.ENDED

    def test_bad_values_change_nothing(self, make_user, make_game, make_platform):
        user, client = make_user()
        activity = make_activity(user, make_game(), make_platform())
        path = f"/activity/{activity.get_id()}"

        # the minimum is 30 (docker-compose.yml)
        for seconds in (601, 29, 0, -1, None):
            r = client.patch(path, json={"seconds": seconds})
            assert r.status_code == 400, f"{seconds}: {r.text}"
        r = client.patch(path, json={"seconds": 400, "cut": "middle"})
        assert r.status_code == 422
        unchanged = Activity.get_by_id(activity.get_id())
        assert unchanged.get_seconds() == 600
        assert unchanged.get_ended() == self.ENDED

        assert client.patch(path, json={"seconds": 600}).status_code == 200
        assert client.patch(path, json={"seconds": 30}).status_code == 200

    def test_someone_elses_activity(self, make_user, make_game, make_platform):
        alice, _ = make_user("alice")
        _, bob = make_user("bob")
        activity = make_activity(alice, make_game(), make_platform())

        r = bob.patch(f"/activity/{activity.get_id()}", json={"seconds": 400})
        assert r.status_code == 403
        assert Activity.get_by_id(activity.get_id()).get_seconds() == 600

    def test_needs_no_permission(self, make_user, make_game, make_platform):
        user, client = make_user(permissions=[])
        old = make_game("Old")
        activity = make_activity(user, old, make_platform())
        path = f"/activity/{activity.get_id()}"

        # not a way around the permission for the game
        r = client.patch(
            path, json={"seconds": 400, "game_id": make_game("New").get_id()}
        )
        assert r.status_code == 403
        assert Activity.get_by_id(activity.get_id()).get_seconds() == 600

        assert client.patch(path, json={"seconds": 400}).status_code == 200
