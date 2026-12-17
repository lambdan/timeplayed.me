import datetime
from zoneinfo import ZoneInfo


def seconds_per_day(
    end: datetime.datetime, seconds: int, zone: ZoneInfo
) -> dict[datetime.date, int]:
    """
    the seconds of a session that ended at end, split on midnight in the time zone.
    timestamps, not wall clock, so days with a DST change come out right
    """
    end_ts = end.timestamp()
    start_ts = end_ts - seconds
    out: dict[datetime.date, int] = {}
    day = datetime.datetime.fromtimestamp(start_ts, zone).date()
    last = datetime.datetime.fromtimestamp(end_ts, zone).date()
    while day <= last:
        next_day = day + datetime.timedelta(days=1)
        day_start = datetime.datetime.combine(day, datetime.time.min, zone).timestamp()
        day_end = datetime.datetime.combine(
            next_day, datetime.time.min, zone
        ).timestamp()
        out[day] = round(min(end_ts, day_end) - max(start_ts, day_start))
        day = next_day
    return out
