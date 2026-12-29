import hashlib
import io

import pytest
from PIL import Image

from conftest import from_bucket, png_bytes
from tpbackend.storage import Game, ImageFile, S3Bucket


@pytest.fixture
def admin(make_user):
    return make_user(name="admin", permissions=["admin"])


def upload(client, game, data: bytes):
    return client.put(
        f"/admin/game/{game.get_id()}/cover",
        data=data,
        headers={"Content-Type": "application/octet-stream"},
    )


class TestCoverUpload:
    def test_upload(self, admin, api, make_game):
        _, client = admin
        game = make_game(igdb_id=1234)
        r = upload(client, game, png_bytes())
        assert r.status_code == 200, r.text
        assert r.json()["uploaded_cover"]

        cover = api.get(f"/game/{game.get_id()}/cover").json()
        assert cover["source"] == "Uploaded"
        sizes = {
            "original": (600, 900),
            "display": (600, 900),
            "thumbnail": (120, 180),
            "preview": (8, 12),
        }
        assert cover["versions"].keys() == sizes.keys()
        assert cover["versions"]["original"]["content_type"] == "image/png"
        # it fits the display version already, so it is that version
        versions = cover["versions"]
        assert versions["display"]["url"] == versions["original"]["url"]
        for version, size in sizes.items():
            listed = cover["versions"][version]
            assert (listed["width"], listed["height"]) == size
            r = api.get(f"/game/{game.get_id()}/cover/{version}", allow_redirects=False)
            assert r.status_code == 302, r.text
            location = r.headers["location"]
            assert location == listed["url"]
            # straight from the bucket
            r = from_bucket(location)
            assert r.status_code == 200
            assert Image.open(io.BytesIO(r.content)).size == size
            assert r.headers["content-type"] == listed["content_type"]
            assert "immutable" in r.headers["cache-control"]

    def test_where_it_is_kept(self, admin, api, make_game):
        _, client = admin
        game = make_game()
        data = png_bytes(size=(1200, 1800))
        image_id = upload(client, game, data).json()["uploaded_cover"]
        versions = api.get(f"/game/{game.get_id()}/cover").json()["versions"]
        original = ImageFile.get_by_id(image_id).get_s3_file()
        assert S3Bucket.get_by_id(original.get_bucket_id()).get_name() == "timeplayed"
        assert original.get_key() == f"covers/{image_id}/original.png"
        assert original.get_content_type() == "image/png"
        assert original.get_size() == len(data)
        assert original.get_sha256() == hashlib.sha256(data).hexdigest()
        assert (
            versions["original"]["url"]
            == f"http://s3:8333/timeplayed/covers/{image_id}/original.png"
        )
        thumbnail = ImageFile.get(ImageFile.version == "thumbnail").get_s3_file()
        assert thumbnail.get_key() == f"covers/{image_id}/thumbnail.webp"

    @pytest.mark.parametrize(
        "size, same_as_original",
        [
            # fits the display version, so it is that version
            ((600, 900), {"display"}),
            # too large, a smaller display version is made
            ((1200, 1800), set()),
            # fits both the display and thumbnail versions
            ((120, 120), {"display", "thumbnail"}),
        ],
    )
    def test_versions_made_only_when_smaller(
        self, admin, api, make_game, size, same_as_original
    ):
        _, client = admin
        game = make_game()
        upload(client, game, png_bytes(size=size))
        versions = api.get(f"/game/{game.get_id()}/cover").json()["versions"]
        original = versions["original"]["url"]
        same = {
            name
            for name, version in versions.items()
            if name != "original" and version["url"] == original
        }
        assert same == same_as_original

    def test_used_by_children(self, admin, api, make_game):
        _, client = admin
        parent = make_game("Parent")
        child = make_game("Child", parent=parent)
        upload(client, parent, png_bytes())
        assert api.get(f"/game/{child.get_id()}/cover").json()["source"] == "Uploaded"

    def test_not_an_image(self, admin, make_game):
        _, client = admin
        r = upload(client, make_game(), b"<html>hi</html>")
        assert r.status_code == 400

    def test_remove(self, admin, api, make_game):
        _, client = admin
        game = make_game()
        upload(client, game, png_bytes())
        r = client.delete(f"/admin/game/{game.get_id()}/cover")
        assert r.status_code == 200
        assert r.json()["uploaded_cover"] is None
        assert api.get(f"/game/{game.get_id()}/cover").json()["source"] == "None"
        assert any(
            h["message"] == "Uploaded cover removed" for h in r.json()["history"]
        )

    def test_covers(self, admin, make_game):
        _, client = admin
        game = make_game()
        first = upload(client, game, png_bytes(color=(1, 2, 3))).json()
        second = upload(client, game, png_bytes(color=(4, 5, 6))).json()
        covers = second["covers"]
        assert [c["image_id"] for c in covers] == [
            second["uploaded_cover"],
            first["uploaded_cover"],
        ]
        assert [c["active"] for c in covers] == [True, False]
        assert all(c["source"] == "upload" for c in covers)
        assert from_bucket(covers[1]["thumbnail_url"]).status_code == 200

        removed = client.delete(f"/admin/game/{game.get_id()}/cover").json()
        assert [c["active"] for c in removed["covers"]] == [False, False]

    def test_use_cover(self, admin, api, make_game):
        _, client = admin
        game = make_game()
        first = upload(client, game, png_bytes(color=(1, 2, 3))).json()
        upload(client, game, png_bytes(color=(4, 5, 6)))
        image_id = first["uploaded_cover"]
        r = client.put(f"/admin/game/{game.get_id()}/covers/{image_id}/active")
        assert r.status_code == 200, r.text
        assert r.json()["uploaded_cover"] == image_id
        # the same row again, each image is listed once
        covers = r.json()["covers"]
        assert len(covers) == 2
        assert [c["active"] for c in covers if c["image_id"] == image_id] == [True]
        original = api.get(f"/game/{game.get_id()}/cover").json()["versions"][
            "original"
        ]
        assert image_id in original["url"]

    def test_delete_cover(self, admin, api, make_game):
        _, client = admin
        game = make_game()
        first = upload(client, game, png_bytes(color=(1, 2, 3))).json()
        second = upload(client, game, png_bytes(color=(4, 5, 6))).json()
        r = client.delete(
            f"/admin/game/{game.get_id()}/covers/{first['uploaded_cover']}"
        )
        assert r.status_code == 200, r.text
        assert [c["image_id"] for c in r.json()["covers"]] == [second["uploaded_cover"]]
        # the one in use
        r = client.delete(
            f"/admin/game/{game.get_id()}/covers/{second['uploaded_cover']}"
        )
        assert r.json()["covers"] == []
        assert api.get(f"/game/{game.get_id()}/cover").json()["source"] == "None"

    def test_cover_of_another_game(self, admin, make_game):
        _, client = admin
        other = upload(client, make_game("Other"), png_bytes()).json()
        game = make_game()
        image_id = other["uploaded_cover"]
        r = client.put(f"/admin/game/{game.get_id()}/covers/{image_id}/active")
        assert r.status_code == 404
        r = client.delete(f"/admin/game/{game.get_id()}/covers/{image_id}")
        assert r.status_code == 404

    def test_url_that_fails(self, admin, make_game):
        _, client = admin
        r = client.put(
            f"/admin/game/{make_game().get_id()}/cover/url",
            json={"url": "https://example.invalid/cover.png"},
        )
        assert r.status_code == 400

    def test_requires_admin(self, make_user, make_game):
        _, client = make_user()
        assert upload(client, make_game(), png_bytes()).status_code == 403

    def test_nsfw_only_when_logged_in(self, admin, api, make_user, make_game):
        _, client = admin
        game = make_game(nsfw=True)
        upload(client, game, png_bytes())
        _, user = make_user(name="someone")
        for path, found in (("cover", 200), ("cover/display", 302)):
            path = f"/game/{game.get_id()}/{path}"
            assert api.get(path, allow_redirects=False).status_code == 404
            assert user.get(path, allow_redirects=False).status_code == found

    def test_hidden_until_approved(self, admin, api, make_game):
        # like its name, a pending game's cover could be anything
        _, client = admin
        game = make_game(approved=False)
        upload(client, game, png_bytes())
        r = api.get(f"/game/{game.get_id()}/cover")
        assert r.json()["source"] == "None"
        assert r.json()["versions"] == {}
        r = api.get(f"/game/{game.get_id()}/cover/display", allow_redirects=False)
        assert r.status_code == 404

        client.patch(f"/admin/game/{game.get_id()}", json={"approved": True})
        assert api.get(f"/game/{game.get_id()}/cover").json()["source"] == "Uploaded"

    def test_kept_when_merging(self, admin, make_game):
        _, client = admin
        source = make_game("Source")
        target = make_game("Target")
        upload(client, source, png_bytes())
        r = client.post(
            f"/admin/game/{source.get_id()}/merge",
            json={"into_game_id": target.get_id()},
        )
        assert r.status_code == 200, r.text
        assert Game.get_by_id(target.get_id()).get_uploaded_cover()
