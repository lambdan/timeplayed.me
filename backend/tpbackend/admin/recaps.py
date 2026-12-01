from fastapi import APIRouter

from tpbackend.api.responses import bad_request, not_found
from tpbackend.recap.models import API_Recap
from tpbackend.storage import Recap
from tpbackend.utils2 import now

router = APIRouter()


@router.post("/recap/{year}", response_model=API_Recap)
def release_recap(year: int) -> API_Recap:
    """releases the year's recap. Releasing it again keeps when it was first released"""
    if year > now().year:
        return bad_request("That year hasn't happened yet")
    recap, _ = Recap.get_or_create(year=year)
    return API_Recap.from_recap(recap)


@router.delete("/recap/{year}")
def unrelease_recap(year: int):
    if not Recap.delete().where(Recap.year == year).execute():
        return not_found("Recap isn't released")
    return "Recap unreleased"
