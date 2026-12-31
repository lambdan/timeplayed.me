from typing import Literal

from pydantic import BaseModel, Field

from tpbackend.common.models import BaseTotals
from tpbackend.utils2 import dt_to_ts


class API_Activity(BaseModel):
    id: int
    started: int = Field(
        description="Timestamp of when the activity started in milliseconds since epoch"
    )
    ended: int = Field(
        description="Timestamp of when the activity ended in milliseconds since epoch"
    )
    timestamp: int = Field(
        description="Same as ended, kept for backwards compatibility", deprecated=True
    )
    seconds: int
    user_id: int
    game_id: int
    platform_id: int
    hidden: bool = Field(
        description="Not counted anywhere, only its user can see it. For things that aren't "
        "games (like overlays), and activity that looks wrong"
    )
    created: int
    updated: int

    @classmethod
    def from_activity(cls, activity):
        # from tpbackend.storage import Activity
        # activity = cast(Activity, activity)
        return cls(
            id=activity.get_id(),
            timestamp=activity.get_timestamp(),
            ended=dt_to_ts(activity.get_ended()),
            started=dt_to_ts(activity.get_started()),
            seconds=activity.get_seconds(),
            user_id=activity.get_user().get_id(),
            game_id=activity.get_game().get_id(),
            platform_id=activity.get_platform().get_id(),
            hidden=activity.get_hidden(),
            created=dt_to_ts(activity.get_created()),
            updated=dt_to_ts(activity.get_updated()),
        )


class API_LiveActivity(BaseModel):
    id: int
    started: int = Field(
        description="Timestamp of when the activity started in milliseconds since epoch"
    )
    user_id: int
    game_id: int
    platform_id: int

    @classmethod
    def from_live_activity(cls, live_activity):
        # import tpbackend.storage as storage
        # live_activity = cast(storage.LiveActivity, live_activity)
        return cls(
            id=live_activity.get_id(),
            started=live_activity.get_started_timestamp(),
            user_id=live_activity.get_user().get_id(),
            game_id=live_activity.get_game().get_id(),
            platform_id=live_activity.get_platform().get_id(),
        )


class API_Playing(BaseModel):
    """
    How many are playing something right now, tracked manually or by Discord
    """

    players: int


class API_DiscordPlaying(BaseModel):
    """
    A game your Discord presence is tracking right now, named as Discord says
    """

    game_name: str
    platform: str
    game_id: int | None = Field(
        description="The game it will be stored as, null if it's not here yet"
    )
    platform_id: int | None = Field(
        description="The platform it will be stored on, null if it's not here yet"
    )
    started: int = Field(
        description="Timestamp of when they started in milliseconds since epoch"
    )


class API_UserPlaying(BaseModel):
    """
    A game a user is playing right now, tracked manually or by Discord
    """

    game_id: int | None = Field(
        description="null if it's not here yet, it's created when the session is stored"
    )
    game_name: str | None = Field(
        description="Discord's name for the game, only if it's not here yet"
    )
    platform_id: int | None = Field(
        description="The platform it will be stored on, null if it's not here yet"
    )
    started: int = Field(
        description="Timestamp of when they started in milliseconds since epoch"
    )


class Total(BaseTotals):
    user_count: int
    platform_count: int
    game_count: int


class API_PostActivity(BaseModel):
    seconds: int = Field(
        description="Length of the activity in seconds. It ends now",
        gt=0,
    )
    game_id: int | None = Field(
        description="Timeplayed ID of the game being played, can be null if igdb or steam id is provided",
        default=None,
    )
    igdb_id: int | None = Field(
        description="IGDB ID of the game being played, can be null if game or steam id is provided",
        default=None,
    )
    steam_id: int | None = Field(
        description="Steam App ID of the game being played, can be null if game or igdb id is provided",
        default=None,
    )
    platform_id: int = Field(description="ID of platform that was played on")


class API_PatchActivity(BaseModel):
    """only fields that are sent are changed"""

    game_id: int | None = Field(
        default=None, description="ID of the game that was played"
    )
    platform_id: int | None = Field(
        default=None, description="ID of the platform it was played on"
    )
    seconds: int | None = Field(
        default=None,
        description="New length in seconds, can only be shorter than it is now",
    )
    cut: Literal["start", "end"] | None = Field(
        default=None,
        description="Where the time is removed when seconds is sent: "
        "end (default) makes it end earlier, start makes it start later",
    )


class API_PostLiveActivity(BaseModel):
    game_id: int | None = Field(
        description="ID of the game being played, can be null if igdb_id is provided",
        default=None,
    )
    igdb_id: int | None = Field(
        description="IGDB ID of the game being played, can be null if game_id is provided",
        default=None,
    )
    platform_id: int = Field(description="ID of platform that was played on")
