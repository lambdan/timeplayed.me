import logging
import os

DEBUG = os.environ.get("DEBUG") == "1"
LOGLEVEL_ENV = os.environ.get("LOGLEVEL", "").upper()

if DEBUG:
    print("⚠️⚠️⚠️ Running in DEBUG mode ⚠️⚠️⚠️")


FALLBACK_URL = "http://localhost"


def timeplayed_url() -> str:
    url = os.environ.get("TIMEPLAYED_URL", "").rstrip("/")
    if url:
        return url
    logging.getLogger("globals").warning(
        f"TIMEPLAYED_URL not set, using {FALLBACK_URL}"
    )
    return FALLBACK_URL


MINIMUM_SESSION_LENGTH = int(os.environ.get("MINIMUM_SESSION_LENGTH", "0"))
# longest an activity can be, from Discord or live. A longer one was likely left open, so
# only its start is kept
MAXIMUM_SESSION_LENGTH = 16 * 60 * 60
# longest session POST /activity takes, against inflating playtime
MAXIMUM_ADDED_SESSION_LENGTH = 8 * 60 * 60

# integrations, enabled by providing their credentials
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "")
IGDB_CLIENT_ID = os.environ.get("IGDB_CLIENT_ID", "")
IGDB_CLIENT_SECRET = os.environ.get("IGDB_CLIENT_SECRET", "")
DISCORD_ENABLED = bool(DISCORD_TOKEN)
IGDB_ENABLED = bool(IGDB_CLIENT_ID and IGDB_CLIENT_SECRET)
OBLIVIONIS_DB = os.environ.get("OBLIVIONIS_DB", "")
OBLIVIONIS_ENABLED = bool(OBLIVIONIS_DB)

# where new files go (required). The bucket has to be publicly readable, browsers load
# files straight from it
S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "").rstrip("/")
S3_REGION = os.environ.get("S3_REGION", "")
S3_BUCKET = os.environ.get("S3_BUCKET", "")
S3_ACCESS_KEY = os.environ.get("S3_ACCESS_KEY", "")
S3_SECRET_KEY = os.environ.get("S3_SECRET_KEY", "")

# CRITICAL, INFO , DEBUG, WARNING, ERROR

if LOGLEVEL_ENV == "CRITICAL":
    LOGLEVEL = logging.CRITICAL
elif LOGLEVEL_ENV == "ERROR":
    LOGLEVEL = logging.ERROR
elif LOGLEVEL_ENV == "WARNING":
    LOGLEVEL = logging.WARNING
elif LOGLEVEL_ENV == "DEBUG":
    LOGLEVEL = logging.DEBUG
else:
    LOGLEVEL = logging.INFO

logging.basicConfig(
    level=LOGLEVEL, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
