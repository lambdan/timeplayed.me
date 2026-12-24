from tpbackend.activity.models import (
    API_Activity,
    API_LiveActivity,
    API_PostActivity,
    API_PatchActivity,
    API_PostLiveActivity,
)
from tpbackend.igdb.controller import get_or_create_game_by_steam_id
from tpbackend.igdb.controller import enabled as igdb_enabled
from tpbackend.activity.query import ActivityQuery
from tpbackend.api.responses import (
    bad_request,
    forbidden,
    internal_server_error,
    not_found,
    service_unavailable,
)
from tpbackend.game.select import GameSelect
from tpbackend.globals import MAXIMUM_MANUAL_SESSION_LENGTH, MINIMUM_SESSION_LENGTH
from tpbackend.igdb.controller import get_or_create_game
from tpbackend.operations import (
    add_session,
    get_overlapping_games,
    get_same_game_activities,
    resolve_pc_platform,
)
from tpbackend.platform.utils import display_name
from tpbackend.storage import (
    Activity,
    LiveActivity,
    LiveActivity_or_none,
    Platform_or_none,
    User,
)
from tpbackend.utils2 import now, ts_to_dt
import datetime
import logging
from typing import cast

logger = logging.getLogger("activity_controller")


def add_through_api(user: User, data: API_PostActivity) -> API_Activity:
    if data.seconds < MINIMUM_SESSION_LENGTH:
        return bad_request(
            f"Activity not long enough (minimum is {MINIMUM_SESSION_LENGTH} seconds)"
        )
    if data.seconds > MAXIMUM_MANUAL_SESSION_LENGTH:
        return bad_request("Activity too long (maximum is 8 hours)")

    game = None
    if data.game_id:
        game = GameSelect.by_id(data.game_id)
    elif data.igdb_id:
        game = get_or_create_game(
            data.igdb_id, history_create_msg="Created during API activity add (IGDB)"
        )
    elif data.steam_id:
        game = get_or_create_game_by_steam_id(
            data.steam_id, history_create_msg="Created during API activity add (Steam)"
        )
    else:
        return bad_request("game_id, igdb_id or steam_id must be provided")

    if not game and not data.game_id and not igdb_enabled():
        return service_unavailable("Game not in database, and IGDB is not enabled")
    if not game:
        return not_found("Game not found")

    platform = Platform_or_none(data.platform_id)
    if not platform:
        return not_found("Platform not found")
    platform = resolve_pc_platform(user, platform)

    ended = now()
    started = ended - datetime.timedelta(seconds=data.seconds)
    # on the same platform they're merged instead
    for activity in get_same_game_activities(user, game, started, ended):
        if activity.get_platform() != platform:
            return bad_request(
                f"You already have activity for this game at that time, on {display_name(activity.get_platform())}"
            )
    # at most two games at once
    if len(get_overlapping_games(user, started, ended, exclude=game)) >= 2:
        return bad_request("Activity overlaps two other games")

    added = add_session(
        user=user,
        game=game,
        seconds=data.seconds,
        platform=platform,
        timestamp=ended,
    )
    if added[0]:
        activity = added[0]
        activity.add_history("Activity source: API")
        activity.save()
        return API_Activity.from_activity(activity)
    logger.error("Failed to add activity for user %s, game %s", user.id, game.id)
    return internal_server_error("Something went wrong...")


def delete_through_api(user: User, activity_id: int):
    act = ActivityQuery.base(include_hidden=True)
    # act = act.user(act, user)
    act = ActivityQuery.id(act, activity_id)
    get = act.first()
    if not get:
        return not_found("Activity not found")
    get = cast(Activity, get)
    if get.get_user() == user:
        get.delete_instance()
        return "Deleted!"
    else:
        return forbidden("You cannot delete someone else's activity")


def patch_through_api(
    user: User, activity_id: int, data: API_PatchActivity
) -> API_Activity:
    """same checks as deleting: the user's own activity, hidden ones too"""
    act = ActivityQuery.base(include_hidden=True)
    act = ActivityQuery.id(act, activity_id).first()
    if not act:
        return not_found("Activity not found")
    act = cast(Activity, act)
    if act.get_user() != user:
        return forbidden("You cannot change someone else's activity")
    sent = data.model_fields_set

    # look everything up first, so a bad id changes nothing
    game = None
    if "game_id" in sent:
        if data.game_id is None:
            return bad_request("game_id cannot be null")
        game = GameSelect.by_id(data.game_id)
        if not game:
            return not_found("Game not found")

    platform = None
    if "platform_id" in sent:
        if data.platform_id is None:
            return bad_request("platform_id cannot be null")
        platform = Platform_or_none(data.platform_id)
        if not platform:
            return not_found("Platform not found")

    changed = False
    if game and game.get_id() != act.get_game().get_id():
        if get_same_game_activities(user, game, act.get_started(), act.get_ended()):
            return bad_request("You already have activity for that game at that time")
        act.set_game(game)
        changed = True
    if platform and platform.get_id() != act.get_platform().get_id():
        act.set_platform(platform)
        changed = True
    if changed:
        act.save()
    return API_Activity.from_activity(act)


def get_live_activity_through_api(user: User) -> API_LiveActivity:
    act = LiveActivity_or_none(user=user)
    if not act:
        return not_found("No live activity found")
    return API_LiveActivity.from_live_activity(act)


def abort_live_activity_through_api(user: User):
    act = LiveActivity_or_none(user=user)
    if not act:
        return not_found("No live activity found")
    act.delete_instance()
    return "Aborted"


def stop_live_activity_through_api(user: User) -> API_Activity:
    act = LiveActivity_or_none(user=user)
    if not act:
        return not_found("No live activity found")

    # a longer one was likely forgotten, so the start is what's kept
    started = act.get_started_datetime()
    seconds = int((now() - started).total_seconds())
    seconds = min(seconds, MAXIMUM_MANUAL_SESSION_LENGTH)

    result = add_session(
        user=user,
        platform=act.get_platform(),
        game=act.get_game(),
        seconds=seconds,
        timestamp=started + datetime.timedelta(seconds=seconds),
    )

    sesh = result[0]
    act.delete_instance()  # Remove the live session from db
    if sesh:
        sesh.add_history("Activity source: API live activity")
        sesh.save()
        return API_Activity.from_activity(sesh)
    if isinstance(result[1], ValueError):
        return bad_request("Session ended, but not saved because it was too short")
    return internal_server_error("Something went wrong...")


def start_live_activity_through_api(
    user: User, data: API_PostLiveActivity
) -> API_LiveActivity:
    # already has one?
    existing = LiveActivity_or_none(user=user)
    if existing:
        return bad_request("You already have a live activity running")

    if not data.game_id and not data.igdb_id:
        return bad_request("game_id or igdb_id must be provided")

    game = None
    if data.game_id:
        game = GameSelect.by_id(data.game_id)
    elif data.igdb_id:
        game = get_or_create_game(
            data.igdb_id, history_create_msg="Created during API live activity start"
        )
    if not game and not data.game_id and not igdb_enabled():
        return service_unavailable("Game not in database, and IGDB is not enabled")
    if not game:
        return not_found("Game not found")

    platform = Platform_or_none(data.platform_id)
    if not platform:
        return not_found("Platform not found")

    new = LiveActivity.create(user=user, game=game, platform=platform, started=now())
    logger.info(
        f"User {user.get_name()} started live activity for game {game.get_name()} on platform {platform.get_name()}"
    )
    return API_LiveActivity.from_live_activity(new)
