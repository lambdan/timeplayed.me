from tpbackend.api.auth import OptionalUser
from tpbackend.user.utils import check_user_filter, require_login
import datetime
from typing import cast
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, Query
from tpbackend.api.responses import bad_request
from tpbackend.utils2 import clamp, validateTS
from tpbackend.activity.query import ActivityQuery
from tpbackend.api.params import (
    OptionalId,
    limit,
    query_game_include_children,
    query_id,
    query_platform_include_children,
    query_ts,
)
from tpbackend.charts.days import seconds_per_day
from tpbackend.charts.games import trending_games
from tpbackend.charts.models import PlaytimeChart, TrendingGame
from tpbackend.storage import (
    Activity,
)
import logging

logger = logging.getLogger("charts")
router = APIRouter()

# TODO, get rid of this file? move it somewhere else?


@router.get("/playtime/by_day", tags=["charts"], response_model=PlaytimeChart)
def get_playtime_by_day(
    viewer: OptionalUser,
    user: OptionalId = query_id("user"),
    game: OptionalId = query_id("game"),
    include_children: bool = query_game_include_children(),
    platform: OptionalId = query_id("platform"),
    include_child_platforms: bool = query_platform_include_children(),
    before=query_ts("before"),
    after=query_ts("after"),
    tz: str = Query(
        default="UTC",
        description="Time zone the days are in, like Europe/Stockholm. Always UTC for "
        "a user when logged out",
    ),
) -> PlaytimeChart:
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        return bad_request(f"Unknown time zone: {tz}")
    if user and (game or platform or before or after):
        require_login(viewer)
    if user and not viewer:
        # comparing time zones would give away the time of day they played
        zone = ZoneInfo("UTC")
    before = validateTS(before)
    after = validateTS(after)

    # 404 for private users, but to themselves
    check_user_filter(user, viewer)
    query = ActivityQuery.visible_to(ActivityQuery.base(), viewer, one_user=bool(user))
    if user:
        query = ActivityQuery.user(query, user)
    if game:
        query = ActivityQuery.game(query, game, include_children)
    if platform:
        query = ActivityQuery.platform(query, platform, include_child_platforms)
    if before:
        query = ActivityQuery.before(query, before)
    if after:
        query = ActivityQuery.after(query, after)

    daily_seconds: dict[datetime.date, int] = {}
    for activity in query:
        activity = cast(Activity, activity)
        days = seconds_per_day(activity.get_datetime(), activity.seconds, zone)
        for day, seconds in days.items():
            daily_seconds[day] = daily_seconds.get(day, 0) + seconds

    data = {"labels": [], "datasets": [{"label": "Playtime (seconds)", "data": []}]}
    for date in sorted(daily_seconds.keys()):
        data["labels"].append(date.strftime("%Y-%m-%d"))
        data["datasets"][0]["data"].append(daily_seconds[date])
    return PlaytimeChart.parse_obj(data)


def query_days():
    return Query(default=30, ge=1, le=365, description="How many days back it's about")


@router.get("/games/trending", tags=["charts"], response_model=list[TrendingGame])
def get_trending_games(
    viewer: OptionalUser, days: int = query_days(), limit=limit(10)
) -> list[TrendingGame]:
    return trending_games(viewer, days, clamp(int(limit), 1, 100))
