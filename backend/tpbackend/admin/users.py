import logging
from typing import cast

import discord

from fastapi import APIRouter

from tpbackend import operations
from tpbackend.admin.models import (
    Admin_DiscordHistory,
    Admin_DiscordMember,
    Admin_Permission,
    Admin_PostUser,
    Admin_SetDiscordId,
    Admin_SetPermissions,
    Admin_Token,
    Admin_TokenInfo,
    Admin_User,
    Admin_UserDetails,
)
from tpbackend.api.auth import AdminUser, CurrentToken
from tpbackend.api.params import limit, offset, query_search
from tpbackend.api.responses import bad_request, not_found
from tpbackend.discord.bot import bot, server_member
from tpbackend.globals import DISCORD_ENABLED
from tpbackend.permissions import (
    ALL_PERMISSIONS,
    DESCRIPTIONS,
    USER_SETTINGS,
    Permission,
)
from tpbackend.storage import (
    DiscordHistory,
    LiveActivity_or_none,
    Token,
    User,
    User_or_none,
)
from tpbackend.user.query import UserQuery
from tpbackend.user.tokens import generate_token
from tpbackend.utils2 import clamp, dt_to_ts, dt_to_ts_or_none

logger = logging.getLogger("admin-users")
router = APIRouter()


def __get_user(user_id: int) -> User:
    user = User_or_none(user_id)
    if not user:
        return not_found("User not found")
    return user


@router.get("/permissions", response_model=list[Admin_Permission])
def get_all_permissions() -> list[Admin_Permission]:
    return [
        Admin_Permission(
            name=p, description=DESCRIPTIONS[p], user_setting=p in USER_SETTINGS
        )
        for p in ALL_PERMISSIONS
    ]


@router.get("/users", response_model=list[Admin_User])
def get_users(
    offset=offset(), limit=limit(), search=query_search("users")
) -> list[Admin_User]:
    query = UserQuery.base()
    query = UserQuery.search(query, search=search)
    query = query.order_by(User.last_active.desc(nulls="LAST"), User.id)  # type: ignore
    query = query.offset(max(0, int(offset))).limit(clamp(int(limit), 1, 100))
    return [Admin_User.from_user(u) for u in query]


@router.post("/user", response_model=Admin_UserDetails)
def add_user(data: Admin_PostUser) -> Admin_UserDetails:
    """users without discord, eg for testing"""
    name = data.name.strip()
    if not name:
        return bad_request("Name cannot be empty")
    user = cast(User, User.create(name=name))
    user.add_history("User added")
    user.save()
    return Admin_UserDetails.from_user(user)


@router.get("/user/{user_id}", response_model=Admin_UserDetails)
def get_user(user_id: int) -> Admin_UserDetails:
    return Admin_UserDetails.from_user(__get_user(user_id))


@router.put("/user/{user_id}/permissions", response_model=Admin_UserDetails)
def set_permissions(
    user_id: int, data: Admin_SetPermissions, admin: AdminUser
) -> Admin_UserDetails:
    user = __get_user(user_id)
    for permission in data.permissions:
        if permission not in ALL_PERMISSIONS:
            return bad_request(f"Invalid permission '{permission}'")
    if user.get_id() == admin.get_id() and Permission.ADMIN not in data.permissions:
        return bad_request("You can't remove your own admin permission")

    for permission in list(user.get_permissions()):
        if permission not in data.permissions:
            user.remove_permission(permission)
    for permission in data.permissions:
        user.add_permission(permission)
    user.save()

    live = LiveActivity_or_none(user=user)
    if live and not user.has_permission(Permission.LIVE_PLAYTIME):
        operations.discard_live_activity(user, live)
    return Admin_UserDetails.from_user(user)


def __check_discord_id_format(discord_id: str):
    # isdigit alone also accepts eg "²"
    if not (discord_id.isascii() and discord_id.isdigit()):
        return bad_request("Discord ID must be a number")


def __get_server_member(discord_id: str) -> discord.Member:
    if not bot.is_ready():
        return bad_request("Discord isn't connected yet, try again in a bit")
    member = server_member(discord_id)
    if not member:
        return not_found("No one in the Discord server has that ID")
    return member


