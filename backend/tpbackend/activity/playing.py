"""
What's being played right now, from manual tracking (LiveActivity) and Discord presence
(DiscordPresence). Everyone only gets the number of players, who and what is only for the
player themselves
"""

import datetime

from tpbackend.activity.models import API_DiscordPlaying
from tpbackend.discord import sessions
from tpbackend.discord.presence import STALE_AFTER
from tpbackend.game.select import GameSelect
from tpbackend.permissions import Permission
from tpbackend.storage import DiscordPresence, Game, LiveActivity, Platform, User
from tpbackend.utils2 import dt_to_ts

# a manual session is left out when neither it started nor the user did anything within
# this long: likely abandoned (tab closed), but kept so they can still stop or abort it
MANUAL_INACTIVE_AFTER = datetime.timedelta(hours=8)


def is_inactive(live: LiveActivity, now: datetime.datetime) -> bool:
    last_sign = live.get_started_datetime()
    last_active = live.get_user().get_last_active()
    if last_active and last_active > last_sign:
        last_sign = last_active
    return now - last_sign > MANUAL_INACTIVE_AFTER


def is_counted(game: Game) -> bool:
    return not game.get_hidden() and not game.get_nsfw()


def is_counted_for(user: User, viewer: User | None) -> bool:
    """like visible_users, quarantined viewers only count themselves"""
    if viewer and viewer.is_quarantined():
        return user == viewer
    return not user.is_private()


def players_now(viewer: User | None, now: datetime.datetime) -> int:
    """
    how many users are playing something. Only what would be stored and counted: same
    permissions, no hidden or NSFW games and only users the viewer may see
    """
    players = set()

    for live in LiveActivity.select():
        user = live.get_user()
        if not is_counted_for(user, viewer) or not is_counted(live.get_game()):
            continue
        if user.has_permission(Permission.MANUAL_ACTIVITY) and not is_inactive(
            live, now
        ):
            players.add(user.get_id())

    presences = list(DiscordPresence.select())
    discord_ids = [p.get_discord_user_id() for p in presences]
    users = {
        u.get_discord_id(): u
        for u in User.select().where(User.discord_id << discord_ids)
    }
    for presence in presences:
        if now - presence.get_last_seen() > STALE_AFTER:
            # the bot isn't watching, they may have stopped
            continue
        user = users.get(presence.get_discord_user_id())
        # no user yet: created when the session is stored
        if not user or not user.has_permission(Permission.DISCORD_TRACKING):
            continue
        if not is_counted_for(user, viewer):
            continue
        # unknown games are created when the session is stored
        game = GameSelect.by_name_or_alias(sessions.game_name(presence.get_game_name()))
        if game and is_counted(game):
            players.add(user.get_id())

    return len(players)


def own_discord_playing(user: User, now: datetime.datetime) -> list[API_DiscordPlaying]:
    """
    What the user's Discord presence is tracking right now, newest first. Named as Discord
    says, the game may not be in the database yet. Also when they're private: it's only
    shown to them
    """
    discord_id = user.get_discord_id()
    if not discord_id or not user.has_permission(Permission.DISCORD_TRACKING):
        return []
    playing = []
    for presence in DiscordPresence.select().where(
        DiscordPresence.discord_user_id == discord_id
    ):
        if now - presence.get_last_seen() > STALE_AFTER:
            continue
        # the game and platform it'll be stored on
        game = GameSelect.by_name_or_alias(sessions.game_name(presence.get_game_name()))
        platform = Platform.get_or_none(
            Platform.abbreviation
            == sessions.platform_abbreviation(user, presence.get_platform())
        )
        # overlays, not what they're playing
        if game and game.get_hidden():
            continue
        # like the duration when it's stored
        started = presence.get_started()
        discord_started = presence.get_discord_started()
        if discord_started and discord_started < started:
            started = discord_started
        playing.append(
            API_DiscordPlaying(
                game_name=presence.get_game_name(),
                platform=presence.get_platform(),
                game_id=game.get_id() if game else None,
                platform_id=platform.get_id() if platform else None,
                started=dt_to_ts(started),
            )
        )
    return sorted(playing, key=lambda p: p.started, reverse=True)
