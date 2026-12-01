from fastapi import APIRouter

from tpbackend.recap.models import API_Recap
from tpbackend.storage import Recap

router = APIRouter()


# only for our own frontend, not part of the public API
@router.get("/recap", response_model=list[API_Recap], include_in_schema=False)
def get_recaps() -> list[API_Recap]:
    """the years whose recap is out, newest first"""
    recaps = Recap.select().order_by(Recap.year.desc())
    return [API_Recap.from_recap(r) for r in recaps]
