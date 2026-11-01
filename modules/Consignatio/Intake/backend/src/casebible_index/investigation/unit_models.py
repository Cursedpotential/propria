"""Validate complete logical-unit declarations without promoting or parsing their sources.

Inputs: explicit selected boundary, membership and original pins. Outputs: bounded
metadata contracts. Effects: none; unknown or missing required members remain slots.
"""

from pathlib import PurePosixPath
from typing import Literal
from urllib.parse import unquote, urlsplit

from pydantic import Field, JsonValue, StrictInt, model_validator

from ..context.models import ContextModel, SourceVersion


class MemberSource(SourceVersion):
    """Accept an original pin before Go assigns its canonical unit and approved matter.

    Inputs: source version fields. Output: metadata only. Effects: none; unit/matter
    provided by callers must agree with the command's authoritative binding.
    """

    unit_id: str | None = None
    matter_id: str | None = None
    provider_version_id: str = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def pinned(self):
        """Reject blank provider pins while preserving their exact opaque original values."""
        if not self.provider_version_id.strip():
            raise ValueError("Received sources require an exact provider version pin")
        return self


class UnitMember(ContextModel):
    """Retain one explicit internal path, including missing required companion slots.

    Inputs: native relative path and optional received source. Output: membership.
    Effects: none; an absent source does not block context registration.
    """

    member_id: str = Field(min_length=1, max_length=512)
    native_path: str = Field(min_length=1, max_length=4096)
    required: bool = True
    source: MemberSource | None = None
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


def relative_path(member: UnitMember, root: str, boundary: str) -> str:
    """Strip only an explicitly selected original root and retain all internal folders.

    Inputs: member path, full original URI and declared root URI. Output: safe relative
    path. Effects: none; no basename flattening or guessed common-prefix boundary.
    """
    native = member.native_path
    parsed_root = urlsplit(root)
    if not parsed_root.scheme or not parsed_root.netloc or parsed_root.query or parsed_root.fragment:
        raise ValueError("source_root must be an explicit original root URI")
    if member.source:
        source = urlsplit(member.source.source_ref)
        if source.scheme != parsed_root.scheme or source.netloc != parsed_root.netloc:
            raise ValueError("Received member must belong to the declared original root")
        root_path = parsed_root.path.rstrip("/") + "/"
        if boundary == "independent" and member.source.source_ref == root:
            # A selected standalone file is its own explicit boundary. Only that exact
            # file may use its native basename; no ancestor or sibling is enrolled.
            derived = PurePosixPath(parsed_root.path).name
        else:
            if not source.path.startswith(root_path):
                raise ValueError("Received member is outside the explicitly selected unit root")
            derived = source.path[len(root_path):]
        # Accept a previously full URI/key only when the exact received source proves it.
        if native in {member.source.source_ref, source.path, source.path.lstrip("/")}:
            native = derived
        if unquote(native) != unquote(derived):
            raise ValueError("Internal member path differs from its explicitly rooted source")
    decoded = unquote(native)
    parts = decoded.split("/")
    if (not decoded or decoded.startswith("/") or "\\" in decoded or ":" in decoded
            or any(p in {"", ".", ".."} for p in parts) or any(ord(c) < 32 for c in decoded)):
        raise ValueError("native_path must remain relative to the selected unit root")
    return str(PurePosixPath(decoded))


class PhysicalLocation(ContextModel):
    """Retain provider coordinates independently of verification or placement completion.

    Inputs: explicit requested or retained location. Output: native location fields.
    Effects: none; a home value alone never proves bytes were copied or verified.
    """

    provider: str = Field(min_length=1, max_length=128)
    bucket: str = Field(min_length=1, max_length=512)
    key: str = Field(min_length=1, max_length=4096)
    version_id: str = Field(default="", max_length=512)


class UnitDeclaration(ContextModel):
    """Declare one whole logical unit independently of processing (no separate dataset object).

    Inputs: explicit unit boundary, complete slots and source pins. Output: canonical
    snapshot. Effects: none; full source URIs remain provenance when paths are stripped.
    """

    unit_id: str | None = Field(default=None, min_length=1, max_length=512)
    unit_slug: str = Field(min_length=1, max_length=512)
    boundary: Literal["independent", "atomic-package"]
    category: str = Field(min_length=1, max_length=256)
    content_version: str = Field(min_length=1, max_length=512)
    member_revision: StrictInt = Field(ge=1, le=2**64 - 1)
    revision: StrictInt = Field(default=1, ge=1, le=2**64 - 1)
    # Direct (legacy) declarations carry every member inline, with no member-count cap; a package
    # marked inside a container (ADR-0101) lists no inline members. Its members are references
    # to container members, paged in the catalog, so the count is not capped here.
    members: list[UnitMember] = Field(default_factory=list)
    container_id: str | None = Field(default=None, min_length=1, max_length=512)
    member_count: StrictInt | None = Field(default=None, ge=1)
    source_root: str = Field(min_length=1, max_length=4096)
    home: PhysicalLocation | str | None = None
    metadata: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def membership(self):
        """Check explicit slot identities and normalize only a source-supported root boundary."""
        if self.container_id is not None:
            if self.members or self.member_count is None:
                raise ValueError("A container package references its members and carries a count")
            return self
        if self.member_count is not None:
            raise ValueError("member_count is only valid on a container package")
        if not self.members:
            raise ValueError("A direct declaration lists at least one member")
        if len({m.member_id for m in self.members}) != len(self.members):
            raise ValueError("Member IDs must be unique within the declared unit")
        if self.revision < 1 or not self.source_root.strip():
            raise ValueError("Explicit source root and revision required")
        for member in self.members:
            member.native_path = relative_path(member, self.source_root, self.boundary)
        if len({m.native_path for m in self.members}) != len(self.members):
            raise ValueError("Internal member paths must be unique")
        return self


class RegisterUnitCommand(ContextModel):
    """Carry bounded metadata for one Go-owned registration command and CAS revision.

    Inputs: explicit declaration, opaque request key and expected canonical revision.
    Output: validated command. Effects: none; excludes file bytes and processing work.
    """

    request_key: str = Field(min_length=1, max_length=256)
    expected_revision: StrictInt = Field(default=0, ge=0, le=2**64 - 1)
    mode: str = "LIVE"  # legacy field: accepted and ignored, there is only one mode
    declaration: UnitDeclaration
