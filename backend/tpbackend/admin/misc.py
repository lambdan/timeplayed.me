from fastapi import APIRouter

from tpbackend.admin.games import count_games_to_review
from tpbackend.admin.models import Admin_ReviewCounts
from tpbackend.storage import Game, Platform, User

router = APIRouter()


@router.get("/review", response_model=Admin_ReviewCounts)
def get_review_counts() -> Admin_ReviewCounts:
    return Admin_ReviewCounts(games=count_games_to_review())


@router.post("/refresh_search")
def refresh_search():
    # saving rebuilds the search column
    for model in (Game, User, Platform):
        for row in model.select():
            row.save()
    return "Done"
