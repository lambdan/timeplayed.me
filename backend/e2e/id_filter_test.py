"""the user, game and platform filters: ?user=1"""

import pytest

ROUTES = [
    ("/games-stats", ["user", "platform"]),
    ("/platforms-stats", ["user", "game"]),
    ("/users-stats", ["game", "platform"]),
    ("/activities", ["user", "game", "platform"]),
    ("/charts/playtime/by_day", ["user", "game", "platform"]),
    ("/admin/activities", ["user", "game", "platform"]),
]
FILTERS = [(route, name) for route, names in ROUTES for name in names]


@pytest.mark.parametrize("route,name", FILTERS)
def test_empty_is_no_filter(make_user, route, name):
    _, client = make_user(permissions=["admin"])
    r = client.get(route, params={name: ""})
    assert r.status_code == 200, r.text
    assert r.json() == client.get(route).json()


@pytest.mark.parametrize("value", ["abc", "0", "-1", "1.5"])
@pytest.mark.parametrize("route,name", FILTERS)
def test_not_an_id(make_user, route, name, value):
    _, client = make_user(permissions=["admin"])
    assert client.get(route, params={name: value}).status_code == 422


def test_empty_user_logged_out(api):
    assert api.get("/games-stats", params={"user": ""}).status_code == 200
