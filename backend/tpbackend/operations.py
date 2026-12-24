import datetime
import logging
from typing import cast

from tpbackend import utils2
from .storage import (
    Activity_or_none,
    Platform_or_none,
    User,
    Game,
    Platform,
    Activity,
    History,
    LiveActivity,
    db,
)
from tpbackend.game.select import GameSelect
from tpbackend.globals import MAXIMUM_SESSION_LENGTH, MINIMUM_SESSION_LENGTH
from tpbackend.permissions import Permission

logger = logging.getLogger("operations")


def get_overlapping_activities(
    user: User,
    game: Game,
    platform: Platform,
    incoming_ended_dt: datetime.datetime,
    incoming_seconds: int,
) -> list[Activity]:
    """
    Returns all activities for this user/game/platform that overlap the incoming one.
    They should be merged into the incoming activity and removed.
    """
    incoming_started_dt = incoming_ended_dt - datetime.timedelta(
        seconds=incoming_seconds
    )
    # anything that ended when or after the incoming activity started might overlap
    candidates = Activity.select().where(
        (Activity.user == user)
        & (Activity.game == game)
        & (Activity.platform == platform)
        & (Activity.timestamp >= incoming_started_dt)
    )

    overlapping = []
    for activity in candidates:
        activity = cast(Activity, activity)
        if activity.get_started() <= incoming_ended_dt:
            logger.info("⚠️ Detected overlapping activity: %s", activity)
            overlapping.append(activity)
    return overlapping


def get_overlapping_games(
    user: User,
    started: datetime.datetime,
    ended: datetime.datetime,
    exclude: Game,
) -> set[int]:
    """
    IDs of the other games the user has activity for between started and ended.
    Hidden activity (overlays) is left out
    """
    candidates = Activity.select().where(
        (Activity.user == user)
        & (Activity.game != exclude)
        & (Activity.hidden == False)  # noqa: E712
        & (Activity.timestamp > started)
    )
    games = set()
    for activity in candidates:
        activity = cast(Activity, activity)
        if activity.get_started() < ended:
            games.add(activity.get_game().get_id())
    return games


def get_same_game_activities(
    user: User,
    game: Game,
    started: datetime.datetime,
    ended: datetime.datetime,
) -> list[Activity]:
    """
    The user's activities of the game between started and ended, on any platform.
    Hidden ones are left out
    """
    candidates = Activity.select().where(
        (Activity.user == user)
        & (Activity.game == game)
        & (Activity.hidden == False)  # noqa: E712
        & (Activity.timestamp > started)
    )
    return [
        cast(Activity, a) for a in candidates if cast(Activity, a).get_started() < ended
    ]


def get_ancestors(game: Game) -> list[Game]:
    """parent, grandparent and so on"""
    ancestors = []
    parent = game.get_parent()
    while parent and parent not in ancestors:
        ancestors.append(parent)
        parent = parent.get_parent()
    return ancestors


def subtract_intervals(
    started: datetime.datetime,
    ended: datetime.datetime,
    cuts: list[tuple[datetime.datetime, datetime.datetime]],
) -> list[tuple[datetime.datetime, datetime.datetime]]:
    """What's left of started-ended after removing the cuts, in order"""
    pieces = []
    for cut_started, cut_ended in sorted(cuts):
        if cut_started > started:
            pieces.append((started, min(cut_started, ended)))
        started = max(started, cut_ended)
        if started >= ended:
            return pieces
    pieces.append((started, ended))
    return pieces


def overlapping_child_activities(parent: Activity) -> list[Activity]:
    """
    The user's activities of child games (any depth) on the same platform that overlap
    the parent activity. Hidden ones (like overlays) don't count, they aren't playtime.
    """
    children = parent.get_game().get_children()
    if not children:
        return []
    candidates = Activity.select().where(
        (Activity.user == parent.get_user())
        & (Activity.platform == parent.get_platform())
        & (Activity.game.in_(children))  # type: ignore
        & (Activity.hidden == False)  # noqa: E712
        & (Activity.timestamp > parent.get_started())
    )
    return [
        cast(Activity, a)
        for a in candidates
        if cast(Activity, a).get_started() < parent.get_ended()
    ]


