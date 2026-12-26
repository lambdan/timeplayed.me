"""The admins' own Discord channel, the only one the bot ever posts in"""

import asyncio
import logging

import discord

from tpbackend.discord.bot import bot
from tpbackend.globals import DISCORD_ADMIN_CHANNEL, timeplayed_url
from tpbackend.storage import Activity, Game, Platform, User

logger = logging.getLogger("admin-channel")


async def post(channel: discord.TextChannel, text: str):
    try:
        # a game named @everyone shouldn't ping anyone
        await channel.send(text, allowed_mentions=discord.AllowedMentions.none())
    except discord.HTTPException as e:
        logger.warning("Could not post in the admin channel: %s", e)


def tell_admins(text: str):
    """doesn't wait for it to be posted. Does nothing without a channel, or without Discord"""
    if not DISCORD_ADMIN_CHANNEL:
        return
    channel = bot.get_channel(DISCORD_ADMIN_CHANNEL)
    if not isinstance(channel, discord.TextChannel):
        logger.warning("Can't find the admin channel %s", DISCORD_ADMIN_CHANNEL)
        return
    # works from any thread, sync routes aren't on the bot's
    asyncio.run_coroutine_threadsafe(post(channel, text), bot.loop)


def announce_created(created: User | Game | Platform):
    kind = type(created).__name__.lower()
    # new platforms only have an abbreviation
    name = created.get_name()
    if isinstance(created, Platform):
        name = created.get_abbreviation()
    link = f"{timeplayed_url()}/admin?tab={kind}s&id={created.get_id()}"
    # <> so Discord doesn't add a preview
    tell_admins(f"New {kind} created: {name} <{link}>")


def announce_long(activity: Activity):
    hours = activity.get_seconds() / 3600
    game = activity.get_game().get_name()
    user = activity.get_user().get_name()
    link = f"{timeplayed_url()}/admin?tab=activities&id={activity.get_id()}"
    tell_admins(f"Long activity: {hours:.1f} hours of {game} by {user} <{link}>")
