import datetime

from tpbackend.storage import Activity

UTC = datetime.timezone.utc


def ids(response):
    assert response.status_code == 200
    return [row["id"] for row in response.json()]


class TestSort:
    def test_games_nulls_last_both_ways(self, api, make_game):
        old = make_game("Old", release_year=2002)
        new = make_game("New", release_year=2026)
        unknown = make_game("Unknown")

        r = api.get("/games", params={"sort": "release_year", "order": "asc"})
        assert ids(r) == [old.get_id(), new.get_id(), unknown.get_id()]
        r = api.get("/games", params={"sort": "release_year", "order": "desc"})
        assert ids(r) == [new.get_id(), old.get_id(), unknown.get_id()]

    def test_games_stats_by_playtime(self, api, make_user, make_game, make_platform):
        user, _ = make_user()
        pc = make_platform("pc")
        short = make_game("Short")
        long = make_game("Long")
        now = datetime.datetime.now(UTC)
        Activity.create(user=user, game=short, platform=pc, seconds=60, timestamp=now)
        Activity.create(user=user, game=long, platform=pc, seconds=6000, timestamp=now)

        r = api.get("/games-stats", params={"sort": "playtime", "order": "desc"})
        assert ids(r) == [long.get_id(), short.get_id()]
        r = api.get("/games-stats", params={"sort": "playtime", "order": "asc"})
        assert ids(r) == [short.get_id(), long.get_id()]

    def test_games_stats_by_last_activity(
        self, api, make_user, make_game, make_platform
    ):
        """Recently played on Browse"""
        user, _ = make_user()
        private, _ = make_user("private", permissions=["private"])
        pc = make_platform("pc")
        now = datetime.datetime.now(UTC)

        def play(game, hours_ago, player=user, hidden=False):
            Activity.create(
                user=player,
                game=game,
                platform=pc,
                seconds=60,
                timestamp=now - datetime.timedelta(hours=hours_ago),
                hidden=hidden,
            )

        parent = make_game("Parent")
        play(parent, 10)
        play(make_game("Child", parent=parent), 2)
        newest = make_game("Newest")
        play(newest, 1)
        # the newest activity of this one isn't for everyone
        oldest = make_game("Oldest")
        play(oldest, 5)
        play(oldest, 0, player=private)
        play(oldest, 0, hidden=True)

        r = api.get(
            "/games-stats",
            params={
                "sort": "last_activity",
                "order": "desc",
                "include_children": True,
            },
        )
        assert ids(r) == [newest.get_id(), parent.get_id(), oldest.get_id()]

    def test_activities_by_timestamp(self, viewer, make_user, make_game, make_platform):
        user, _ = make_user()
        pc = make_platform("pc")
        game = make_game()
        now = datetime.datetime.now(UTC)
        older = Activity.create(
            user=user,
            game=game,
            platform=pc,
            seconds=60,
            timestamp=now - datetime.timedelta(days=1),
        )
        newer = Activity.create(
            user=user, game=game, platform=pc, seconds=60, timestamp=now
        )

        r = viewer.get("/activities", params={"order": "desc"})
        assert ids(r) == [newer.get_id(), older.get_id()]
        r = viewer.get("/activities", params={"order": "asc"})
        assert ids(r) == [older.get_id(), newer.get_id()]

    def test_activities_by_every_column(
        self, viewer, make_user, make_game, make_platform
    ):
        user, _ = make_user()
        now = datetime.datetime.now(UTC)
        # ended last, but started first
        long = Activity.create(
            user=user,
            game=make_game("B"),
            platform=make_platform("ps5", name="PlayStation 5"),
            seconds=7200,
            timestamp=now,
        )
        # without a name, so sorted by its abbreviation
        short = Activity.create(
            user=user,
            game=make_game("A"),
            platform=make_platform("zx"),
            seconds=60,
            timestamp=now - datetime.timedelta(hours=1),
        )
        long, short = long.get_id(), short.get_id()

        ascending = {
            "id": [long, short],
            "timestamp": [short, long],
            "started": [long, short],
            "seconds": [short, long],
            "game": [short, long],
            "platform": [long, short],
        }
        for sort, expected in ascending.items():
            params = {"user": user.get_id(), "sort": sort}
            r = viewer.get("/activities", params={**params, "order": "asc"})
            assert ids(r) == expected, sort
            r = viewer.get("/activities", params={**params, "order": "desc"})
            assert ids(r) == expected[::-1], sort

    def test_activities_same_length_pages_dont_overlap(
        self, viewer, make_user, make_game, make_platform
    ):
        user, _ = make_user()
        pc = make_platform("pc")
        game = make_game()
        now = datetime.datetime.now(UTC)
        created = [
            Activity.create(
                user=user, game=game, platform=pc, seconds=60, timestamp=now
            ).get_id()
            for _ in range(5)
        ]
        found = []
        for offset in range(5):
            params = {"sort": "seconds", "order": "asc", "limit": 1, "offset": offset}
            found += ids(viewer.get("/activities", params=params))
        assert sorted(found) == created

    def test_activities_by_length(self, viewer, make_user, make_game, make_platform):
        user, _ = make_user()
        pc = make_platform("pc")
        game = make_game()
        now = datetime.datetime.now(UTC)
        short, middle, long = [
            Activity.create(
                user=user, game=game, platform=pc, seconds=seconds, timestamp=now
            ).get_id()
            for seconds in (60, 600, 6000)
        ]

        def found(**params):
            return set(ids(viewer.get("/activities", params=params)))

        assert found(min_seconds=600) == {middle, long}
        assert found(max_seconds=600) == {short, middle}
        assert found(min_seconds=61, max_seconds=5999) == {middle}
        r = viewer.get("/activities", params={"min_seconds": -1})
        assert r.status_code == 422
