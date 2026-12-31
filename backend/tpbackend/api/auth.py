from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from tpbackend.storage import Token, User
from tpbackend.api.responses import forbidden, unauthorized
from tpbackend.history_actor import set_history_actor
from tpbackend.permissions import Permission
from tpbackend.user.tokens import lookup_token, lookup_user
import logging

from typing import Annotated

logger = logging.getLogger("api-authenticate")

security = HTTPBearer()


def authenticate(credentials: HTTPAuthorizationCredentials = Depends(security)) -> User:
    token = credentials.credentials
    user = lookup_user(token)
    if user:
        # changes made in this request are theirs
        set_history_actor(user)
        user.mark_active()
        return user
    return unauthorized()


AuthenticatedUser = Annotated[User, Depends(authenticate)]

optional_security = HTTPBearer(auto_error=False)


def authenticate_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_security),
) -> User | None:
    """for routes that work without logging in, but show more to some users"""
    if not credentials:
        return None
    user = lookup_user(credentials.credentials)
    if user:
        user.mark_active()
    return user


OptionalUser = Annotated[User | None, Depends(authenticate_optional)]


def current_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> Token:
    """the token the request was made with"""
    token = lookup_token(credentials.credentials)
    if token:
        return token
    return unauthorized()


CurrentToken = Annotated[Token, Depends(current_token)]


def authenticate_admin(user: AuthenticatedUser) -> User:
    if user.has_permission(Permission.ADMIN):
        return user
    return forbidden("Admin permission required")


AdminUser = Annotated[User, Depends(authenticate_admin)]


def authenticate_add_playtime(user: AuthenticatedUser) -> User:
    if user.has_permission(Permission.ADD_PLAYTIME):
        return user
    return forbidden("Add playtime permission required")


AddPlaytimeUser = Annotated[User, Depends(authenticate_add_playtime)]


def authenticate_live_playtime(user: AuthenticatedUser) -> User:
    if user.has_permission(Permission.LIVE_PLAYTIME):
        return user
    return forbidden("Live playtime permission required")


LivePlaytimeUser = Annotated[User, Depends(authenticate_live_playtime)]
