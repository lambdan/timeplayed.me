import logging

from tpbackend.activity.visibility import visible_games
from tpbackend.common.query import sort_by
from tpbackend.common.stats_query import FamilyStatsQuery, StatsQuery
from tpbackend.storage import Activity, Game, User

logger = logging.getLogger("game_query")


class GameQuery:
    SORTS = {
        "name": Game.name,
        "id": Game.id,
        "created": Game.created,
        "updated": Game.updated,
        "release_year": Game.release_year,
    }

    @staticmethod
    def base(include_hidden=False):
        if include_hidden:
            return Game.select()
        else:
            return Game.select().where(Game.hidden == False)  # noqa: E712

    @staticmethod
    def visible_to(query, viewer: User | None):
        return query.where(visible_games(viewer))

    @staticmethod
    def apply_ids(
        query,
        game_ids: list[int],
    ):
        return query.where(Game.id.in_(game_ids))  # type: ignore

    @staticmethod
    def apply_sort(query, sort, order):
        return sort_by(query, GameQuery.SORTS[sort], order)

    @staticmethod
    def search(query, search: str):
        if not search or search.strip() == "":
            return query
        q = query.where(Game.search.contains(search.lower()))  # type: ignore
        # logger.debug(f"GameQuery search: {q.sql()}")
        return q


class GameStatsQuery(FamilyStatsQuery):
    MODEL = Game
    ACTIVITY_COLUMN = Activity.game
    COUNTS = {
        "user_count": StatsQuery.USER_COUNT,
        "platform_count": StatsQuery.PLATFORM_COUNT,
    }
    SORTS = {
        **StatsQuery.STATS_SORTS,
        **COUNTS,
        "name": Game.name,
        "id": Game.id,
    }

    @classmethod
    def base(cls, viewer: User | None = None, **kwargs):
        """like FamilyStatsQuery.base, without the games the viewer may not see"""
        query = super().base(viewer, **kwargs)
        query = query.where(Game.hidden == False)  # noqa: E712
        return query.where(visible_games(viewer))
