import logging

from peewee import JOIN, Case, fn
from tpbackend.activity.visibility import not_nsfw_activity, visible_users
from tpbackend.common.query import in_range, sort_by
from tpbackend.common.stats_query import StatsQuery
from tpbackend.permissions import Permission
from tpbackend.storage import User, Activity


def anonymous_condition():
    """like User.is_anonymous"""
    return User.permissions.contains(str(Permission.ANONYMOUS))  # type: ignore


logger = logging.getLogger("user_query")


# the name like API_User shows it, so sorting by name doesn't give away hidden names
SHOWN_NAME = Case(
    None,
    [
        (anonymous_condition(), fn.CONCAT("User ", User.id)),
    ],
    User.name,
)


class UserQuery:
    SORTS = {
        "name": SHOWN_NAME,
        "id": User.id,
        "created": User.created,
        "updated": User.updated,
    }

    @staticmethod
    def base():
        return User.select()

    @staticmethod
    def apply_ids(
        query,
        user_ids: list[int],
    ):
        return query.where(User.id.in_(user_ids))  # type: ignore

    @staticmethod
    def apply_sort(query, sort, order):
        return sort_by(query, UserQuery.SORTS[sort], order)

    @staticmethod
    def search(query, search: str):
        if not search or search.strip() == "":
            return query
        q = query.where(User.search.contains(search.lower()))  # type: ignore
        return q

    @staticmethod
    def public_search(query, search: str):
        """search, but anonymous users' real names don't match"""
        if not search or search.strip() == "":
            return query
        query = UserQuery.search(query, search)
        return query.where(~anonymous_condition())

    @staticmethod
    def visible_to(query, viewer: User | None, one_user=False):
        """only the users the viewer may see. one_user: they're asked for by id"""
        return query.where(visible_users(viewer, one_user))


class UserStatsQuery(StatsQuery):
    MODEL = User
    COUNTS = {
        "game_count": StatsQuery.GAME_COUNT,
        "platform_count": StatsQuery.PLATFORM_COUNT,
    }
    SORTS = {
        **StatsQuery.STATS_SORTS,
        **COUNTS,
        "name": SHOWN_NAME,
        "id": User.id,
    }

    @classmethod
    def base(
        cls,
        viewer: User | None = None,
        after: int | None = None,
        before: int | None = None,
    ):
        """
        after/before (ms): only the activity played between them, and only that part of
        it. Private users are in it, see UserQuery.visible_to
        """
        query = cls.select(after, before).join(
            Activity,
            JOIN.LEFT_OUTER,
            on=(Activity.user == User.id) & not_nsfw_activity(viewer),
        )
        return in_range(query, after, before)
