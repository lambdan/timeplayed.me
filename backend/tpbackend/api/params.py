from fastapi import Query, Path
from pydantic import BeforeValidator, Field
from typing import Annotated, TypeAlias, Literal

AscDescOrder: TypeAlias = Literal["asc", "desc"]


def offset(default: int = 0):
    return Query(
        default=default,
        json_schema_extra={"type": "integer", "minimum": 0},
    )


def limit(default: int = 100, maximum: int = 100):
    return Query(
        default=default,
        json_schema_extra={"type": "integer", "minimum": 1, "maximum": maximum},
    )


def sorts(allowed: list[str], default: str | None = None):
    if not default:
        default = allowed[0]
    return Query(
        default=default,
        description="Sort by",
        json_schema_extra={"type": "string", "enum": allowed},
    )


########### QUERY #############


def query_csv(name: str, default=None):
    return Query(
        default=default,
        description=f"Comma-separated list of {name} to filter by",
        json_schema_extra={"type": "string"},
    )


def _empty_to_none(value):
    return None if value == "" else value


# an empty one (?user=) is the same as leaving it out. The validator is on the None, as
# FastAPI ignores one around the whole type
OptionalId: TypeAlias = (
    Annotated[int, Field(ge=1)] | Annotated[None, BeforeValidator(_empty_to_none)]
)


def query_id(name: str, default=None):
    """for OptionalId parameters"""
    return Query(
        default=default,
        description=f"ID of the {name} to filter by",
    )


def query_ts(name: Literal["before", "after"]):
    return Query(
        default=None,
        description=f"Timestamp (in milliseconds). Only include activities {name} this timestamp.",
        json_schema_extra={"type": "integer", "format": "timestamp-millis"},
    )


def query_include_children(
    description="Include the playtime of child games (at any depth) in their parent.",
) -> bool:
    return Query(default=False, description=description)


def query_game_include_children() -> bool:
    return query_include_children(
        "When filtering by game, also include its child games (at any depth)."
    )


def query_include_child_platforms(
    description="Include the playtime of child platforms (at any depth) in their parent.",
) -> bool:
    return Query(default=False, description=description)


def query_platform_include_children() -> bool:
    return query_include_child_platforms(
        "When filtering by platform, also include its child platforms (at any depth)."
    )


def query_search(name: str):
    return Query(
        default=None,
        description=f"Search term to filter {name} by",
        json_schema_extra={"type": "string"},
    )


################## PATH ###################


def path_id(name: str):
    """for int parameters, the type is what makes invalid ones a 422"""
    return Path(description=f"ID of the {name} to filter by")


def path_csv(name: str):
    return Path(
        description=f"Comma-separated list of {name} to filter by",
        json_schema_extra={"type": "string"},
    )
