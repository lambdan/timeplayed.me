"""IDs in the path: /game/1"""

import pytest

ROUTES = [
    "/game/{id}",
    "/game/{id}/cover",
    "/game/{id}/cover/display",
    "/game-stats/{id}",
    "/game_igdb/{id}",
    "/platform/{id}",
    "/platform-stats/{id}",
    "/user/{id}",
    "/user-stats/{id}",
    "/activity/{id}",
]


# {game_id} is what the site requests when the ID is undefined
@pytest.mark.parametrize("value", ["abc", "undefined", "1.5", "{game_id}"])
@pytest.mark.parametrize("route", ROUTES)
def test_not_an_id(make_user, route, value):
    _, client = make_user()
    assert client.get(route.replace("{id}", value)).status_code == 422
