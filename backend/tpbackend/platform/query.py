import logging

from tpbackend.common.query import sort_by
from tpbackend.common.stats_query import FamilyStatsQuery, StatsQuery
from tpbackend.storage import Activity, Platform

logger = logging.getLogger("platform_query")


class PlatformQuery:
    SORTS = {
        "name": Platform.name,
        "id": Platform.id,
        "created": Platform.created,
        "updated": Platform.updated,
    }

    @staticmethod
    def base():
        return Platform.select()

    @staticmethod
    def apply_ids(
        query,
        platform_ids: list[int],
    ):
        return query.where(Platform.id.in_(platform_ids))  # type: ignore

    @staticmethod
    def apply_sort(query, sort, order):
        return sort_by(query, PlatformQuery.SORTS[sort], order)

    @staticmethod
    def search(query, search: str):
        if not search or search.strip() == "":
            return query
        q = query.where(Platform.search.contains(search.lower()))  # type: ignore
        return q


class PlatformStatsQuery(FamilyStatsQuery):
    MODEL = Platform
    ACTIVITY_COLUMN = Activity.platform
    COUNTS = {
        "user_count": StatsQuery.USER_COUNT,
        "game_count": StatsQuery.GAME_COUNT,
    }
    SORTS = {
        **StatsQuery.STATS_SORTS,
        **COUNTS,
        "name": Platform.name,
        "id": Platform.id,
    }
