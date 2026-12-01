from pydantic import BaseModel, Field

from tpbackend.storage import Recap
from tpbackend.utils2 import dt_to_ts


class API_Recap(BaseModel):
    year: int
    released: int = Field(description="When the recap was released (timestamp)")

    @classmethod
    def from_recap(cls, recap: Recap) -> "API_Recap":
        return cls(year=recap.get_year(), released=dt_to_ts(recap.get_released()))
