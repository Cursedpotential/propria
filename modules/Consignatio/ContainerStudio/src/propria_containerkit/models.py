"""Portable recognition contracts; all source files and archive bytes remain untouched."""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Confidence = Literal["verified", "probable", "candidate", "needs_review"]
Scope = Literal["container", "package"]

@dataclass(frozen=True)
class ObjectInfo:
    uri: str
    key: str
    size: int
    sha256: str | None = None
    version_id: str | None = None
    etag: str | None = None
    modified_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class InventoryRow:
    """Physical or archive occurrence, never silently collapsed by similar paths."""
    uri: str
    path: str
    size: int | None = None
    sha256: str | None = None
    version_id: str | None = None
    kind: str = "file"
    archive_uri: str | None = None
    record_pointer: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass(frozen=True)
class Evidence:
    rule: str
    locator: str
    observed: str
    strength: float = 0.5

@dataclass
class Container:
    """Logical group includes archives, companion files, extracted trees and derivatives."""
    id: str
    provider: str
    account_id: str | None
    export_key: str
    confidence: Confidence
    archives: list[str] = field(default_factory=list)
    extracted_roots: list[str] = field(default_factory=list)
    members: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    relationships: list[dict[str, Any]] = field(default_factory=list)
    completeness: str = "unknown"
    identity_basis: str = "inferred"
    classification: str = "export_collection"
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass(frozen=True)
class PackageMember:
    """A whole file of a package (record pointers appear only after processing). A reference never changes the original."""
    uri: str
    role: str
    path: str
    record_pointer: str | None = None
    sha256: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass
class Package:
    """A candidate package: one interconnected set of dependent files (a file plus the folders that depend on it).

    HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): 1) never split a file: one file is never cut into
    several packages or turned into many files; 2) dependent files stay with their file. Matt, 02:06: "one
    conversation thread or one directory or one zip". A detector recommends candidates and stops; Matt reshapes them
    at approval. Members are whole files. ``identity.fingerprint`` carries the detector's fingerprint (format,
    signature, files, bytes, known hashes). _Docstring: Claude Code · Opus 5.5 · 2026-11-16 (S5b)._
    """
    id: str
    container_id: str
    kind: str
    group_key: str
    confidence: Confidence
    members: list[PackageMember] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    representation: str = "logical"
    selection: str = "pending"
    identity: dict[str, Any] = field(default_factory=dict)
    stats: dict[str, Any] = field(default_factory=dict)
    relationships: list[dict[str, Any]] = field(default_factory=list)
    unresolved: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass
class DiscoveryReport:
    containers: list[Container] = field(default_factory=list)
    packages: list[Package] = field(default_factory=list)
    relationships: list[dict[str, Any]] = field(default_factory=list)
    unresolved: list[dict[str, Any]] = field(default_factory=list)
    source_observations: int = 0
    inventory: list[InventoryRow] = field(default_factory=list)
    status: str = "proposal"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass
class DetectorDraft:
    """Generated proposals stay local drafts until an operator approves a scoped rule."""
    id: str
    scope: Scope
    version: str = "0.1.0-draft"
    status: str = "draft"
    provider: str = "unknown"
    path_regex: str | None = None
    path_contains: list[str] = field(default_factory=list)
    required_json_fields: list[str] = field(default_factory=list)
    grouping_regex: str | None = None
    group_kind: str | None = None
    evidence: list[Evidence] = field(default_factory=list)
    selected_samples: list[str] = field(default_factory=list)
    negative_samples: list[str] = field(default_factory=list)
    approval: dict[str, str] | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
