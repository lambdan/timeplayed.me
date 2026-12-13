import io

import pytest
from PIL import Image

from tpbackend.files import images
from tpbackend.files.images import (
    DISPLAY,
    PREVIEW,
    THUMBNAIL,
    ImageInfo,
    get_versions,
    key,
    make_version,
)
from tpbackend.storage import ImageFile, S3File


def stored(content_type: str, **fields) -> ImageFile:
    """an image as it'd be stored, without the database"""
    return ImageFile(s3_file=S3File(content_type=content_type), **fields)


def image_bytes(size: tuple[int, int], format="PNG", color=(200, 50, 50)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format=format)
    return out.getvalue()


def open_image(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


class TestImageInfo:
    def test_png(self):
        data = image_bytes((60, 90))
        info = ImageInfo(data)
        assert info.content_type == "image/png"
        assert (info.width, info.height) == (60, 90)

    def test_jpeg(self):
        assert ImageInfo(image_bytes((60, 90), "JPEG")).content_type == "image/jpeg"

    def test_not_an_image(self):
        with pytest.raises(Exception):
            ImageInfo(b"<html>not found</html>")

    def test_unsupported_type(self):
        with pytest.raises(ValueError):
            ImageInfo(image_bytes((60, 90), "BMP"))


class TestMakeVersion:
    def test_display(self):
        display = open_image(make_version(image_bytes((1200, 1800)), DISPLAY))
        assert display.size == (600, 900)
        assert display.format == "WEBP"

    def test_thumbnail(self):
        thumbnail = open_image(make_version(image_bytes((1200, 1800)), THUMBNAIL))
        assert thumbnail.size == (120, 180)
        assert thumbnail.format == "WEBP"

    def test_preview(self):
        preview = open_image(make_version(image_bytes((600, 900)), PREVIEW))
        assert preview.size == (8, 12)
        assert preview.format == "PNG"
        assert preview.convert("RGB").getpixel((0, 0)) == (200, 50, 50)

    def test_keeps_aspect_ratio(self):
        display = open_image(make_version(image_bytes((2000, 1000)), DISPLAY))
        assert display.size == (600, 300)

    def test_never_enlarged(self):
        display = open_image(make_version(image_bytes((264, 374)), DISPLAY))
        assert display.size == (264, 374)

    def test_keeps_transparency(self):
        out = io.BytesIO()
        Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(out, format="PNG")
        display = open_image(make_version(out.getvalue(), DISPLAY))
        assert display.mode == "RGBA"
        assert display.getpixel((0, 0))[3] == 0


class TestGetVersions:
    @pytest.fixture
    def downloads(self, monkeypatch) -> list[S3File]:
        """the files whose bytes are downloaded"""
        downloaded: list[S3File] = []

        def download(s3_file):
            downloaded.append(s3_file)
            return b"original"

        monkeypatch.setattr(images.storage, "download", download)
        return downloaded

    @pytest.fixture
    def made(self, monkeypatch, downloads) -> list[str]:
        """the versions that get made, none are stored yet"""
        names: list[str] = []

        def store_version(image, version, data):
            names.append(version.name)
            return ImageFile(width=1, height=1, version=version.name)

        monkeypatch.setattr(images, "stored_versions", lambda image: {})
        monkeypatch.setattr(images, "store_version", store_version)
        return names

    def test_original_downloaded_once(self, made, downloads):
        image = stored("image/jpeg", width=1200, height=1800)
        get_versions(image)
        assert len(made) == 3
        assert downloads == [image.get_s3_file()]

    def test_not_downloaded_when_given(self, made, downloads):
        image = stored("image/jpeg", width=1200, height=1800)
        get_versions(image, b"original")
        assert len(made) == 3
        assert downloads == []

    def test_not_downloaded_when_nothing_to_make(self, made, downloads):
        image = stored("image/png", width=8, height=12)
        get_versions(image)
        assert downloads == []

    def test_large_image(self, made):
        image = stored("image/jpeg", width=1200, height=1800)
        versions = get_versions(image)
        assert made == ["display", "thumbnail", "preview"]
        assert all(versions[name] is not image for name in made)

    def test_small_enough_to_be_the_display_version(self, made):
        # like IGDB's covers, 264x352
        image = stored("image/jpeg", width=264, height=352)
        versions = get_versions(image)
        assert versions["display"] is image
        assert made == ["thumbnail", "preview"]

    def test_tiny_image_is_every_version(self, made):
        image = stored("image/png", width=8, height=12)
        versions = get_versions(image)
        assert all(version is image for version in versions.values())
        assert made == []

    def test_gif_is_always_made(self, made):
        image = stored("image/gif", width=264, height=352)
        get_versions(image)
        assert made == ["display", "thumbnail", "preview"]


class TestKey:
    @pytest.mark.parametrize(
        "content_type, extension",
        [
            ("image/jpeg", "jpg"),
            ("image/png", "png"),
            ("image/webp", "webp"),
            ("image/gif", "gif"),
        ],
    )
    def test_original(self, content_type, extension):
        image = ImageFile()
        assert (
            key(image, content_type) == f"covers/{image.get_id()}/original.{extension}"
        )

    def test_version_is_kept_with_its_original(self):
        original = ImageFile()
        version = ImageFile(original=original.get_id(), version="thumbnail")
        assert (
            key(version, "image/webp") == f"covers/{original.get_id()}/thumbnail.webp"
        )
