import datetime
import logging
from typing import cast

from tpbackend import operations
from tpbackend.discord import bot
from tpbackend.game.select import GameSelect
from tpbackend.globals import MINIMUM_SESSION_LENGTH
from tpbackend.permissions import Permission
from tpbackend.storage import User, Platform, Game
from tpbackend.utils2 import is_blank

logger = logging.getLogger("discord-sessions")

# what the history calls it
SOURCE = "Discord presence"


def game_name(incoming: str) -> str:
    """the name a game from Discord is looked up by"""
    return incoming.removesuffix(" with Medal").strip()


def platform_abbreviation(user: User, incoming: str | None) -> str:
    """the platform a session from Discord goes on"""
    # Discord activity is always on some platform, pc if it didn't say
    abbreviation = incoming or "pc"
    if abbreviation == "pc":
        # apply users set pc platform (pc/win/mac/linux)
        abbreviation = user.get_pc_platform() or "pc"
    return abbreviation


def get_game_by_name_or_alias_or_create(s: str) -> Game:
    game = GameSelect.by_name_or_alias(s)
    if not game:
        # we'll create it!
        # Use create() rather than get_or_create() because name is no longer unique
        # and get_or_create() would raise MultipleObjectsReturned if duplicates exist.
        game = cast(Game, Game.create(name=s))
        logger.info(
            "Added new game '%s' to database (id: %s)", game.get_name(), game.get_id()
        )
        game.add_history(f"Created during {SOURCE} sync")
        game.save()
    return game


def get_platform_or_create(user: User, incoming: str | None) -> Platform:
    platform, created = Platform.get_or_create(
        abbreviation=platform_abbreviation(user, incoming)
    )
    if created:
        logger.info("Added new platform %s to database", platform.abbreviation)
        platform.add_history(f"Created during {SOURCE} sync")
        platform.save()
    return platform


def store_session(
    discord_user_id: str,
    discord_user_name: str,
    incoming_game: str,
    incoming_platform: str,
    seconds: int,
    ended: datetime.datetime,
    details: str,
) -> str:
    """
    Stores a finished session as an activity. Game and platform are as Discord says,
    `details` is added to the activity's history. Returns what happened to it
    """
    try:
        logger.info(
            "Storing session: %s (%s) played '%s' (%s) for %s seconds",
            discord_user_name,
            discord_user_id,
            incoming_game,
            incoming_platform,
            seconds,
        )
        if seconds < MINIMUM_SESSION_LENGTH:
            logger.info("Skipping too short session...")
            return "skipped, too short"
        if is_blank(game_name(incoming_game)):
            logger.info("Skipping game with a blank name...")
            return "skipped, blank game name"

        user, created = User.from_discord(discord_user_id, discord_user_name)
        if created:
            logger.info(
                "Added new user '%s' (id: %s, discord id: %s) to database",
                user.name,
                user.id,
                user.discord_id,
            )
            user.add_history(f"Created during {SOURCE} sync")
            user.save()

        # maybe sync names
        try:
            user_discord_id = user.get_discord_id()
            if user_discord_id:
                user_info = bot.get_discord_user(user_discord_id)
                if user_info:
                    user.sync_name(user_info.name)
                    user.sync_display_name(user_info.display_name)
        except Exception as e:
            logger.warning(
                "Failed to sync names for user '%s' (id: %s) while storing a session: %s",
                user.name,
                user.id,
                e,
            )

        if not user.has_permission(Permission.DISCORD_TRACKING):
            logger.warning(
                "User '%s' (id: %s) does not have the discord_tracking permission, skipping",
                user.name,
                user.id,
            )
            return "skipped, user doesn't have the discord_tracking permission"

        game = get_game_by_name_or_alias_or_create(game_name(incoming_game))
        platform = get_platform_or_create(user, incoming_platform)

        created_activity, error = operations.add_session(
            user=user,
            game=game,
            # #62: Discord timestamps cant be trusted, so the end is our own clock
            timestamp=ended,
            seconds=seconds,
            platform=platform,
        )
        if created_activity:
            logger.info("Session stored")
            created_activity.add_history(
                f"Activity source: {SOURCE} (incoming game: '{incoming_game}', incoming platform: '{incoming_platform}', duration: {seconds}{details})"
            )
            created_activity.save()
            return f"stored in activity {created_activity.get_id()}"

        logger.error("Error when storing session: %s", error)
        return f"failed: {error}"
    except Exception as e:
        logger.error("Unhandled exception when storing session: %s", e)
        return f"failed: {e}"
