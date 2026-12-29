from pydantic import BaseModel


class IGDB_Cover(BaseModel):
    id: int
    image_id: str


class IGDB_SearchResult(BaseModel):
    id: int
    first_release_date: int | None = None
    name: str
    url: str
    cover: IGDB_Cover | None = None


class IGDB_GameInfo(BaseModel):
    id: int
    name: str
    first_release_date: int | None = None
    url: str
    summary: str | None = None
    cover: IGDB_Cover | None = None
    # IGDB platform IDs (not same as ours)
    platforms: list[int] | None = None
    # IGDB Company IDs
    involved_companies: list[int] | None = None
    similar_games: list[int] = []
    # IGDB theme IDs
    themes: list[int] = []
    expanded_games: list[int] = []
    expansions: list[int] = []
    parent_game: int | None = None
    ports: list[int] = []
    remakes: list[int] = []
    remasters: list[int] = []
    standalone_expansions: list[int] = []
