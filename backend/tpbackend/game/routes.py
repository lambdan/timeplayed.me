from tpbackend.storage import User
from tpbackend.user.utils import check_user_filter, require_login
from fastapi.responses import RedirectResponse
from tpbackend.activity.query import ActivityQuery
from tpbackend.game.models import API_GameWithStats
from tpbackend.game.query import GameStatsQuery
from tpbackend.igdb.controller import get_or_create_game
from tpbackend.igdb.controller import enabled as igdb_enabled
from tpbackend.igdb.controller import search_game as igdb_search_game
from tpbackend.igdb.models import IGDB_SearchResult
from tpbackend.api.auth import AuthenticatedUser, ManualActivityUser, OptionalUser
from tpbackend.utils2 import clamp, parse_csv, validateTS
from tpbackend.game.query import GameQuery
from tpbackend.game.models import (
    API_CoverImage,
    API_Game,
    API_GameCover,
    CoverVersion,
)
from tpbackend.game.cover import find_public_cover
from tpbackend.files.images import public_url
from tpbackend.game.select import GameSelect
from tpbackend.api.responses import bad_request, not_found, service_unavailable
import logging
from fastapi import APIRouter, Query
from tpbackend.api.params import (
    OptionalId,
    AscDescOrder,
    offset,
    limit,
    path_csv,
    path_id,
    query_id,
    query_ts,
    sorts,
    query_search,
    query_include_children,
    query_platform_include_children,
)

logger = logging.getLogger("games-routes")
router = APIRouter()


def __get_games_stats(
    viewer: User | None,
    gids: list[int] | None = None,
    before: int | None = None,
    after: int | None = None,
    user_id: int | None = None,
    platform_id: int | None = None,
    include_child_platforms=False,
    sort="id",
    order="asc",
    offset: int | None = None,
    limit: int | None = None,
    search="",
    include_children=False,
    only_top_level=False,
) -> list[API_GameWithStats]:
    before, after = validateTS(before), validateTS(after)

    if user_id:
        require_login(viewer)
    # 404 for private users, but to themselves. Then their activity is what's asked for
    check_user_filter(user_id, viewer)
    query = GameStatsQuery.base(
        viewer=viewer,
        one_user=bool(user_id),
        after=after,
        before=before,
        include_children=include_children,
    )

    if only_top_level:
        query = GameStatsQuery.top_level(query)

    if gids and len(gids) > 0:
        if len(gids) > 100:
            return bad_request("Cannot request more than 100 games at once")
        query = GameStatsQuery.apply_ids(query, gids)

    if user_id:
        query = ActivityQuery.user(query, user_id)

    if platform_id:
        query = ActivityQuery.platform(query, platform_id, include_child_platforms)

    if search:
        query = GameQuery.search(query, search)

    query = GameStatsQuery.apply_sort(query, sort, order)

    if offset:
        query = query.offset(max(0, int(offset)))

    if limit:
        query = query.limit(clamp(limit, 1, 100))

    return [API_GameWithStats.from_game(game, viewer) for game in query]


@router.get(
    "/game-stats/{game_id}",
    tags=["games", "stats"],
    response_model=API_GameWithStats,
)
def get_single_game_stats(
    viewer: OptionalUser,
    game_id: int = path_id("game"),
    before=query_ts("before"),
    after=query_ts("after"),
    user: OptionalId = query_id("user"),
    platform: OptionalId = query_id("platform"),
    include_child_platforms: bool = query_platform_include_children(),
    include_children: bool = query_include_children(),
) -> API_GameWithStats:
    x = __get_games_stats(
        gids=[game_id],
        before=before,
        after=after,
        user_id=user,
        viewer=viewer,
        platform_id=platform,
        include_child_platforms=include_child_platforms,
        include_children=include_children,
    )
    if len(x) == 0:
        return not_found("Game not found")
    return x[0]


