from typing import Literal
from pydantic import BaseModel, Field
from tpbackend.activity.playing import is_playing
from tpbackend.activity.visibility import visible_children_ids
from tpbackend.storage import Game, User
from tpbackend.utils2 import dt_to_ts, now
from tpbackend.common.models import BaseTotals
from tpbackend.files.images import public_url

PENDING_GAME_NAME = "<pending game>"


def public_name(game: Game, viewer: User | None) -> str:
    """
    An unapproved game's name could be anything, so only those who have played it (or are
    playing it) see it
    """
    if game.get_approved():
        return game.get_name()
    if viewer and (
        game.user_has_played(viewer, include_hidden=True)
        or is_playing(viewer, game, now())
    ):
        return game.get_name()
    return PENDING_GAME_NAME


class GameStats(BaseTotals):
    user_count: int
    platform_count: int


class API_Game(BaseModel):
    id: int
    name: str
    igdb_id: int | None
    igdb_url: str | None = Field(description="The game's page on IGDB")
    steam_id: int | None
    cover_disabled: bool
    nsfw: bool = Field(
        description="This game or a parent is NSFW, only those who have played it see it"
    )
    approved: bool = Field(
        description="Looked at by an admin. Games added from Discord aren't until then, "
        "name is <pending game> except for those who have played it"
    )
    release_year: int | None
    created: int
    updated: int
    children_ids: list[int]
    parent_id: int | None

    @classmethod
    def from_game(cls, game, viewer: User | None):
        return cls(
            id=game.id,
            name=public_name(game, viewer),
            igdb_id=game.igdb_id,
            igdb_url=game.get_igdb_url(),
            steam_id=game.steam_id,
            cover_disabled=game.get_cover_disabled(),
            nsfw=game.get_nsfw(),
            approved=game.get_approved(),
            release_year=game.release_year,
            created=dt_to_ts(game.created),
            updated=dt_to_ts(game.updated),
            children_ids=visible_children_ids(game, viewer),
            parent_id=game.parent_id,
        )


class API_GameWithStats(API_Game):
    stats: GameStats

    @classmethod
    def from_game(cls, game, viewer: User | None):
        return cls(
            id=game.id,
            name=public_name(game, viewer),
            igdb_id=game.igdb_id,
            igdb_url=game.get_igdb_url(),
            steam_id=game.steam_id,
            cover_disabled=game.get_cover_disabled(),
            nsfw=game.get_nsfw(),
            approved=game.get_approved(),
            release_year=game.release_year,
            created=dt_to_ts(game.created),
            updated=dt_to_ts(game.updated),
            children_ids=visible_children_ids(game, viewer),
            parent_id=game.parent_id,
            stats=GameStats(
                seconds=game.total_seconds,
                activity_count=game.activity_count,
                user_count=game.user_count,
                platform_count=game.platform_count,
                last_activity=(
                    dt_to_ts(game.last_activity) if game.last_activity else None
                ),
                first_activity=(
                    dt_to_ts(game.first_activity) if game.first_activity else None
                ),
            ),
        )


CoverVersion = Literal["original", "display", "thumbnail", "preview"]


class API_CoverImage(BaseModel):
    url: str = Field(
        description="The file, it never changes so it can be cached for good"
    )
    content_type: str
    width: int
    height: int

    @classmethod
    def from_image(cls, image):
        return cls(
            url=public_url(image),
            content_type=image.get_content_type(),
            width=image.get_width(),
            height=image.get_height(),
        )


class API_GameCover(BaseModel):
    """
    what's available of the cover. Each version is also at /game/{game_id}/cover/{version}
    """

    source: Literal["Uploaded", "IGDB", "Disabled", "None"] = Field(
        description="Disabled: turned off for this game. None: no cover found"
    )
    credits: str | None = None
    versions: dict[CoverVersion, API_CoverImage] = Field(
        default={},
        description="original: as uploaded or downloaded. display: what the game page shows. "
        "thumbnail: for small covers in lists. preview: a few pixels, to show blurred. "
        "Empty if there's no cover",
    )
