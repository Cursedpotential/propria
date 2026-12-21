"""Browser contract for the Workbench connected search route."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class SearchSource(BaseModel):
    key: str
    label: str
    kind: Literal["gmail", "notebook"]


class SearchInput(BaseModel):
    source: str
    query: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2048)] = ""
    cursor: Annotated[str, Field(max_length=4096)] | None = None


class SearchItem(BaseModel):
    id: str
    title: str
    href: str
    byline: str | None = None
    date: str | None = None
    snippet: str | None = None


class SearchPage(BaseModel):
    items: list[SearchItem]
    next_cursor: str | None = None