@router.get(
    "/games-stats/{game_ids}",
    response_model=list[API_GameWithStats],
    tags=["games", "stats"],
)
def get_many_games_stats(
    viewer: OptionalUser,
    game_ids=path_csv("game ids"),
    before=query_ts("before"),
    after=query_ts("after"),
    user: OptionalId = query_id("user"),
    platform: OptionalId = query_id("platform"),
    include_child_platforms: bool = query_platform_include_children(),
    sort=sorts(list(GameStatsQuery.SORTS.keys()), default="id"),
    order: AscDescOrder = "asc",
    include_children: bool = query_include_children(),
) -> list[API_GameWithStats]:
    gids = parse_csv(game_ids)
    return __get_games_stats(
        gids=gids,
        before=before,
        after=after,
        user_id=user,
        viewer=viewer,
        platform_id=platform,
        include_child_platforms=include_child_platforms,
        sort=sort,
        order=order,
        include_children=include_children,
    )


@router.get(
    "/games-stats",
    tags=["games", "stats"],
    response_model=list[API_GameWithStats],
)
def get_games_stats(
    viewer: OptionalUser,
    offset=offset(),
    limit=limit(),
    user: OptionalId = query_id("user"),
    platform: OptionalId = query_id("platform"),
    include_child_platforms: bool = query_platform_include_children(),
    before=query_ts("before"),
    after=query_ts("after"),
    sort=sorts(list(GameStatsQuery.SORTS.keys()), default="playtime"),
    order: AscDescOrder = "desc",
    search=query_search("games"),
    include_children: bool = query_include_children(
        "Include the playtime of child games (at any depth) in their parent. "
        "Children are then not listed separately, only games without a parent are."
    ),
) -> list[API_GameWithStats]:
    limit = clamp(int(limit), 1, 100)
    offset = max(0, int(offset))

    return __get_games_stats(
        before=before,
        after=after,
        user_id=user,
        viewer=viewer,
        platform_id=platform,
        include_child_platforms=include_child_platforms,
        sort=sort,
        order=order,
        offset=offset,
        limit=limit,
        search=search,
        include_children=include_children,
        # children are counted in their parent
        only_top_level=include_children,
    )


################################################
############# plain game (no stats) ############
################################################


def __get_games(
    viewer: User | None,
    ids: list[int] | None = None,
    sort="id",
    order="asc",
    offset: int | None = None,
    limit: int | None = None,
    search=None,
) -> list[API_Game]:
    query = GameQuery.base()
    if ids and len(ids) > 0:
        query = GameQuery.apply_ids(query=query, game_ids=ids)

    # logged in users can get any game by its id, manual tracking needs the ones they
    # haven't played yet
    if not (ids and viewer):
        query = GameQuery.visible_to(query, viewer)

    if search:
        query = GameQuery.search(query=query, search=search)

    query = GameQuery.apply_sort(query=query, sort=sort, order=order)

    if offset:
        query = query.offset(max(0, int(offset)))
    if limit:
        query = query.limit(clamp(limit, 1, 100))
    return [API_Game.from_game(g, viewer) for g in query]


@router.get(
    "/game/{game_id}",
    tags=["games"],
    response_model=API_Game,
)
def get_single_game(viewer: OptionalUser, game_id: int = path_id("game")) -> API_Game:
    """
    Hidden games are only found by users who have played them, NSFW ones by everyone
    logged in
    """
    x = __get_games(viewer, ids=[game_id])
    if len(x) > 0:
        return x[0]
    game = GameSelect.by_id(game_id)
    if game and viewer and game.user_has_played(viewer, include_hidden=True):
        # most were never approved, but what they played is no secret to them
        return API_Game.from_game(game, viewer).model_copy(
            update={"name": game.get_name()}
        )
    return not_found("Game not found")


