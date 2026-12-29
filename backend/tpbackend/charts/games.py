import datetime

from tpbackend.charts.models import TrendingGame
from tpbackend.game.models import API_GameWithStats
from tpbackend.game.query import GameStatsQuery
from tpbackend.storage import User
from tpbackend.utils2 import dt_to_ts, now

# one player starting a game is not a trend
MIN_TRENDING_PLAYERS = 2


def _games(viewer: User | None, after: int | None = None, before: int | None = None):
    """everyone's games with stats, children counted in their parent"""
    query = GameStatsQuery.base(
        viewer, after=after, before=before, include_children=True
    )
    return GameStatsQuery.top_level(query)


def trending_games(viewer: User | None, days: int, limit: int) -> list[TrendingGame]:
    """
    the games with the biggest rise in players the last days, compared to as many days
    before them
    """
    period = datetime.timedelta(days=days)
    start = now() - period
    after = dt_to_ts(start)

    previous = {
        game.id: game.user_count
        for game in _games(viewer, after=dt_to_ts(start - period), before=after)
    }

    def rise(game) -> int:
        return game.user_count - previous.get(game.id, 0)

    games = [
        game
        for game in _games(viewer, after=after)
        if game.user_count >= MIN_TRENDING_PLAYERS and rise(game) > 0
    ]
    games.sort(key=lambda game: (rise(game), game.total_seconds), reverse=True)
    return [
        TrendingGame(
            **API_GameWithStats.from_game(game, viewer).model_dump(),
            previous_user_count=previous.get(game.id, 0),
        )
        for game in games[:limit]
    ]
