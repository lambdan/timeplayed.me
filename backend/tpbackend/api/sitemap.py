import datetime
from xml.sax.saxutils import escape

from fastapi import APIRouter, Response
from peewee import fn

from tpbackend.api.responses import not_found
from tpbackend.cache import cache_get, cache_set
from tpbackend.game.utils import game_url
from tpbackend.globals import FALLBACK_URL, timeplayed_url
from tpbackend.platform.utils import platform_url
from tpbackend.storage import Activity, Game
from tpbackend.user.query import not_private_activity
from tpbackend.user.utils import user_url

sitemap_router = APIRouter()

SITEMAP_CACHE_KEY = "sitemap"

STATIC_PATHS = [
    "/",
    "/games",
    "/users",
    "/platforms",
    "/stats",
    "/browse",
    "/help",
    "/privacy",
]


def __last_activity_per(field) -> dict[int, datetime.datetime]:
    """
    Latest visible activity timestamp per id of field (Activity.game/user/platform)
    """
    query = (
        Activity.select(field, fn.MAX(Activity.timestamp).alias("last"))
        .where(Activity.hidden == False)  # noqa: E712
        # private users' activity, and so their pages, are only for themselves
        .where(not_private_activity())
        .group_by(field)
        .tuples()
    )
    return {id: last for id, last in query}


def __excluded_game_ids() -> set[int]:
    """
    Ids of hidden, nsfw and unapproved games. Same as Game.get_hidden(), Game.get_nsfw()
    and Game.get_approved(), but with one query instead of one per parent: hidden or nsfw
    anywhere up the parents excludes, approved anywhere up the parents approves
    """
    games = {
        id: (hidden or nsfw, approved, parent_id)
        for id, hidden, nsfw, approved, parent_id in Game.select(
            Game.id, Game.hidden, Game.nsfw, Game.approved, Game.parent
        ).tuples()
    }
    excluded_ids = set()
    for game_id in games:
        current = game_id
        seen = set()
        excluded = False
        approved = False
        while current is not None and current not in seen:
            seen.add(current)
            hidden_or_nsfw, own_approved, parent_id = games[current]
            excluded = excluded or hidden_or_nsfw
            approved = approved or own_approved
            current = parent_id
        if excluded or not approved:
            excluded_ids.add(game_id)
    return excluded_ids


def __url_entry(url: str, lastmod: datetime.datetime | None = None) -> str:
    entry = f"<url><loc>{escape(url)}</loc>"
    if lastmod:
        entry += f"<lastmod>{lastmod.date().isoformat()}</lastmod>"
    return entry + "</url>"


@sitemap_router.get("/sitemap.xml", response_class=Response, include_in_schema=False)
def sitemap() -> Response:
    """
    Sitemap for search engines, with every game, user and platform that has playtime
    """
    # Sitemap urls have to be absolute
    base_url = timeplayed_url()
    if base_url == FALLBACK_URL:
        not_found("Sitemap needs TIMEPLAYED_URL to be set")

    cached = cache_get(SITEMAP_CACHE_KEY)
    if cached:
        return Response(content=cached, media_type="application/xml")

    entries = [__url_entry(f"{base_url}{path}") for path in STATIC_PATHS]

    excluded_game_ids = __excluded_game_ids()
    for game_id, last in sorted(__last_activity_per(Activity.game).items()):
        if game_id not in excluded_game_ids:
            entries.append(__url_entry(game_url(game_id), last))

    for user_id, last in sorted(__last_activity_per(Activity.user).items()):
        entries.append(__url_entry(user_url(user_id), last))

    for platform_id, last in sorted(__last_activity_per(Activity.platform).items()):
        entries.append(__url_entry(platform_url(platform_id), last))

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )
    cache_set(SITEMAP_CACHE_KEY, xml, ex=3600)
    return Response(content=xml, media_type="application/xml")