def trim_around_children(parent: Activity) -> Activity:
    """
    Playing a child game (eg a FiveM server) often shows the parent (GTA V) as played
    too. The child keeps that time: it's removed from the parent activity, which can be
    split in two, or deleted if the children cover all of it (its history is moved to
    the child that overlapped it most).
    Returns what's left of the parent (the first piece if split), or that child if it was deleted.
    """
    children = overlapping_child_activities(parent)
    if not children:
        return parent

    pieces = subtract_intervals(
        parent.get_started(),
        parent.get_ended(),
        [(c.get_started(), c.get_ended()) for c in children],
    )
    minimum = max(1, MINIMUM_SESSION_LENGTH)
    pieces = [p for p in pieces if (p[1] - p[0]).total_seconds() >= minimum]
    child_ids = ", ".join(str(c.get_id()) for c in children)
    description = f"activity id {parent.get_id()} ('{parent.get_game().get_name()}', {parent.get_seconds()} seconds @ {parent.get_datetime().isoformat()})"

    with db.atomic():
        if not pieces:
            keep = max(
                children,
                key=lambda c: min(c.get_ended(), parent.get_ended())
                - max(c.get_started(), parent.get_started()),
            )
            keep.add_history(f"Removed parent game {description}, played as this game")
            History.update(activity=keep).where(History.activity == parent).execute()  # type: ignore
            parent.delete_instance()
            keep.save()
            logger.info(
                "Removed %s, covered by child game activities %s",
                description,
                child_ids,
            )
            return keep

        parent.add_history(f"Trimmed around child game activity ids {child_ids}")
        for started, ended in pieces[1:]:
            split = Activity.create(
                user=parent.get_user(),
                game=parent.get_game(),
                platform=parent.get_platform(),
                seconds=int((ended - started).total_seconds()),
                timestamp=ended,
                hidden=parent.get_hidden(),
            )
            split.add_history(
                f"Split from {description}, around child game activity ids {child_ids}"
            )
            split.save()
        started, ended = pieces[0]
        if ended != parent.get_ended():
            parent.set_datetime(ended)
        seconds = int((ended - started).total_seconds())
        if seconds != parent.get_seconds():
            parent.set_seconds(seconds)
        parent.save()
        logger.info(
            "Trimmed %s into %s pieces around child game activities %s",
            description,
            len(pieces),
            child_ids,
        )
        return parent


def trim_family_overlaps(activity: Activity) -> Activity:
    """
    Trims parent/child game overlaps involving this activity: it's trimmed around its
    children's activities, and its parents' activities are trimmed around it.
    Returns what's left of it, or the child activity it was merged into
    """
    if not activity.get_hidden():
        ancestors = get_ancestors(activity.get_game())
        if ancestors:
            parents = Activity.select().where(
                (Activity.user == activity.get_user())
                & (Activity.platform == activity.get_platform())
                & (Activity.game.in_(ancestors))  # type: ignore
                & (Activity.timestamp > activity.get_started())
            )
            for parent in parents:
                parent = cast(Activity, parent)
                if parent.get_started() < activity.get_ended():
                    trim_around_children(parent)
    return trim_around_children(activity)


def family_overlap_seconds(parent: Activity, children: list[Activity]) -> int:
    """how much of the parent activity the children cover"""
    left = subtract_intervals(
        parent.get_started(),
        parent.get_ended(),
        [(c.get_started(), c.get_ended()) for c in children],
    )
    return parent.get_seconds() - int(sum((e - s).total_seconds() for s, e in left))