@router.get(
    "/game/{game_id}/cover",
    tags=["games"],
    response_model=API_GameCover,
    description="What's available of a game's cover art (uploaded by an admin, or from IGDB): "
    "its versions, and where it's from. None for games an admin hasn't approved yet. "
    "NSFW games are only found when logged in",
)
def get_game_cover(
    viewer: OptionalUser, game_id: int = path_id("game")
) -> API_GameCover:
    game = GameSelect.by_id(game_id)
    if not game or (game.get_nsfw() and not viewer):
        return not_found("Game not found")
    cover = find_public_cover(game)
    return API_GameCover(
        source=cover.source,
        credits=cover.credits,
        versions={
            name: API_CoverImage.from_image(image)
            for name, image in cover.versions.items()
        },
    )


@router.get(
    "/game/{game_id}/cover/{version}",
    tags=["games"],
    response_class=RedirectResponse,
    status_code=302,
    description="Redirects to that version of the cover (see /game/{game_id}/cover). "
    "404 if the game has no cover (or it's disabled). "
    "NSFW games are only found when logged in",
)
def get_game_cover_image(
    viewer: OptionalUser,
    version: CoverVersion,
    game_id: int = path_id("game"),
):
    game = GameSelect.by_id(game_id)
    if not game or (game.get_nsfw() and not viewer):
        return not_found("Game not found")
    image = find_public_cover(game).versions.get(version)
    if not image:
        return not_found("Game has no cover")
    # short, so a new cover shows up soon. The file itself is cached for good
    return RedirectResponse(
        public_url(image),
        status_code=302,
        headers={"Cache-Control": "public, max-age=300"},
    )


@router.get(
    "/game_igdb/{igdb_id}",
    tags=["games", "IGDB"],
    response_model=API_Game,
    description="Get a game by its IGDB ID. If the game is not in the database, it will be created from IGDB data. Needs a login",
)
def get_single_game_by_igdb_id(
    viewer: AuthenticatedUser, igdb_id: int = path_id("IGDB game")
) -> API_Game:
    x = get_or_create_game(igdb_id, "Created by IGDB ID lookup")
    if x:
        return API_Game.from_game(x, viewer)
    if not igdb_enabled():
        return service_unavailable("Game not in database, and IGDB is not enabled")
    return not_found("Game not found (probably not in IGDB)")


@router.get(
    "/igdb/search",
    tags=["games", "IGDB"],
    response_model=list[IGDB_SearchResult],
    description="Search IGDB for games by name, for adding one that isn't here yet "
    "with /game_igdb/{igdb_id}. A number is also looked up as an IGDB ID, that game "
    "comes first. Needs the manual_activity permission",
)
def search_igdb(user: ManualActivityUser, q: str = Query()) -> list[IGDB_SearchResult]:
    if not igdb_enabled():
        return service_unavailable("IGDB is not enabled")
    return igdb_search_game(q)


@router.get(
    "/games/{game_ids}",
    tags=["games"],
    response_model=list[API_Game],
)
def get_many_games(
    viewer: OptionalUser,
    game_ids=path_csv("game ids"),
    sort=sorts(list(GameQuery.SORTS.keys()), default="id"),
    order: AscDescOrder = "asc",
) -> list[API_Game]:
    gids = parse_csv(game_ids)
    if len(gids) > 100:
        return bad_request("Cannot request more than 100 games at once")
    return __get_games(
        viewer,
        ids=gids,
        sort=sort,
        order=order,
    )


@router.get(
    "/games",
    tags=["games"],
    response_model=list[API_Game],
)
def get_games(
    viewer: OptionalUser,
    offset=offset(),
    limit=limit(),
    sort=sorts(list(GameQuery.SORTS.keys()), default="id"),
    order: AscDescOrder = "asc",
    search=query_search("games"),
) -> list[API_Game]:
    limit = clamp(int(limit), 1, 100)
    offset = max(0, int(offset))

    return __get_games(
        viewer,
        sort=sort,
        order=order,
        offset=offset,
        limit=limit,
        search=search,
    )
