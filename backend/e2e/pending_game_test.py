"""Only those who have played a pending game, or are playing it, see its name"""

import pytest

from tpbackend.operations import add_session
from tpbackend.storage import DiscordPresence, LiveActivity
from tpbackend.utils2 import now

HOUR = 60 * 60
PENDING = "<pending game>"


@pytest.fixture
def game(make_game):
    return make_game("Some Juicy Title", approved=False)


@pytest.fixture
def platform(make_platform):
    return make_platform()


@pytest.fixture
def played(make_user, game, platform):
    """alice's client, she has played it"""
    user, client = make_user(name="alice")
    activity, _ = add_session(user, game, HOUR, platform)
    assert activity
    return client


def name(client, game) -> str:
    r = client.get(f"/game/{game.get_id()}")
    assert r.status_code == 200, r.text
    return r.json()["name"]


def test_played(api, make_user, game, played):
    _, other = make_user(name="bob")
    id = game.get_id()
    for path in ("/games", f"/games/{id}", "/games-stats", f"/games-stats/{id}"):
        for client, expected in [
            (played, "Some Juicy Title"),
            (other, PENDING),
            (api, PENDING),
        ]:
            [found] = client.get(path).json()
            assert found["name"] == expected, path
            # still says it's pending
            assert found["approved"] is False
    assert name(played, game) == "Some Juicy Title"
    assert name(other, game) == PENDING
    assert name(api, game) == PENDING


def test_no_cover(played, game):
    r = played.get(f"/game/{game.get_id()}/cover")
    assert r.json()["source"] == "None"


def test_playing_manually(make_user, game, platform):
    user, client = make_user(name="alice")
    _, other = make_user(name="bob")
    assert name(client, game) == PENDING
    LiveActivity.create(user=user, game=game, platform=platform, started=now())
    assert name(client, game) == "Some Juicy Title"
    assert name(other, game) == PENDING


def test_playing_on_discord(make_user, game):
    _, client = make_user(name="alice", discord_id="555")
    _, other = make_user(name="bob", discord_id="556")
    DiscordPresence.create(
        discord_user_id="555",
        discord_user_name="alice",
        game_name="Some Juicy Title",
        platform="pc",
        started=now(),
        last_seen=now(),
    )
    assert name(client, game) == "Some Juicy Title"
    assert name(other, game) == PENDING
