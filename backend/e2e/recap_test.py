import datetime

import pytest

from tpbackend.storage import Recap

UTC = datetime.timezone.utc


@pytest.fixture
def admin(make_user):
    """(user, client) with admin permission"""
    return make_user(name="admin", permissions=["commands", "admin"])


class TestRecaps:
    def test_not_in_openapi(self, api):
        assert "/recap" not in api.get("/openapi.json").json()["paths"]

    def test_none_released(self, api):
        r = api.get("/recap")
        assert r.status_code == 200, r.text
        assert r.json() == []

    def test_newest_first(self, api):
        Recap.create(year=2025, released=datetime.datetime(2025, 12, 15, tzinfo=UTC))
        Recap.create(year=2026, released=datetime.datetime(2026, 12, 1, tzinfo=UTC))
        r = api.get("/recap")
        assert r.status_code == 200, r.text
        assert r.json() == [
            {"year": 2026, "released": 1796083200000},
            {"year": 2025, "released": 1765756800000},
        ]


class TestAdminRecaps:
    def test_requires_admin(self, make_user):
        _, client = make_user(name="regular")
        assert client.post("/admin/recap/2025").status_code == 403
        assert client.delete("/admin/recap/2025").status_code == 403
        assert Recap.select().count() == 0

    def test_release(self, admin, api):
        _, client = admin
        r = client.post("/admin/recap/2025")
        assert r.status_code == 200, r.text
        assert r.json()["year"] == 2025
        assert [rec["year"] for rec in api.get("/recap").json()] == [2025]

    def test_release_again_keeps_the_date(self, admin):
        _, client = admin
        released = datetime.datetime(2025, 12, 15, tzinfo=UTC)
        Recap.create(year=2025, released=released)
        r = client.post("/admin/recap/2025")
        assert r.status_code == 200, r.text
        assert r.json()["released"] == 1765756800000
        assert Recap.select().count() == 1

    def test_future_year(self, admin):
        _, client = admin
        year = datetime.datetime.now(UTC).year + 1
        assert client.post(f"/admin/recap/{year}").status_code == 400
        assert Recap.select().count() == 0

    def test_unrelease(self, admin, api):
        _, client = admin
        Recap.create(year=2025)
        r = client.delete("/admin/recap/2025")
        assert r.status_code == 200, r.text
        assert api.get("/recap").json() == []

    def test_unrelease_not_released(self, admin):
        _, client = admin
        assert client.delete("/admin/recap/2025").status_code == 404
