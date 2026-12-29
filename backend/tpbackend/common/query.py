from peewee import fn

from tpbackend.storage import Activity
from tpbackend.utils2 import assertTimezone, ts_to_dt


def sort_by(query, column, order: str):
    """order the query by column, games/users/platforms without stats (nulls) always last"""
    if order == "desc":
        return query.order_by(column.desc(nulls="LAST"))
    return query.order_by(column.asc(nulls="LAST"))


def _epoch(column):
    return fn.date_part("epoch", column)


# when an activity started, in seconds since epoch. only when it ended is stored
ACTIVITY_STARTED = _epoch(Activity.timestamp) - Activity.seconds


def in_range(query, after: int | None = None, before: int | None = None):
    """activities played some time between after and before (ms, both optional)"""
    if after:
        query = query.where(Activity.timestamp > assertTimezone(ts_to_dt(after)))
    if before:
        query = query.where(ACTIVITY_STARTED < before / 1000)
    return query


def seconds_in_range(after: int | None = None, before: int | None = None):
    """the seconds of an activity that were played between after and before (ms, both optional)"""
    if not after and not before:
        return Activity.seconds
    end = _epoch(Activity.timestamp)
    start = end - Activity.seconds
    if before:
        end = fn.LEAST(end, before / 1000)
    if after:
        start = fn.GREATEST(start, after / 1000)
    return fn.GREATEST(0, fn.ROUND(end - start)).cast("integer")
