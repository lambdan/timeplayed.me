from peewee import JOIN, SQL, Case, Model, fn

from tpbackend.activity.visibility import visible_activity
from tpbackend.common.query import in_range, seconds_in_range, sort_by
from tpbackend.storage import Activity, User


def _not_hidden(value, default=None):
    """the value for activity that isn't hidden, for the aggregates"""
    return Case(None, [(Activity.hidden == False, value)], default)


def _count_distinct(column):
    return fn.COUNT(fn.DISTINCT(_not_hidden(column)))


class StatsQuery:
    """
    The rows of a model (games, platforms or users) with the stats of their activity.
    Subclasses are for one model each
    """

    MODEL: type[Model]
    # the stats of only some of the models, like how many users played a game
    COUNTS: dict = {}
    # by the names the API uses
    SORTS: dict = {}

    USER_COUNT = _count_distinct(Activity.user).alias("user_count")
    GAME_COUNT = _count_distinct(Activity.game).alias("game_count")
    PLATFORM_COUNT = _count_distinct(Activity.platform).alias("platform_count")

    AGGREGATES = {
        "activity_count": fn.COUNT(_not_hidden(1)).alias("activity_count"),
        "last_activity": fn.MAX(_not_hidden(Activity.timestamp)).alias("last_activity"),
        "first_activity": fn.MIN(_not_hidden(Activity.timestamp)).alias(
            "first_activity"
        ),
    }

    # sorts every model has
    STATS_SORTS = {"playtime": SQL('"total_seconds"'), **AGGREGATES}

    @classmethod
    def select(cls, after: int | None = None, before: int | None = None):
        """the model and its stats, with only the playtime between after and before (ms)"""
        seconds = _not_hidden(seconds_in_range(after, before), 0)
        query = cls.MODEL.select(
            cls.MODEL,
            fn.SUM(seconds).alias("total_seconds"),
            *cls.AGGREGATES.values(),
            *cls.COUNTS.values(),
        )
        return query.group_by(cls.MODEL.id)  # type: ignore

    @classmethod
    def apply_ids(cls, query, ids: list[int]):
        return query.where(cls.MODEL.id.in_(ids))  # type: ignore

    @classmethod
    def apply_sort(cls, query, sort, order):
        return sort_by(query, cls.SORTS[sort], order)


class FamilyStatsQuery(StatsQuery):
    """For the models that can have children: games and platforms"""

    # the activity's column for the model
    ACTIVITY_COLUMN = None

    @classmethod
    def base(
        cls,
        viewer: User | None = None,
        one_user=False,
        after: int | None = None,
        before: int | None = None,
        include_children=False,
    ):
        """
        after/before (ms): only the activity played between them, and only that part of
        it. one_user: it's also filtered to one user. include_children: the stats include
        all children (any depth)
        """
        query = cls.select(after, before)
        activity_of = cls.MODEL.id  # type: ignore
        if include_children:
            family = cls.family()
            query = query.with_cte(family).join(
                family,
                JOIN.LEFT_OUTER,
                on=(family.c.root_id == cls.MODEL.id),  # type: ignore
            )
            activity_of = family.c.member_id
        query = query.join(
            Activity,
            JOIN.LEFT_OUTER,
            # only what the viewer may see
            on=(cls.ACTIVITY_COLUMN == activity_of)
            & visible_activity(viewer, one_user),
        )
        return in_range(query, after, before)

    @classmethod
    def family(cls):
        """
        CTE with (root_id, member_id) rows: every row paired with itself and all its
        children, at any depth. UNION (not UNION ALL) so it ends even if parents loop
        """
        model = cls.MODEL
        family = model.select(
            model.id.alias("root_id"), model.id.alias("member_id")  # type: ignore
        ).cte(
            # games and platforms can be in the same query
            f"{model._meta.table_name}_family",  # type: ignore
            recursive=True,
            columns=("root_id", "member_id"),
        )
        child = model.alias()
        children = child.select(family.c.root_id, child.id).join(
            family, on=(child.parent == family.c.member_id)
        )
        return family.union(children)

    @classmethod
    def family_ids(cls, id: int):
        """Subquery with the ids of a row and all its children (any depth)"""
        family = cls.family()
        return family.select_from(family.c.member_id).where(family.c.root_id == id)

    @classmethod
    def top_level(cls, query):
        """Only the ones without a parent"""
        return query.where(cls.MODEL.parent.is_null())  # type: ignore
