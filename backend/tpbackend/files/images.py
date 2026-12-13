"""
Images we keep (like covers), downloaded from elsewhere or uploaded, so they're served
from our own bucket. The bytes go to the file storage, the rest to ImageFile.

The original is kept as it is, and smaller versions are made from it, each
its own ImageFile pointing to the original
"""

import io
import logging
import time

import requests
from peewee import IntegrityError
from PIL import Image

from tpbackend.files.storage import storage
from tpbackend.keyed_lock import KeyedLock
from tpbackend.storage import ImageFile, S3File, db

logger = logging.getLogger("images")

MAX_IMAGE_BYTES = 10 * 1024 * 1024
TIMEOUT_SECONDS = 10
# the image types we keep
CONTENT_TYPES = ["image/jpeg", "image/png", "image/webp", "image/gif"]


class Version:
    def __init__(self, name: str, size: tuple[int, int], format: str):
        self.name = name
        # shrunk to fit, never enlarged
        self.size = size
        self.format = format


# what the site shows
DISPLAY = Version("display", (600, 900), "WEBP")
# small covers in lists, 3x their size on the page so they're sharp on phones too
THUMBNAIL = Version("thumbnail", (120, 180), "WEBP")
# a few pixels, shown blurred while loading (or instead of the image, for NSFW)
PREVIEW = Version("preview", (8, 12), "PNG")
VERSIONS = {v.name: v for v in [DISPLAY, THUMBNAIL, PREVIEW]}
WEBP_QUALITY = 85
# shown by browsers as they are, so a small enough one is its own version
SERVED_AS_IS = ["image/jpeg", "image/png", "image/webp"]
# images are only covers so far
KEY_PREFIX = "covers/"
ORIGINAL = "original"
EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}

# a page asks for many covers at once, often the same one several times. Only one
# request downloads an image or makes its versions, the others wait and use those
downloading = KeyedLock()
making_versions = KeyedLock()


def download(url: str) -> bytes:
    if not url.startswith(("https://", "http://")):
        raise ValueError(f"Not a http(s) URL: {url}")
    started = time.monotonic()
    with requests.get(url, timeout=TIMEOUT_SECONDS, stream=True) as r:
        r.raise_for_status()
        data = r.raw.read(MAX_IMAGE_BYTES + 1, decode_content=True)
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError(f"Image is over {MAX_IMAGE_BYTES} bytes: {url}")
    logger.info(
        "Downloaded %s, %d bytes, %.2fs", url, len(data), time.monotonic() - started
    )
    return data


class ImageInfo:
    """what we need to know about image bytes, from what the image actually is
    (a Content-Type header can't be trusted)"""

    def __init__(self, data: bytes):
        with Image.open(io.BytesIO(data)) as image:
            self.content_type = Image.MIME.get(image.format or "")
            self.width, self.height = image.size
        if self.content_type not in CONTENT_TYPES:
            raise ValueError(f"Unsupported image type: {self.content_type}")


def make_version(data: bytes, version: Version) -> bytes:
    with Image.open(io.BytesIO(data)) as image:
        has_alpha = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
        if has_alpha:
            small = image.convert("RGBA")
        else:
            small = image.convert("RGB")
        small.thumbnail(version.size)
        out = io.BytesIO()
        if version.format == "WEBP":
            small.save(out, format="WEBP", quality=WEBP_QUALITY)
        else:
            small.save(out, format=version.format)
    return out.getvalue()


def public_url(image: ImageFile) -> str:
    return storage.public_url(image.get_s3_file())


def key(image: ImageFile, content_type: str) -> str:
    """an image and its versions are kept together: <original id>/<version>.<extension>"""
    # the id of the original without loading it
    original_id = image.original_id  # type: ignore[attr-defined]
    if original_id:
        name = f"{original_id}/{image.get_version()}"
    else:
        name = f"{image.get_id()}/{ORIGINAL}"
    return f"{KEY_PREFIX}{name}.{EXTENSIONS[content_type]}"


def new_image(data: bytes, **fields) -> ImageFile:
    """
    stores the image: the ImageFile and its bytes, together or not at all.
    Raises IntegrityError if it's there already (like stored at the same time somewhere else)
    """
    info = ImageInfo(data)
    image = ImageFile(
        width=info.width,
        height=info.height,
        **fields,
    )
    # the rows go first, so an image that's there already fails before it's uploaded
    with db.atomic():
        image.s3_file = storage.new_file(
            key(image, info.content_type), data, info.content_type
        )
        image.save(force_insert=True)
        storage.upload(image.get_s3_file(), data)
    return image


