import asyncio
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from discord.errors import Forbidden

from tpbackend.discord import admin_channel
from tpbackend.discord.admin_channel import tell_admins


@pytest.fixture
def channel(monkeypatch):
    channel = MagicMock(spec=discord.TextChannel)
    channel.send = AsyncMock()
    monkeypatch.setattr(admin_channel, "bot", MagicMock())
    monkeypatch.setattr(admin_channel, "DISCORD_ADMIN_CHANNEL", 123)
    admin_channel.bot.get_channel = {123: channel}.get
    return channel


def tell(text: str):
    async def _tell():
        admin_channel.bot.loop = asyncio.get_running_loop()
        tell_admins(text)
        await asyncio.sleep(0.01)

    asyncio.run(_tell())


def test_posts_without_pinging_anyone(channel):
    tell("@everyone")
    channel.send.assert_awaited_once()
    assert channel.send.await_args.args == ("@everyone",)
    mentions = channel.send.await_args.kwargs["allowed_mentions"]
    assert not (mentions.everyone or mentions.users or mentions.roles)


def test_off_without_a_channel(channel, monkeypatch):
    monkeypatch.setattr(admin_channel, "DISCORD_ADMIN_CHANNEL", 0)
    tell("hello")
    channel.send.assert_not_called()


def test_unknown_channel(channel, monkeypatch):
    monkeypatch.setattr(admin_channel, "DISCORD_ADMIN_CHANNEL", 456)
    tell("hello")
    channel.send.assert_not_called()


def test_not_allowed_to_post(channel):
    channel.send.side_effect = Forbidden(MagicMock(status=403, reason="no"), "no")
    tell("hello")
    channel.send.assert_awaited_once()
