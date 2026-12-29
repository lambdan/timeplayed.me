import json

import pytest

from tpbackend.igdb import controller


def game(igdb_id: int, name: str) -> dict:
    return {"id": igdb_id, "name": name, "url": f"https://www.igdb.com/games/{igdb_id}"}


class FakeIGDB:
    """IGDB with game 1942 (The Witcher 3) and games named 1942, records the queries"""

    def __init__(self):
        self.queries: list[str] = []

    def request(self, url: str, query: str):
        self.queries.append(query)
        if "where id = 1942" in query:
            return json.dumps([game(1942, "The Witcher 3")])
        if "where id = 6969" in query:
            return json.dumps([game(6969, "Naughty") | {"themes": [17, 42]}])
        if 'search "1942"' in query:
            return json.dumps([game(6075, "1942"), game(1942, "The Witcher 3")])
        return json.dumps([])


class TestSearchGame:
    def test_by_name(self, monkeypatch):
        fake = FakeIGDB()
        monkeypatch.setattr(controller, "igdb", fake)
        assert controller.search_game("zelda") == []
        # not looked up by id
        assert len(fake.queries) == 1

    def test_number_is_an_id_and_a_name(self, monkeypatch):
        monkeypatch.setattr(controller, "igdb", FakeIGDB())
        results = controller.search_game(" 1942 ")
        # the game with the id first, and only once
        assert [r.id for r in results] == [1942, 6075]

    def test_quotes_are_removed(self, monkeypatch):
        fake = FakeIGDB()
        monkeypatch.setattr(controller, "igdb", fake)
        controller.search_game('say "hi"')
        assert fake.queries == [
            f'search "say hi"; {controller.SEARCH_FIELDS} limit 10;'
        ]


class TestGetOrCreateGame:
    @pytest.fixture(autouse=True)
    def no_db(self, monkeypatch):
        class FakeGame:
            def __init__(self, **kwargs):
                self.created_with = kwargs
                self.nsfw = False

            @staticmethod
            def create(**kwargs):
                return FakeGame(**kwargs)

            def set_nsfw(self, nsfw):
                self.nsfw = nsfw

            def add_history(self, message):
                pass

            def save(self):
                pass

        monkeypatch.setattr(controller, "igdb", FakeIGDB())
        monkeypatch.setattr(controller, "Game", FakeGame)
        monkeypatch.setattr(controller.GameSelect, "by_igdb_id", lambda _: None)

    def test_created_approved(self):
        game = controller.get_or_create_game(1942, "test")
        assert game.created_with["name"] == "The Witcher 3"
        assert game.created_with["approved"] is True
        assert game.nsfw is False

    def test_erotic_is_nsfw(self):
        game = controller.get_or_create_game(6969, "test")
        assert game.created_with["approved"] is True
        assert game.nsfw is True
