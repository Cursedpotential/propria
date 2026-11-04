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
    """File or stable record pointer. A reference never changes the original."""
    uri: str
    role: str
    path: str
    record_pointer: str | None = None
    sha256: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass
class Package:
    """Logical inner object; HTML and JSON are independently versioned packages."""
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
