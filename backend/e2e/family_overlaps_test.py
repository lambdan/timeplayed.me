"""
Playing a child game (a FiveM server) often shows the parent (GTA V) as played at the
same time. The child keeps that time, it's trimmed from the parent's activity.
"""

import datetime

import pytest

from tpbackend.operations import add_session
from tpbackend.storage import Activity

UTC = datetime.timezone.utc


def at(hour, minute=0, second=0):
    return datetime.datetime(2026, 11, 29, hour, minute, second, tzinfo=UTC)


def span(activity):
    activity = Activity.get_by_id(activity.get_id())
    return activity.get_started(), activity.get_ended()


def spans(user, game):
    query = Activity.select().where(Activity.user == user, Activity.game == game)
    return sorted((a.get_started(), a.get_ended()) for a in query)


def add(user, game, platform, started, ended):
    activity, err = add_session(
        user=user,
        game=game,
        platform=platform,
        seconds=int((ended - started).total_seconds()),
        timestamp=ended,
    )
    assert err is None
    assert activity
    return activity


@pytest.fixture
def family(make_user, make_game, make_platform):
    """(user, gta, fivem, server, ps5): server is a child of FiveM, a child of GTA V"""
    user, _ = make_user()
    gta = make_game("Grand Theft Auto V")
    fivem = make_game("FiveM", parent=gta)
    server = make_game("Interaktionen Roleplay", parent=fivem)
    return user, gta, fivem, server, make_platform("ps5")


class TestAddSession:
    def test_parent_reported_first(self, family):
        user, gta, _, server, ps5 = family
        add(user, gta, ps5, at(10, 5, 11), at(12, 13, 5))
        add(user, server, ps5, at(10, 8, 43), at(12, 13, 9))

        # only the loading before the server started is left of GTA V
        assert spans(user, gta) == [(at(10, 5, 11), at(10, 8, 43))]
        assert spans(user, server) == [(at(10, 8, 43), at(12, 13, 9))]

    def test_child_reported_first(self, family):
        user, gta, _, server, ps5 = family
        add(user, server, ps5, at(10, 8, 43), at(12, 13, 9))
        gta_activity = add(user, gta, ps5, at(10, 5, 11), at(12, 13, 5))

        assert span(gta_activity) == (at(10, 5, 11), at(10, 8, 43))
        assert spans(user, server) == [(at(10, 8, 43), at(12, 13, 9))]

    def test_child_in_the_middle_splits_parent(self, family):
        user, gta, fivem, _, ps5 = family
        add(user, gta, ps5, at(10), at(13))
        add(user, fivem, ps5, at(11), at(12))

        assert spans(user, gta) == [(at(10), at(11)), (at(12), at(13))]
        split = Activity.get(Activity.game == gta, Activity.timestamp == at(13))
        assert any("Split from activity id" in h for h in split.get_history())

    def test_covered_parent_is_removed(self, family):
        user, gta, fivem, _, ps5 = family
        child = add(user, fivem, ps5, at(10), at(13))
        parent = Activity.create(
            user=user, game=gta, platform=ps5, seconds=600, timestamp=at(11)
        )
        parent.add_history("where the parent came from")
        parent.save()

        returned = add(user, fivem, ps5, at(12), at(12, 30))

        assert returned.get_id() == child.get_id()
        assert spans(user, gta) == []
        history = Activity.get_by_id(child.get_id()).get_history()
        assert any(
            f"Removed parent game activity id {parent.get_id()}" in h for h in history
        )
        assert any("where the parent came from" in h for h in history)

    def test_incoming_covered_parent_returns_child(self, family):
        user, gta, fivem, _, ps5 = family
        child = add(user, fivem, ps5, at(10), at(13))

        returned = add(user, gta, ps5, at(11), at(12))

        assert returned.get_id() == child.get_id()
        assert spans(user, gta) == []

    def test_grandchild_trims_all_ancestors(self, family):
        user, gta, fivem, server, ps5 = family
        add(user, gta, ps5, at(10), at(13))
        add(user, fivem, ps5, at(10), at(11))
        add(user, server, ps5, at(11), at(12, 30))

        assert spans(user, gta) == [(at(12, 30), at(13))]
        assert spans(user, fivem) == [(at(10), at(11))]
        assert spans(user, server) == [(at(11), at(12, 30))]

    def test_hidden_child_does_not_trim(self, family, make_game):
        user, gta, _, _, ps5 = family
        overlay = make_game("Some overlay", parent=gta, hidden=True)
        add(user, gta, ps5, at(10), at(12))
        add(user, overlay, ps5, at(10), at(12))

        assert spans(user, gta) == [(at(10), at(12))]

    def test_other_platform_user_or_game_does_not_trim(
        self, family, make_user, make_game, make_platform
    ):
        user, gta, fivem, _, ps5 = family
        other_user, _ = make_user(name="other")
        sibling = make_game("Some other game")
        add(user, gta, ps5, at(10), at(12))
        add(user, fivem, make_platform("ps4"), at(10), at(12))
        add(other_user, fivem, ps5, at(10), at(12))
        add(user, sibling, ps5, at(10), at(12))

        assert spans(user, gta) == [(at(10), at(12))]

    def test_parent_merged_again_is_trimmed_again(self, family):
        # Discord presence and then Oblivionis report the same GTA V session
        user, gta, _, server, ps5 = family
        add(user, gta, ps5, at(10), at(12))
        add(user, server, ps5, at(10, 5), at(12))
        add(user, gta, ps5, at(10), at(12))

        assert spans(user, gta) == [(at(10), at(10, 5))]


class TestAdmin:
    @pytest.fixture
    def admin(self, make_user):
        return make_user(name="admin", permissions=["commands", "admin"])

    def test_find_and_trim(self, admin, family):
        _, client = admin
        user, gta, fivem, server, ps5 = family
        parent = Activity.create(
            user=user, game=gta, platform=ps5, seconds=3 * 3600, timestamp=at(13)
        )
        child = Activity.create(
            user=user, game=server, platform=ps5, seconds=3600, timestamp=at(12)
        )
        # not overlapping anything
        Activity.create(
            user=user, game=fivem, platform=ps5, seconds=60, timestamp=at(9)
        )

        r = client.get("/admin/activities/family-overlaps")
        assert r.status_code == 200, r.text
        assert r.json() == [
            {
                "parent_id": parent.get_id(),
                "child_ids": [child.get_id()],
                "seconds": 3600,
            }
        ]

        r = client.post("/admin/activities/family-overlaps/trim")
        assert r.status_code == 200, r.text
        assert r.json() == {"trimmed": 1, "seconds": 3600}
        assert spans(user, gta) == [(at(10), at(11)), (at(12), at(13))]
        assert client.get("/admin/activities/family-overlaps").json() == []