def find_family_overlaps() -> list[tuple[Activity, list[Activity]]]:
    """
    Activities that overlap their child games' activities, like trim_around_children
    finds them, with those child activities
    """
    games_with_children = Game.select().where(
        Game.id.in_(Game.select(Game.parent).where(Game.parent.is_null(False)))  # type: ignore
    )
    descendants = {
        g.get_id(): {c.get_id() for c in g.get_children()}
        for g in cast(list[Game], list(games_with_children))
    }

    # (user, platform, game) -> activities
    by_key: dict[tuple[int, int, int], list[Activity]] = {}
    for activity in Activity.select():
        activity = cast(Activity, activity)
        key = (activity.user_id, activity.platform_id, activity.game_id)  # type: ignore
        by_key.setdefault(key, []).append(activity)

    result = []
    for (user_id, platform_id, game_id), parents in by_key.items():
        if game_id not in descendants:
            continue
        candidates = []
        for child_game_id in descendants[game_id]:
            candidates.extend(by_key.get((user_id, platform_id, child_game_id), []))
        candidates = [c for c in candidates if not c.get_hidden()]
        for parent in parents:
            children = [
                c
                for c in candidates
                if c.get_started() < parent.get_ended()
                and c.get_ended() > parent.get_started()
            ]
            if children:
                result.append((parent, children))
    result.sort(key=lambda r: r[0].get_id())
    return result


def merge_into(
    keep: Activity,
    others: list[Activity],
    started: datetime.datetime,
    ended: datetime.datetime,
):
    """
    Makes `keep` span from `started` to `ended`. `others` are merged into it: their
    history is moved over (so things like where they came from aren't lost), then they're deleted
    """
    with db.atomic():
        for activity in others:
            keep.add_history(
                f"overlapped activity id {activity.get_id()} ({activity.get_seconds()} seconds @ {activity.get_datetime().isoformat()})"
            )
            History.update(activity=keep).where(History.activity == activity).execute()  # type: ignore
            activity.delete_instance()
        if ended != keep.get_ended():
            keep.set_datetime(ended)
        seconds = int((ended - started).total_seconds())
        if seconds != keep.get_seconds():
            keep.set_seconds(seconds)
        keep.save()


def is_too_long(user: User, seconds: int) -> bool:
    return seconds > MAXIMUM_SESSION_LENGTH and not user.has_permission(
        Permission.LONG_SESSIONS
    )


def find_too_long_activities() -> list[Activity]:
    """
    longest first. Left out: users with long_sessions, and hidden ones since they aren't
    playtime
    """
    query = (
        Activity.select()
        .where(
            (Activity.seconds > MAXIMUM_SESSION_LENGTH)
            & (Activity.hidden == False)  # noqa: E712
        )
        .order_by(Activity.seconds.desc(), Activity.id.desc())
    )
    activities = [cast(Activity, a) for a in query]
    return [a for a in activities if is_too_long(a.get_user(), a.get_seconds())]


def cut_too_long(activity: Activity):
    """
    Keeps the first MAXIMUM_SESSION_LENGTH of an activity that's longer than that, unless
    the user has long_sessions. What it was before is in its history
    """
    if not is_too_long(activity.get_user(), activity.get_seconds()):
        return
    started = activity.get_started()
    activity.add_history(f"Too long, cut to {MAXIMUM_SESSION_LENGTH} seconds")
    activity.set_datetime(started + datetime.timedelta(seconds=MAXIMUM_SESSION_LENGTH))
    activity.set_seconds(MAXIMUM_SESSION_LENGTH)
    activity.save()


def resolve_pc_platform(user: User, platform: Platform) -> Platform:
    """'pc' (unknown OS) becomes the user's pc_platform, others stay as they are"""
    if platform.get_abbreviation() != "pc":
        return platform
    resolved, _ = Platform.get_or_create(abbreviation=user.get_pc_platform())
    return resolved


