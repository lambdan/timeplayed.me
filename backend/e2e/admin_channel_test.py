import datetime

import pytest

from tpbackend import storage
from tpbackend.discord import admin_channel
from tpbackend.operations import add_session
from tpbackend.storage import Game, Platform, User
from tpbackend.utils2 import now


@pytest.fixture
def told(monkeypatch):
    messages = []
    monkeypatch.setenv("TIMEPLAYED_URL", "https://timeplayed.test")
    monkeypatch.setattr(admin_channel, "tell_admins", messages.append)
    monkeypatch.setattr(storage, "created_listeners", [admin_channel.announce_created])
    return messages


def test_created(told):
    user, _ = User.from_discord(555, "bob")
    game = Game.create(name="Roblox")
    platform, _ = Platform.get_or_create(abbreviation="ps5")
    url = "https://timeplayed.test/admin"
    assert told == [
        f"New user created: bob <{url}?tab=users&id={user.get_id()}>",
        f"New game created: Roblox <{url}?tab=games&id={game.get_id()}>",
        f"New platform created: ps5 <{url}?tab=platforms&id={platform.get_id()}>",
    ]


def test_only_once(told):
    for _ in range(2):
        User.from_discord(555, "bob")
        platform, _ = Platform.get_or_create(abbreviation="ps5")
        platform.set_name("PlayStation 5")
        platform.save()
    assert len(told) == 2


def test_long_activity(told, make_user, make_game, make_platform):
    user, _ = make_user(name="bob")
    game = make_game("Roblox")
    platform = make_platform()
    start = now() - datetime.timedelta(days=5)
    told.clear()

    def play(hours_from: int, hours_to: int, game=game) -> int:
        activity, err = add_session(
            user=user,
            game=game,
            platform=platform,
            seconds=(hours_to - hours_from) * 3600,
            timestamp=start + datetime.timedelta(hours=hours_to),
        )
        assert err is None
        assert activity
        return activity.get_id()

    play(0, 16)
    assert told == []
    # grows past the limit
    id = play(15, 20)
    url = f"https://timeplayed.test/admin?tab=activities&id={id}"
    assert told == [f"Long activity: 20.0 hours of Roblox by bob <{url}>"]
    # already told
    play(19, 25)
    assert len(told) == 1
    # a new one
    play(50, 70)
    assert len(told) == 2

    overlay = make_game("Overlay", hidden=True)
    told.clear()
    play(0, 40, overlay)
    assert told == []
