from pydantic import BaseModel

from tpbackend.game.models import API_GameWithStats


class Data(BaseModel):
    label: str
    data: list[int]


class PlaytimeChart(BaseModel):
    labels: list[str]
    datasets: list[Data]


class TrendingGame(API_GameWithStats):
    # players in the period before, stats is for the latest one
    previous_user_count: int