def add_session(
    user: User,
    game: Game,
    seconds: int,
    platform: Platform,
    timestamp: datetime.datetime | None = None,
) -> tuple[Activity | None, Exception | None]:
    """
    Adds a new session to the database. If it overlaps existing activities, the longest
    of those is extended to cover all of them instead, and the others are merged into it.
    Only the first MAXIMUM_SESSION_LENGTH is kept, of the session and of what it's merged into,
    unless the user has long_sessions.
    Then parent/child game overlaps are trimmed (see trim_family_overlaps), so the
    returned activity can be the child game's, if this session was all covered by one.
    Returns a tuple of (Activity, None) on success, or (None, Exception) on failure.
    """
    if seconds < MINIMUM_SESSION_LENGTH:
        return None, ValueError(
            f"Session must be at least {MINIMUM_SESSION_LENGTH} seconds long"
        )

    try:
        platform = resolve_pc_platform(user, platform)
        platform = Platform_or_none(platform.id)  # type: ignore
        if not platform:
            raise Exception("Platform is None somehow... this shouldnt be possible")

        # now if not provided
        timestamp = timestamp or utils2.now()

        started = timestamp - datetime.timedelta(seconds=seconds)
        # before looking for overlaps, or it would swallow sessions from after the cut
        full_seconds = seconds
        if is_too_long(user, seconds):
            seconds = MAXIMUM_SESSION_LENGTH
            timestamp = started + datetime.timedelta(seconds=seconds)
        overlapping_activities = get_overlapping_activities(
            user=user,
            game=game,
            platform=platform,
            incoming_ended_dt=timestamp,
            incoming_seconds=seconds,
        )
        if overlapping_activities:
            # extend the longest overlapping activity to cover all of them and this session
            keep = max(overlapping_activities, key=lambda a: a.get_seconds())
            others = [a for a in overlapping_activities if a.get_id() != keep.get_id()]
            keep.add_history(
                f"Merged in an overlapping session ({seconds} seconds @ {timestamp.isoformat()})"
            )
            if full_seconds > seconds:
                keep.add_history(f"That session was cut from {full_seconds} seconds")
            merge_into(
                keep,
                others,
                started=min(
                    [started] + [a.get_started() for a in overlapping_activities]
                ),
                ended=max(
                    [timestamp] + [a.get_ended() for a in overlapping_activities]
                ),
            )
            logger.info(
                "Merged session (%s seconds @ %s) and %s other activities into activity id %s",
                seconds,
                timestamp.isoformat(),
                len(others),
                keep.get_id(),
            )
            cut_too_long(keep)
            return trim_family_overlaps(keep), None

        raw_activity = Activity.create(
            user=user,
            game=game,
            seconds=seconds,
            platform=platform,
            timestamp=timestamp,
            hidden=game.get_hidden(),
        )

        activity = Activity_or_none(raw_activity.id, include_hidden=True)
        if not activity:
            raise Exception("Failed to retrieve newly created activity")
        if full_seconds > seconds:
            activity.add_history(f"Session was cut from {full_seconds} seconds")
            activity.save()

        logger.info(
            "Added activity id %s for user %s: %s (%s) - %s seconds @ %s (hidden: %s)",
            activity.get_id(),
            activity.get_user().get_name(),
            activity.get_game().get_name(),
            activity.get_platform().get_abbreviation(),
            activity.get_seconds(),
            activity.get_datetime().isoformat(),
            activity.get_hidden(),
        )
        return trim_family_overlaps(activity), None
    except Exception as e:
        logger.error("Failed to add session for user %s: %s", user.id, e)
        return None, e


def adopt_name(game: Game, external_name: str, source: str) -> tuple[str, bool]:
    """
    For matching our games with IGDB games:
    if the names differ, take the external name and keep ours as alias.
    returns (report, conflict), conflict means another game already has that name so we didn't rename
    """
    if external_name == game.get_name():
        return "", False

    out = "⚠️ Name mismatch!"
    out += f"\n- Our name: `{game.get_name()}`"
    out += f"\n- {source} name: `{external_name}`"

    # an alias of this game is fine, eg going back to an earlier IGDB ID
    if external_name not in game.get_aliases():
        other = GameSelect.by_name_or_alias(external_name)
        if other and other.get_id() != game.get_id():
            out += f"\n OTHER GAME HAS {source} NAME AS NAME OR ALIAS: '{other.get_label()}' (id: {other.get_id()})"
            return out, True

    old_name = game.get_name()
    game.remove_alias(external_name)
    game.set_name(external_name)
    game.add_alias(old_name)
    out += f"\n- Replaced name with {source} name and added old name as alias\n"
    return out, False


def merge_aliases(source: Game, target: Game) -> list[str]:
    """
    Sources name and aliases that target doesn't already have (as name or alias)
    """
    have = {target.get_name(), *target.get_aliases()}
    res = []
    for name in [source.get_name(), *source.get_aliases()]:
        if name not in have and name not in res:
            res.append(name)
    return res


