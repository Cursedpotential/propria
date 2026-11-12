"""Typed inputs and outputs of the AI-chat pilot units (JSON-serialisable dataclasses).

Byline: Claude Code · Opus 5.5 · 2026-11-11

Every unit takes and returns these, so a Temporal Activity can pass them through its history as plain JSON
(``to_dict``/``from_dict``). Endpoint settings are explicit config objects; no unit reads the environment.
Secrets are never held here, only the PATH of the file that holds one.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any, TypeVar

T = TypeVar("T")


def to_dict(obj: Any) -> Any:
    """A dataclass (or list of them) as plain JSON-ready data."""
    if isinstance(obj, list):
        return [to_dict(item) for item in obj]
    return dataclasses.asdict(obj)


def from_dict(cls: type[T], data: dict[str, Any]) -> T:
    """Build ``cls`` from a dict, nested dataclass fields included; unknown keys are refused."""
    hints = {f.name: f for f in dataclasses.fields(cls)}  # type: ignore[arg-type]
    unknown = set(data) - set(hints)
    if unknown:
        raise ValueError(f"{cls.__name__}: unknown fields {sorted(unknown)}")
    kwargs: dict[str, Any] = {}
    for name, value in data.items():
        kwargs[name] = value
    if cls is Conversation and "turns" in kwargs:
        kwargs["turns"] = [t if isinstance(t, Turn) else from_dict(Turn, t) for t in kwargs["turns"]]
    if cls is ChunkPlan and "chunks" in kwargs:
        kwargs["chunks"] = [c if isinstance(c, Chunk) else from_dict(Chunk, c) for c in kwargs["chunks"]]
    return cls(**kwargs)


# --------------------------------------------------------------------------------------------------- endpoints


@dataclass(frozen=True)
class StudioEndpoint:
    """Container Studio's document routes (read-only).

    ``base_url`` is the mount, e.g. ``http://<platform-api>/v1/studio``; the route templates are appended to it.
    ``turns_route`` is the package-turns route (studio-docstore agent, plan Step 6).
    """

    base_url: str
    packages_route: str = "/documents/packages"
    package_route: str = "/documents/packages/{package_id}"
    turns_route: str = "/documents/packages/{package_id}/turns"
    timeout_s: float = 60.0
    page_limit: int = 200
    # Studio's listing filter for packages that may be processed (owner 2026-11-11 16:29-16:36: a container Matt
    # created AND the package adopted into it). Sent as ``<processable_param>=true``; route/param name from Studio.
    processable_param: str = "processable"


@dataclass(frozen=True)
class FacadeEndpoint:
    """The tool-runtime facade that runs the registry's Chonkie tools (``POST /tools/<id>/run``)."""

    base_url: str = "http://100.72.169.40:8090"
    timeout_s: float = 120.0


@dataclass(frozen=True)
class BrainEndpoint:
    """The Brain's HTTP API.

    ``key_file`` is a path to a file holding the API key (read at call time, never logged); ``auth_header`` and
    ``auth_scheme`` say how it is sent (``Authorization: Bearer <key>`` by default). ``extra_headers`` carries
    non-secret routing headers such as a tenant id.
    """

    base_url: str
    key_file: str = ""
    auth_header: str = "Authorization"
    auth_scheme: str = "Bearer"
    extra_headers: dict[str, str] = field(default_factory=dict)
    document_route: str = "/v1/ingest/document"
    timeout_s: float = 900.0


@dataclass(frozen=True)
class SurrealEndpoint:
    """SurrealDB HTTP ``/sql`` for the MVP-shortcut stamp: root login whose password sits in ``password_file``."""

    url: str
    username: str
    password_file: str
    namespace: str = "container_studio"
    database: str = "workspace"
    timeout_s: float = 60.0


# ------------------------------------------------------------------------------------------------- unit data


@dataclass(frozen=True)
class PackageRef:
    """One package selected for work, as Container Studio lists it."""

    package_id: str
    container_id: str
    kind: str | None = None
    title: str | None = None
    platform: str | None = None
    record_pointer: str | None = None
    source_uri: str | None = None
    brain_processed_at: str | None = None
    stage: str | None = None
    owner_container_id: str | None = None
    processable: bool | None = None


@dataclass(frozen=True)
class Selection:
    """``select_unprocessed`` output: the packages to work, and every package passed over with its reason."""

    container_id: str
    packages: list[PackageRef]
    skipped: list[dict[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class Turn:
    """One conversation turn as Container Studio reads it from the export (``ordinal`` is its position)."""

    turn_id: str
    ordinal: int
    role: str
    text: str
    at: str | None = None
    content_type: str | None = None


@dataclass(frozen=True)
class Conversation:
    """One package's conversation: identity plus its turns in order."""

    package_id: str
    container_id: str
    title: str | None
    platform: str | None
    record_pointer: str | None
    source_uri: str | None
    created_at: str | None
    turns: list[Turn]


@dataclass(frozen=True)
class Segment:
    """One rendered line handed to Chonkie: a whole turn, or one part of a turn too long for a chunk."""

    turn_id: str
    ordinal: int
    role: str
    at: str | None
    part: int
    parts: int
    text: str


@dataclass(frozen=True)
class Chunk:
    """One chunk to post to the Brain as its own document; ``turn_ids`` are the Studio turns it carries."""

    chunk_id: str
    ordinal: int
    text: str
    turn_ids: list[str]
    turn_first: int
    turn_last: int
    occurred_at: str
    char_count: int


@dataclass(frozen=True)
class ChunkPlan:
    """``chunk_conversation`` output: the chunks plus the exact chunker construction that cut them."""

    package_id: str
    container_id: str
    chunker: str
    chunker_version: str
    pack_chars: int
    generation_id: str
    omitted_turns: list[dict[str, Any]]
    chunks: list[Chunk]


@dataclass(frozen=True)
class ExtractResult:
    """``brain_extract`` output for one chunk (the Brain's sync ingest response, kept whole in ``raw``)."""

    chunk_id: str
    document_id: str
    deduplicated: bool
    chunk_count: int
    fact_ids: list[str]
    entity_ids: list[str]
    edge_ids: list[str]
    counts: dict[str, Any]
    raw: dict[str, Any]


@dataclass(frozen=True)
class StampResult:
    """``stamp_processed`` output: the stamp as the database returned it."""

    package_id: str
    brain_processed_at: str
    brain_document_ids: list[str]