@router.get("/discord_member/{discord_id}", response_model=Admin_DiscordMember)
def get_discord_member(discord_id: str) -> Admin_DiscordMember:
    """who has this Discord ID, to check it before setting it on a user"""
    __check_discord_id_format(discord_id)
    if not DISCORD_ENABLED:
        return bad_request("Discord is disabled")
    member = __get_server_member(discord_id)
    return Admin_DiscordMember(
        discord_id=str(member.id),
        name=member.name,
        display_name=member.display_name,
        avatar_url=str(member.display_avatar.url),
        created=dt_to_ts(member.created_at),
        joined=dt_to_ts_or_none(member.joined_at),
    )


@router.put("/user/{user_id}/discord_id", response_model=Admin_UserDetails)
def set_discord_id(user_id: int, data: Admin_SetDiscordId) -> Admin_UserDetails:
    """eg when someone lost their old Discord account"""
    user = __get_user(user_id)
    discord_id = (data.discord_id or "").strip() or None
    if discord_id is not None:
        __check_discord_id_format(discord_id)
    if discord_id == user.get_discord_id():
        return Admin_UserDetails.from_user(user)
    member = None
    if discord_id is not None:
        other = User.get_or_none(User.discord_id == discord_id)  # type: ignore
        if other:
            return bad_request(
                f"User {other.get_id()} '{other.get_name()}' already has that Discord ID"
            )
        # without Discord (e2e, dev without a token) there's nothing to check against
        if DISCORD_ENABLED:
            member = __get_server_member(discord_id)
    user.set_discord_id(discord_id)
    user.save()
    if member:
        user.sync_name(member.name)
    return Admin_UserDetails.from_user(user)


@router.post("/user/{user_id}/token", response_model=Admin_Token)
def create_token(user_id: int, admin: AdminUser) -> Admin_Token:
    """lets an admin use the site as this user, eg a test user"""
    user = __get_user(user_id)
    token = generate_token(user)
    # same as !token, only the hash is stored
    user.add_history(f"Token {token[:4]}...{token[-4:]} generated")
    user.save()
    logger.info("Token generated for user %s by admin %s", user_id, admin.get_name())
    return Admin_Token(token=token)


@router.get("/user/{user_id}/tokens", response_model=list[Admin_TokenInfo])
def get_tokens(user_id: int, current: CurrentToken) -> list[Admin_TokenInfo]:
    user = __get_user(user_id)
    tokens = Token.select().where(Token.user == user).order_by(Token.created.desc())  # type: ignore
    return [
        Admin_TokenInfo(
            id=t.get_id(),
            created=dt_to_ts(t.get_created()),
            current=t.get_id() == current.get_id(),
        )
        for t in tokens
    ]


@router.delete("/user/{user_id}/tokens/{token_id}")
def revoke_token(user_id: int, token_id: int):
    user = __get_user(user_id)
    token = Token.get_or_none((Token.id == token_id) & (Token.user == user))  # type: ignore
    if not token:
        return not_found("Token not found")
    token.delete_instance()
    user.add_history(f"Token {token_id} revoked")
    user.save()
    return "Revoked"


@router.delete("/user/{user_id}/tokens")
def revoke_all_tokens(user_id: int):
    """same as !revoke_tokens"""
    user = __get_user(user_id)
    count = Token.delete().where(Token.user == user).execute()  # type: ignore
    user.add_history(f"Revoked {count} tokens")
    user.save()
    return f"Revoked {count} tokens"


@router.delete("/user/{user_id}")
def delete_user(user_id: int, admin: AdminUser):
    user = __get_user(user_id)
    if user.get_id() == admin.get_id():
        return bad_request("You can't delete yourself")
    # activities, live activities, tokens and history are deleted by cascade
    user.delete_instance()
    logger.info(
        "User %s '%s' deleted by admin %s",
        user_id,
        user.get_name(),
        admin.get_name(),
    )
    return "Deleted"


@router.get(
    "/user/{user_id}/discord_history", response_model=list[Admin_DiscordHistory]
)
def get_discord_history(
    user_id: int, offset=offset(), limit=limit()
) -> list[Admin_DiscordHistory]:
    user = __get_user(user_id)
    if not user.get_discord_id():
        return []
    query = (
        DiscordHistory.select()
        .where(DiscordHistory.user == user.get_discord_id())  # type: ignore
        .order_by(DiscordHistory.timestamp.desc())  # type: ignore
        .offset(max(0, int(offset)))
        .limit(clamp(int(limit), 1, 100))
    )
    return [
        Admin_DiscordHistory.from_discord_history(cast(DiscordHistory, e))
        for e in query
    ]