def merge_games(source: Game, target: Game) -> int:
    """
    Merges source into target: moves all activities (all users), live activities and
    child games over, keeps sources name and aliases as aliases, then deletes source.
    Returns how many activities were moved.
    """
    if source.get_id() == target.get_id():
        raise ValueError("Cannot merge a game into itself")

    # all or nothing, a half merged game would be a mess to clean up
    with db.atomic():
        activities = list(Activity.select().where(Activity.game == source))  # type: ignore
        for act in activities:
            act.set_game(target)
            act.save()

        LiveActivity.update(game=target).where(LiveActivity.game == source).execute()  # type: ignore

        for child in source.get_children(recursive=False):
            # target can be a child of source, its parent is cleared when source is deleted
            if child.get_id() != target.get_id():
                child.set_parent(target)
                child.save()

        # keep anything target is missing. steam_id is unique, so clear it from source first
        if source.steam_id and not target.steam_id:
            steam_id = source.steam_id
            source.set_steam_id(None)
            source.save()
            target.set_steam_id(steam_id)  # type: ignore
        # the setters add history, so it's visible what came from the merge
        for field, setter in [
            ("release_year", target.set_release_year),
            # merging shouldn't uncensor anything
            ("nsfw", target.set_nsfw),
        ]:
            if getattr(source, field) and not getattr(target, field):
                setter(getattr(source, field))

        # an uploaded cover is kept, unless target has its own
        uploaded = source.get_uploaded_cover()
        if uploaded and not target.get_uploaded_cover():
            target.set_uploaded_cover(uploaded)

        for alias in merge_aliases(source, target):
            target.add_alias(alias)
        target.add_history(
            f"Merged in '{source.get_name()}' ({source.get_id()}), {len(activities)} activities"
        )
        target.save()

        logger.info(
            "Merged game %s '%s' into %s '%s' (%s activities)",
            source.get_id(),
            source.get_name(),
            target.get_id(),
            target.get_name(),
            len(activities),
        )
        source.delete_instance()
    return len(activities)


def sync_activities_hidden(game: Game) -> int:
    """
    Sets hidden state of all of games activities to match the game.
    Returns how many activities were changed.
    """
    changed = 0
    for activity in Activity.select().where(Activity.game == game):
        activity = cast(Activity, activity)
        if activity.get_hidden() == game.get_hidden():
            continue
        activity.set_hidden(game.get_hidden())
        activity.save()
        changed += 1
    return changed


def find_overlapping_groups() -> list[list[Activity]]:
    """
    Groups of activities (same user/game/platform) that overlap each other in time.
    Only groups with more than one activity are returned, each sorted by start.
    """
    by_key: dict[tuple[int, int, int], list[Activity]] = {}
    for activity in Activity.select():
        activity = cast(Activity, activity)
        key = (activity.user_id, activity.game_id, activity.platform_id)  # type: ignore
        by_key.setdefault(key, []).append(activity)

    groups = []
    for activities in by_key.values():
        activities.sort(key=lambda a: a.get_started())
        group = [activities[0]]
        group_ended = activities[0].get_ended()
        for activity in activities[1:]:
            if activity.get_started() <= group_ended:
                group.append(activity)
                group_ended = max(group_ended, activity.get_ended())
                continue
            if len(group) > 1:
                groups.append(group)
            group = [activity]
            group_ended = activity.get_ended()
        if len(group) > 1:
            groups.append(group)
    return groups


def merge_overlapping_group(group: list[Activity]) -> Activity:
    """
    Merges overlapping activities into the longest one, which then spans from the
    earliest start to the latest end. The others are deleted.
    """
    keep = max(group, key=lambda a: a.get_seconds())
    merge_into(
        keep,
        [a for a in group if a.get_id() != keep.get_id()],
        started=min(a.get_started() for a in group),
        ended=max(a.get_ended() for a in group),
    )

    logger.info(
        "Merged %s overlapping activities into activity id %s",
        len(group) - 1,
        keep.get_id(),
    )
    return keep
