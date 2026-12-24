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

    def _play(started: float, ended: float, permission: str = "") -> Activity:
        if permission:
            user.add_permission(permission)
            user.save()
        activity, err = add_session(
            user=user,
            game=game,
            platform=platform,
            seconds=int((ended - started) * HOUR),
            timestamp=START + datetime.timedelta(hours=ended),
        )
        assert err is None
        assert activity
        return activity

    return _play


def stored() -> list[tuple[float, float]]:
    """started and ended of every activity, in hours after START"""
    return sorted(
        (
            (a.get_started() - START).total_seconds() / HOUR,
            (a.get_ended() - START).total_seconds() / HOUR,
        )
        for a in Activity.select()
    )


class TestSessionLimit:
    def test_16_hours_is_kept(self, play):
        play(0, 16)
        assert stored() == [(0, 16)]

    def test_only_the_start_is_kept(self, play):
        activity = play(0, 40)
        assert stored() == [(0, 16)]
        history = Activity.get_by_id(activity.get_id()).get_history()
        assert any(f"cut from {40 * HOUR} seconds" in h for h in history)

    def test_same_start_again(self, play):
        """like a game left open, that Discord shows again with the start it had before"""
        play(0, 40)
        play(0, 60)
        assert stored() == [(0, 16)]

    def test_sessions_after_the_cut_are_kept(self, play):
        play(20, 22)
        play(0, 40)
        assert stored() == [(0, 16), (20, 22)]

    def test_merged_sessions(self, play):
        play(0, 12)
        play(10, 20)
        assert stored() == [(0, 16)]

    def test_long_sessions_permission(self, play):
        play(0, 40, permission="long_sessions")
        assert stored() == [(0, 40)]
        # merged ones aren't cut either
        play(39, 50)
        assert stored() == [(0, 50)]
