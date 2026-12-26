import pytest

from tpbackend.operations import add_session

HOUR = 60 * 60


@pytest.fixture
def admin(make_user):
    _, client = make_user(name="admin", permissions=["admin"])
    return client


class TestHiddenActivity:
    """alice has an activity an admin has hidden, and one of an overlay"""

    @pytest.fixture(autouse=True)
    def activities(self, admin, make_user, make_game, make_platform):
        self.alice, self.alice_client = make_user(name="alice")
        _, self.bob_client = make_user(name="bob")
        self.overlay = make_game("Crosshair X", hidden=True, approved=False)
        self.platform = make_platform()

        def play(game, seconds):
            activity, err = add_session(self.alice, game, seconds, self.platform)
            assert err is None
            assert activity
            return activity.get_id()

        self.overlay_activity = play(self.overlay, HOUR)
        self.wrong = play(make_game(), 40 * HOUR)
        r = admin.patch(f"/admin/activity/{self.wrong}", json={"hidden": True})
        assert r.status_code == 200
        assert r.json()["hidden"] is True

    def test_only_its_user_sees_it(self, api):
        for id in (self.wrong, self.overlay_activity):
            r = self.alice_client.get(f"/activity/{id}")
            assert r.status_code == 200
            assert r.json()["hidden"] is True
            assert self.bob_client.get(f"/activity/{id}").status_code == 404
            assert api.get(f"/activity/{id}").status_code == 404

    def test_in_their_own_list(self, api):
        def ids(client, **params):
            params["include_hidden"] = "true"
            return [a["id"] for a in client.get("/activities", params=params).json()]

        user = self.alice.get_id()
        # newest first
        assert ids(self.alice_client, user=user) == [self.wrong, self.overlay_activity]
        # not in everyone's list, and not for others
        assert ids(self.alice_client) == []
        assert ids(self.bob_client, user=user) == []
        assert ids(api, user=user) == []

    def test_hidden_game(self, api):
        """only who played it, with its name even if it was never approved"""
        url = f"/game/{self.overlay.get_id()}"
        r = self.alice_client.get(url)
        assert r.status_code == 200
        assert r.json()["name"] == "Crosshair X"
        assert self.bob_client.get(url).status_code == 404
        assert api.get(url).status_code == 404

    def test_counted_nowhere(self):
        """not even for its user"""
        id = self.alice.get_id()
        client = self.alice_client
        assert client.get("/total").json()["seconds"] == 0
        assert client.get(f"/user-stats/{id}").json()["stats"]["seconds"] == 0
        r = client.get("/charts/playtime/by_day", params={"user": id})
        assert r.json()["labels"] == []
        # what the recap is made from, so only there when asked for
        assert client.get(f"/activities?user={id}").json() == []

    def test_admin_list(self, admin, make_game):
        """hidden ones are included unless turned off"""
        shown, _ = add_session(self.alice, make_game(), HOUR, self.platform)
        assert shown

        def ids(query=""):
            r = admin.get(f"/admin/activities?sort=seconds{query}")
            return {a["id"] for a in r.json()}

        assert ids() == {self.wrong, self.overlay_activity, shown.get_id()}
        assert ids("&include_hidden=false") == {shown.get_id()}


def test_games_to_review(admin, make_user, make_game):
    make_game("Unapproved", approved=False)
    make_game("No cover")
    make_game("Done", cover_disabled=True)
    make_game("Hidden", hidden=True)
    assert admin.get("/admin/review").json() == {"games": 2}

    _, bob = make_user(name="bob")
    assert bob.get("/admin/review").status_code == 403
