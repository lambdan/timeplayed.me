"""
Fixtures for e2e tests. Expects the environment from e2e/docker-compose.yml to be up
(see `make e2e`). Tests talk to the backend over HTTP, and to postgres directly for
setup (creating users/tokens etc) and assertions.
"""

import os

# must be set before importing anything from tpbackend, the db is configured on import
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_USER", "e2e")
os.environ.setdefault("DB_PASSWORD", "e2e")
os.environ.setdefault("OBLIVIONIS_DB", "oblivionis")
os.environ.setdefault("TIMEPLAYED_DB", "storage_v2")
os.environ.setdefault("CACHE_ENABLED", "false")

import io
from typing import cast

import boto3
import pytest
import requests
from PIL import Image
from playhouse.postgres_ext import PostgresqlExtDatabase

from tpbackend.storage import Game, Platform, User
from tpbackend.user.tokens import generate_token

DB_PORT = int(os.environ.get("E2E_DB_PORT", "55432"))
API_URL = os.environ.get("E2E_API_URL", "http://localhost:58000/api")
S3_URL = os.environ.get("E2E_S3_URL", "http://localhost:58333")
S3_BUCKET = "timeplayed"
# what the backend calls the bucket's host, inside docker
S3_URL_IN_DOCKER = "http://s3:8333"

TIMEPLAYED_TABLES = [
    "history",
    "token",
    "liveactivity",
    "activity",
    "discordhistory",
    "discordpresence",
    "game",
    '"user"',
    "platform",
    "game_cover",
    "imagefile",
    "s3_file",
    "recap",
]
# s3_bucket is kept: the backend remembers buckets by id
OBLIVIONIS_TABLES = ["activity", "game", '"user"']


@pytest.fixture(scope="session", autouse=True)
def s3_bucket():
    """the bucket the backend keeps images in, publicly readable like the real one"""
    s3 = boto3.client(
        "s3",
        endpoint_url=S3_URL,
        region_name="us-east-1",
        aws_access_key_id="e2e",
        aws_secret_access_key="e2e-secret",
    )
    existing = [b["Name"] for b in s3.list_buckets().get("Buckets", [])]
    if S3_BUCKET not in existing:
        s3.create_bucket(Bucket=S3_BUCKET)


def from_bucket(url: str) -> requests.Response:
    """loads a file like a browser would, the backend's URLs use the host inside docker"""
    assert url.startswith(S3_URL_IN_DOCKER), url
    return requests.get(S3_URL + url.removeprefix(S3_URL_IN_DOCKER))


@pytest.fixture(scope="session")
def db():
    import tpbackend.storage as storage
    import tpbackend.oblivionis.storage as oblivionis_storage

    for d in (storage.db, oblivionis_storage.db):
        d.init(d.database, port=DB_PORT, **d.connect_params)
    oblivionis_storage.db.connect()
    storage.db.connect()
    yield storage.db, oblivionis_storage.db
    storage.db.close()
    oblivionis_storage.db.close()


@pytest.fixture(autouse=True)
def clean_db(db):
    """
    Every test starts with empty tables
    """
    tp_db, oblivionis_db = cast(tuple[PostgresqlExtDatabase, PostgresqlExtDatabase], db)
    tp_db.execute_sql(
        f"TRUNCATE {', '.join(TIMEPLAYED_TABLES)} RESTART IDENTITY CASCADE"
    )
    oblivionis_db.execute_sql(
        f"TRUNCATE {', '.join(OBLIVIONIS_TABLES)} RESTART IDENTITY CASCADE"
    )


class Api:
    def __init__(self, token: str | None = None):
        self.session = requests.Session()
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def get(self, path: str, **kwargs) -> requests.Response:
        return self.session.get(API_URL + path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return self.session.post(API_URL + path, **kwargs)

    def put(self, path: str, **kwargs) -> requests.Response:
        return self.session.put(API_URL + path, **kwargs)

    def patch(self, path: str, **kwargs) -> requests.Response:
        return self.session.patch(API_URL + path, **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self.session.delete(API_URL + path, **kwargs)


@pytest.fixture
def api() -> Api:
    """
    Unauthenticated API client
    """
    return Api()


@pytest.fixture
def make_user():
    """
    Creates a user, returns (user, authenticated API client)
    """

    def _make(name: str = "testuser", **kwargs) -> tuple[User, Api]:
        user = cast(User, User.create(name=name, **kwargs))
        token = generate_token(user)
        return user, Api(token)

    return _make


@pytest.fixture
def make_game():
    def _make(name: str = "Test Game", **kwargs) -> Game:
        kwargs.setdefault("approved", True)
        return cast(Game, Game.create(name=name, **kwargs))

    return _make


def png_bytes(size=(600, 900), color=(200, 50, 50)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format="PNG")
    return out.getvalue()


@pytest.fixture
def upload_cover(make_user):
    """uploads a cover for a game through the admin API"""
    _, admin = make_user(name="cover uploader", permissions=["admin"])

    def _upload(game: Game, data: bytes | None = None) -> requests.Response:
        r = admin.put(
            f"/admin/game/{game.get_id()}/cover",
            data=data or png_bytes(),
            headers={"Content-Type": "application/octet-stream"},
        )
        return r

    return _upload


@pytest.fixture
def make_platform():
    def _make(abbreviation: str = "ps5", **kwargs) -> Platform:
        return cast(Platform, Platform.create(abbreviation=abbreviation, **kwargs))

    return _make
