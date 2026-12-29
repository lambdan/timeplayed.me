"""
Who sees which activity and games. Every public route goes through this, only the admin
routes show everything
"""

from tpbackend.permissions import Permission
from tpbackend.storage import Activity, Game, User


def private_condition(viewer: User | None = None):
    """
    the private users, but the viewer. Private users' activity is only on their own
    user page, so pass the viewer only for routes that are about one user
    """
    private = User.permissions.contains_any(  # type: ignore
        str(Permission.PRIVATE), str(Permission.QUARANTINED)
    )
    if viewer:
        private = private & (User.id != viewer.get_id())
    return private


def nsfw_game_ids():
    """
    Subquery with the ids of NSFW games and all their children (any depth), like
    Game.get_nsfw(). UNION (not UNION ALL) so it ends even if parents loop
    """
    nsfw = (
        Game.select(Game.id.alias("game_id"))
        .where(Game.nsfw == True)  # noqa: E712
        .cte("nsfw_games", recursive=True, columns=("game_id",))
    )
    child = Game.alias()
    children = child.select(child.id).join(nsfw, on=(child.parent == nsfw.c.game_id))
    games = nsfw.union(children)
    return games.select_from(games.c.game_id)


def played_game_ids(user: User):
    """
    Subquery with the ids of the games the user has played, and all their parents (their
    playtime is counted there too). Hidden activity too, they see it in their own list
    """
    played = (
        Game.select(Game.id.alias("game_id"), Game.parent.alias("parent_id"))
        .where(Game.id.in_(Activity.select(Activity.game).where(Activity.user == user)))
        .cte("played_games", recursive=True, columns=("game_id", "parent_id"))
    )
    parent = Game.alias()
    parents = parent.select(parent.id, parent.parent).join(
        played, on=(parent.id == played.c.parent_id)
    )
    games = played.union(parents)
    return games.select_from(games.c.game_id)


def not_nsfw_activity(viewer: User | None = None):
    """NSFW games' activity is only for the player themselves"""
    not_nsfw = Activity.game.not_in(nsfw_game_ids())
    if viewer:
        return not_nsfw | (Activity.user == viewer)
    return not_nsfw


def visible_activity(viewer: User | None = None, one_user=False):
    """
    one_user: it's filtered to one user, so private users see their own activity. They
    are left out of everything else, even for themselves
    """
    private_viewer = viewer if one_user else None
    private_users = User.select(User.id).where(private_condition(private_viewer))
    return Activity.user.not_in(private_users) & not_nsfw_activity(viewer)


def visible_games(viewer: User | None = None):
    """NSFW games only exist for those who have played them"""
    not_nsfw = Game.id.not_in(nsfw_game_ids())
    if viewer:
        return not_nsfw | Game.id.in_(played_game_ids(viewer))
    return not_nsfw


def visible_children_ids(game: Game, viewer: User | None = None) -> list[int]:
    children = list(game.children)
    if game.get_nsfw() or any(child.nsfw for child in children):
        children = Game.select().where((Game.parent == game) & visible_games(viewer))
    return [child.get_id() for child in children]
