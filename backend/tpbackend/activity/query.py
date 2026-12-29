import datetime
import logging
from typing import Literal

from peewee import fn

from tpbackend.activity.visibility import visible_activity
from tpbackend.common.query import ACTIVITY_STARTED, sort_by
from tpbackend.game.query import GameStatsQuery
from tpbackend.platform.query import PlatformStatsQuery
from tpbackend.storage import Activity, User, Game, Platform
from tpbackend.utils2 import assertTimezone, validateTS, ts_to_dt

logger = logging.getLogger("activities_query")


class ActivityQuery:
    SORTS = {
        "id": Activity.id,
        "timestamp": Activity.timestamp,
        "started": ACTIVITY_STARTED,
        "seconds": Activity.seconds,
        "game": Game.name,
        "platform": fn.COALESCE(Platform.name, Platform.abbreviation),
    }

    @staticmethod
    def base(include_hidden=False):
        if include_hidden:
            return Activity.select()
        else:
            return Activity.select().where(Activity.hidden == False)  # noqa: E712

    @staticmethod
    def base_with_own_hidden(viewer: User | None):
        """hidden activities too, but only the viewer's own"""
        if viewer is None:
            return ActivityQuery.base()
        return Activity.select().where(
            (Activity.hidden == False) | (Activity.user == viewer)  # noqa: E712
        )

    @staticmethod
    def visible_to(query, viewer: User | None, one_user=False):
        """only what the viewer may see. one_user: it's also filtered to one user"""
        return query.where(visible_activity(viewer, one_user))

    @staticmethod
    def apply_sort(query, sort, order):
        if sort == "game":
            query = query.join(Game)
        if sort == "platform":
            query = query.join(Platform)
        query = sort_by(query, ActivityQuery.SORTS[sort], order)
        # many have the same length or game, id keeps the pages from overlapping
        return query.order_by_extend(Activity.id.desc())

    @staticmethod
    def id(query, activity_id: int):
        return query.where(Activity.id == activity_id)  # type: ignore

    @staticmethod
    def ids(
        query,
        activity_ids: list[int],
    ):
        return query.where(Activity.id.in_(activity_ids))  # type: ignore

    @staticmethod
    def user(query, user: int | User):
        return query.where(Activity.user == user)  # type: ignore

    @staticmethod
    def users(
        query,
        user_ids: list[int],
    ):
        return query.where(Activity.user.in_(user_ids))  # type: ignore

    @staticmethod
    def game(query, game: int | Game, include_children=False):
        """
        include_children: also activities of the game's children (any depth)
        """
        if include_children:
            game_ids = GameStatsQuery.family_ids(int(game))  # type: ignore
            return query.where(Activity.game.in_(game_ids))  # type: ignore
        return query.where(Activity.game == game)  # type: ignore

    @staticmethod
    def games(
        query,
        game_ids: list[int],
    ):
        return query.where(Activity.game.in_(game_ids))  # type: ignore

    @staticmethod
    def platform(query, platform: int | Platform, include_children=False):
        """
        include_children: also activities of the platform's children (any depth)
        """
        if include_children:
            platform_ids = PlatformStatsQuery.family_ids(int(platform))  # type: ignore
            return query.where(Activity.platform.in_(platform_ids))  # type: ignore
        return query.where(Activity.platform == platform)  # type: ignore

    @staticmethod
    def platforms(
        query,
        platform_ids: list[int],
    ):
        return query.where(Activity.platform.in_(platform_ids))  # type: ignore

    @staticmethod
    def before(query, before: int | datetime.datetime):
        if isinstance(before, int):
            before = ts_to_dt(before)
        dt = assertTimezone(before)
        return query.where(Activity.timestamp <= dt)  # type: ignore

    @staticmethod
    def after(query, after: int | datetime.datetime):
        if isinstance(after, int):
            after = ts_to_dt(after)
        dt = assertTimezone(after)
        return query.where(Activity.timestamp >= dt)  # type: ignore

    @staticmethod
    def min_seconds(query, seconds: int):
        return query.where(Activity.seconds >= seconds)  # type: ignore

    @staticmethod
    def max_seconds(query, seconds: int):
        return query.where(Activity.seconds <= seconds)  # type: ignore

    @staticmethod
    def count(query) -> int:
        logger.info("Counting query: %s", query.sql())
        res = query.count()
        logger.info("Count result: %d", res)
        return res
