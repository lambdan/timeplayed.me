import datetime
import logging
import unicodedata

logger = logging.getLogger("utils2")


def js_iso(d: datetime.datetime) -> str:
    """
    Shortcut for converting to YYYY-MM-DDTHH:MM:SSZ
    """
    d = assertTimezone(d)
    return d.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now() -> datetime.datetime:
    """
    Shortcut for current time in UTC
    """
    return datetime.datetime.now(datetime.UTC)


def clamp(x: int, minimum: int, maximum: int) -> int:
    """
    Clamps x between minimum and maximum
    """
    if int(x) > int(maximum):
        return int(maximum)
    if int(x) < int(minimum):
        return int(minimum)
    return int(x)


def validateTS(ts) -> int | None:
    """
    Validates a timestamp (int > 0).
    Also tries to convert to int if possible.
    Returns None on failure
    """
    if ts is None or ts == "":
        return None

    if isinstance(ts, int) and ts > 0:
        if ts < 10**12:  # if it's in seconds, convert to ms
            ts *= 1000
        return ts
    elif isinstance(ts, datetime.datetime):
        return dt_to_ts(ts)
    try:
        return validateTS(int(ts))
    except Exception as _:
        pass
    return None


def assertTimezone(dt) -> datetime.datetime:
    assert isinstance(dt, datetime.datetime)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt


def dt_to_ts(dt: datetime.datetime) -> int:
    dt = assertTimezone(dt)
    return int(dt.timestamp() * 1000)


def dt_to_ts_or_none(dt: datetime.datetime | None) -> int | None:
    if dt is None:
        return None
    return dt_to_ts(dt)


def ts_to_dt(ts: int | float) -> datetime.datetime:
    if isinstance(ts, float):
        return ts_to_dt(int(ts * 1000))
    if ts < 10**12:  # if it's in seconds, convert to ms
        ts *= 1000
    return datetime.datetime.fromtimestamp(ts / 1000)


def parse_csv(input: int | str) -> list[int]:
    def ret(v):
        logger.info("parse_csv: '%s' -> %s", input, v)
        return v

    if isinstance(input, int):
        return ret([input])
    res = []
    input = input.replace("%2C", ",")  # replace url encoded
    for part in input.split(","):
        try:
            res.append(int(part))
        except Exception:
            continue
    return ret(res)


# shown as nothing, but not whitespace to Python: Hangul fillers and the Braille blank
INVISIBLE_LETTERS = {"\u115f", "\u1160", "\u2800", "\u3164", "\uffa0"}


def is_blank(name: str) -> bool:
    """
    Some Discord names are empty, or one made of invisible characters (spaces,
    zero-width and format characters, fillers) to look empty
    """
    for c in name:
        if c in INVISIBLE_LETTERS or c.isspace():
            continue
        if unicodedata.category(c) in ("Cc", "Cf", "Mn"):
            continue
        return False
    return True
