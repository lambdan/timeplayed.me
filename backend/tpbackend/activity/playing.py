"""
What's being played right now, from manual tracking (LiveActivity) and Discord presence
(DiscordPresence). Logged out there's only the number of players, logged in also what a
user is playing
"""

import datetime
from dataclasses import dataclass

from tpbackend.activity.models import API_DiscordPlaying, API_UserPlaying
from tpbackend.discord import sessions
from tpbackend.discord.presence import STALE_AFTER
from tpbackend.game.select import GameSelect
from tpbackend.permissions import Permission
from tpbackend.storage import DiscordPresence, Game, LiveActivity, Platform, User
from tpbackend.utils2 import dt_to_ts, is_blank

# a manual session is left out when neither it started nor the user did anything within
# this long: likely abandoned (tab closed), but kept so they can still stop or abort it
MANUAL_INACTIVE_AFTER = datetime.timedelta(hours=8)


def is_inactive(live: LiveActivity, now: datetime.datetime) -> bool:
    last_sign = live.get_started_datetime()
    last_active = live.get_user().get_last_active()
    if last_active and last_active > last_sign:
        last_sign = last_active
    return now - last_sign > MANUAL_INACTIVE_AFTER


@dataclass
class Session:
    """what a user is playing, that would be stored and counted when it ends"""

    user: User
    # new games and platforms from Discord are created when the session is stored
    game: Game | None
    platform: Platform | None
    started: datetime.datetime
    # what a new game will be called
    new_game_name: str | None = None


def fresh_presences(
    now: datetime.datetime, user: User | None = None
) -> list[DiscordPresence]:
    """without the ones the bot isn't watching anymore, they may have stopped"""
    query = DiscordPresence.select()
    if user:
        query = query.where(DiscordPresence.discord_user_id == user.get_discord_id())
    return [p for p in query if now - p.get_last_seen() <= STALE_AFTER]


def stored_game(presence: DiscordPresence) -> Game | None:
    """the game it'll be stored on"""
    return GameSelect.by_name_or_alias(sessions.game_name(presence.get_game_name()))


def stored_platform(user: User, presence: DiscordPresence) -> Platform | None:
    """the platform it'll be stored on"""
    return Platform.get_or_none(
        Platform.abbreviation
        == sessions.platform_abbreviation(user, presence.get_platform())
    )


def started(presence: DiscordPresence) -> datetime.datetime:
    """like the duration when it's stored"""
    discord_started = presence.get_discord_started()
    if discord_started and discord_started < presence.get_started():
        return discord_started
    return presence.get_started()


def current_sessions(
    now: datetime.datetime, only_user: User | None = None
) -> list[Session]:
    """
    Everyone's sessions (or one user's), manual ones first. Only what would be stored and counted: same
    permissions and no hidden games. Who may see them is up to the caller
    """
    found = []
    manual = LiveActivity.select()
    if only_user:
        manual = manual.where(LiveActivity.user == only_user)
    for live in manual:
        if is_inactive(live, now) or live.get_game().get_hidden():
            continue
        found.append(
            Session(
                user=live.get_user(),
                game=live.get_game(),
                platform=live.get_platform(),
                started=live.get_started_datetime(),
            )
        )

    presences = fresh_presences(now, only_user)
    discord_ids = [p.get_discord_user_id() for p in presences]
    users = {
        u.get_discord_id(): u
        for u in User.select().where(User.discord_id << discord_ids)
    }
    for presence in presences:
        user = users.get(presence.get_discord_user_id())
        # no user yet: created when the session is stored
        if not user or not user.has_permission(Permission.DISCORD_TRACKING):
            continue
        name = sessions.game_name(presence.get_game_name())
        if is_blank(name):
            continue
        game = stored_game(presence)
        if game and game.get_hidden():
            continue
        found.append(
            Session(
                user=user,
                game=game,
                platform=stored_platform(user, presence),
                started=started(presence),
                new_game_name=None if game else name,
            )
        )
    return found


def is_playing(user: User, game: Game, now: datetime.datetime) -> bool:
    """also when it's hidden or wouldn't be stored, it's about what the user knows"""
    if LiveActivity.get_or_none(
        (LiveActivity.user == user) & (LiveActivity.game == game)
    ):
        return True
    return any(stored_game(p) == game for p in fresh_presences(now, user))


def is_counted_for(user: User, viewer: User | None) -> bool:
    """like visible_users, quarantined viewers only count themselves"""
    if viewer and viewer.is_quarantined():
        return user == viewer
    return not user.is_private()


def players_now(viewer: User | None, now: datetime.datetime) -> int:
    """
    how many users are playing something, only the ones the viewer may see. NSFW games
    aren't counted
    """
    players = {
        session.user.get_id()
        for session in current_sessions(now)
        if is_counted_for(session.user, viewer)
        and not (session.game and session.game.get_nsfw())
    }
    return len(players)


def user_playing(
    user: User, viewer: User, now: datetime.datetime
) -> list[API_UserPlaying]:
    """
    What the user is playing, newest first. NSFW games only for themselves. A game that's
    tracked both manually and by Discord is stored once, so it's only here once
    """
    playing: dict[int | str | None, API_UserPlaying] = {}
    for session in current_sessions(now, user):
        game_id = session.game.get_id() if session.game else None
        key = game_id or session.new_game_name
        if key in playing:
            continue
        if session.game and session.game.get_nsfw() and user != viewer:
            continue
        playing[key] = API_UserPlaying(
            game_id=game_id,
            game_name=session.new_game_name,
            platform_id=session.platform.get_id() if session.platform else None,
            started=dt_to_ts(session.started),
        )
    return sorted(playing.values(), key=lambda p: p.started, reverse=True)


def own_discord_playing(user: User, now: datetime.datetime) -> list[API_DiscordPlaying]:
    """
    What the user's Discord presence is tracking right now, newest first. Named as Discord
    says, the game may not be in the database yet. Also when they're private: it's only
    shown to them
    """
    if not user.get_discord_id() or not user.has_permission(
        Permission.DISCORD_TRACKING
    ):
        return []
    playing = []
    for presence in fresh_presences(now, user):
        game = stored_game(presence)
        # overlays, not what they're playing
        if game and game.get_hidden():
            continue
        platform = stored_platform(user, presence)
        playing.append(
            API_DiscordPlaying(
                game_name=presence.get_game_name(),
                platform=presence.get_platform(),
                game_id=game.get_id() if game else None,
                platform_id=platform.get_id() if platform else None,
                started=dt_to_ts(started(presence)),
            )
        )
    return sorted(playing, key=lambda p: p.started, reverse=True)
