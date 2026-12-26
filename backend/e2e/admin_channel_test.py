import pytest

from tpbackend import storage
from tpbackend.discord import admin_channel
from tpbackend.storage import Game, Platform, User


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
