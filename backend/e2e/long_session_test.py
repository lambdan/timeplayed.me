import datetime

import pytest

from tpbackend.operations import add_session
from tpbackend.storage import Activity

UTC = datetime.timezone.utc
START = datetime.datetime(2026, 11, 4, 12, 0, tzinfo=UTC)
HOUR = 60 * 60


@pytest.fixture
def play(make_user, make_game, make_platform):
    """stores a session of the same user, game and platform, in hours after START"""
    user, _ = make_user()
    game = make_game()
    platform = make_platform()

    def _play(started: float, ended: float) -> Activity:
        activity, err = add_session(
            user=user,
            game=game,
            platform=platform,
            seconds=int((ended - started) * HOUR),
            timestamp=START + datetime.timedelta(hours=ended),
        )
        assert err is None
        assert activity
        return Activity.get_by_id(activity.get_id())

    return _play


class TestLongSessions:
    def test_kept_whole(self, play):
        assert play(0, 40).get_seconds() == 40 * HOUR

    def test_merged(self, play):
        play(0, 12)
        activity = play(10, 40)
        assert activity.get_seconds() == 40 * HOUR
        assert Activity.select().count() == 1