def stored_image(url: str) -> ImageFile | None:
    """the image if we have it already, without downloading it"""
    return ImageFile.get_or_none(ImageFile.source == url)


def get_image(url: str) -> ImageFile | None:
    """the image, downloaded and stored first if we don't have it. None if that fails"""
    image = stored_image(url)
    if image:
        return image
    with downloading.hold(url):
        return __download_image(url)


def __download_image(url: str) -> ImageFile | None:
    # it may have been downloaded while we waited
    image = stored_image(url)
    if image:
        return image

    try:
        data = download(url)
        image = new_image(data, source=url)
    except IntegrityError:
        # downloaded at the same time somewhere else, theirs is the same image
        return stored_image(url)
    except Exception as e:
        logger.error("Could not download image %s: %s", url, e)
        return None
    logger.info(
        "Stored %s: %s %dx%d, %d bytes, from %s",
        image.get_id(),
        image.get_content_type(),
        image.get_width(),
        image.get_height(),
        image.get_size(),
        url,
    )
    # while we have the bytes, so they aren't downloaded from the bucket again
    get_versions(image, data)
    return image


def stored_versions(image: ImageFile) -> dict[str, ImageFile]:
    """the versions that are made already, by name"""
    # with their S3File, it's needed for their URLs
    versions = (
        ImageFile.select(ImageFile, S3File)
        .join(S3File)
        .where(ImageFile.original == image.get_id())
    )
    return {v.get_version(): v for v in versions}


def store_version(image: ImageFile, version: Version, data: bytes) -> ImageFile | None:
    """makes the version from the original's bytes and stores it"""
    started = time.monotonic()
    try:
        made = new_image(
            make_version(data, version), original=image.get_id(), version=version.name
        )
    except IntegrityError:
        # made at the same time somewhere else
        return stored_versions(image).get(version.name)
    logger.info(
        "Stored %s: %s of %s, %s %dx%d, %d bytes, %.2fs",
        made.get_id(),
        version.name,
        image.get_id(),
        made.get_content_type(),
        made.get_width(),
        made.get_height(),
        made.get_size(),
        time.monotonic() - started,
    )
    return made


def is_own_version(image: ImageFile, version: Version) -> bool:
    """
    the image is small enough to be the version as it is, so no copy is made.
    Not GIFs, they can be animated and large, a version is a still image
    """
    width, height = version.size
    return (
        image.get_content_type() in SERVED_AS_IS
        and image.get_width() <= width
        and image.get_height() <= height
    )


def get_versions(image: ImageFile, data: bytes | None = None) -> dict[str, ImageFile]:
    """
    all versions of the image by name, the missing ones are made first.
    data is the image's bytes if we have them, else they're downloaded (once)
    """
    versions = {}
    to_make = []
    for version in VERSIONS.values():
        if is_own_version(image, version):
            versions[version.name] = image
        else:
            to_make.append(version)

    stored = stored_versions(image)
    if all(version.name in stored for version in to_make):
        return versions | {version.name: stored[version.name] for version in to_make}
    with making_versions.hold(image.get_id()):
        # some may have been made while we waited
        stored = stored_versions(image)
        missing = [version for version in to_make if version.name not in stored]
        versions |= {v.name: stored[v.name] for v in to_make if v.name in stored}
        if data is None:
            data = storage.download(image.get_s3_file())
        if data is None:
            logger.error("%s has no bytes, can't make its versions", image.get_id())
            return versions
        for version in missing:
            made = store_version(image, version, data)
            if made:
                versions[version.name] = made
        return versions


def store_upload(data: bytes) -> ImageFile:
    """an uploaded image, stored with all its versions. Raises if it's not an image we take"""
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError(f"Image is over {MAX_IMAGE_BYTES} bytes")
    image = new_image(data)
    logger.info(
        "Stored %s: %s %dx%d, %d bytes, uploaded",
        image.get_id(),
        image.get_content_type(),
        image.get_width(),
        image.get_height(),
        image.get_size(),
    )
    get_versions(image, data)
    return image
