"""Request/response models for the container and package document routes (OpenAPI, GUI and agent tools).

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (created/adopted only; candidate models 22:56); B2 prefix consignatio/ -> archive/, Claude Code · Opus 5.5 · 2026-11-12; shared
> export = one package, 2026-11-13_

These models describe the routes that read containers and packages as documents: the kit's own routes under
``/api/studio/api/documents/...`` (behind the Workbench sign-in) and the Platform API's tailnet-open mirrors under
``/v1/studio/...``, whose OpenAPI is served at ``/v1/studio/openapi.json`` for ContextForge to register as tools.
Every container and package here is context: AI-chat packages carry ``context_only: true`` (owner, 2026-11-11).
Containers and packages are only what Matt created and adopted; what detectors suggest is a candidate and has its own
models (``Candidate*``) and routes (owner, 2026-11-11 22:52-22:55).
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TAG = "container-documents"
CANDIDATE_TAG = "candidates"


class PackageProcessing(BaseModel):
    """Processing state kept on the package itself (owner 2026-11-11: the stamp is a field on the row)."""

    extract_scope: dict[str, Any] | None = Field(None, description="Processing's include/exclude decision: "
                                                 "{decision, reason, at}. Container Studio never sets it.")
    brain_processed_at: str | None = Field(None, description="When the Brain last processed this package; "
                                           "null means not processed.")
    brain_document_ids: list[str] = Field(default_factory=list, description="Brain document IDs it produced.")


class PackageSummary(BaseModel):
    """One package without its member list: identity, locator, tags and processing state."""

    package_id: str = Field(description="Stable package ID (record package:<id>).")
    container_id: str = Field(description="Matt's created container the package was adopted into (record "
                              "container:<id>).")
    owner_container_id: str | None = Field(None, description="The same created container (the adoption's owner).")
    candidate_container_id: str | None = Field(None, description="The candidate container it was found in, if any.")
    kind: str | None = Field(None, description="Package kind, e.g. ai_conversation, human_conversation.")
    group_key: str | None = None
    representation: str | None = Field(None, description="json_records for a shared export (one member per "
                                          "conversation); json_record for an older one-conversation package.")
    confidence: str | None = None
    selection: str | None = Field(None, description="Triage selection: pending, keep, exclude, review, priority.")
    title: str | None = Field(None, description="Conversation title, or the export file name for a shared export.")
    platform: str | None = Field(None, description="AI platform: chatgpt, claude, gemini, perplexity, ...")
    format: str | None = Field(None, description="Detected source format, e.g. chatgpt_native_json.")
    context_only: bool = Field(False, description="True for AI-chat packages: context, never evidence.")
    record_pointer: str | None = Field(None, description="Record range inside the export: json:/[i], "
                                       "zip:/<member>#json:/[i] or lines:a-b; null for a whole-file package, including "
                                       "a shared export (its members carry the pointers).")
    source_uri: str | None = Field(None, description="The export file the record range points into.")
    members_total: int = Field(0, description="Number of member files/records in the package.")
    tags: list[str] = Field(default_factory=list, description="Tag slugs (graph tag nodes), e.g. ai-chat.")
    adopted: bool = Field(False, description="Matt adopted it into a container by a committed membership action.")
    processable: bool = Field(False, description="Its container is created AND Matt adopted it there: processing "
                              "may work it.")
    processing: PackageProcessing = Field(default_factory=PackageProcessing)


class PackagePage(BaseModel):
    """A page of package summaries ordered by package ID."""

    packages: list[PackageSummary]
    next_cursor: str | None = Field(None, description="Pass as ``after`` for the next page; null at the end.")


class ContainerSummary(BaseModel):
    """The container document's own fields and tags."""

    model_config = ConfigDict(extra="allow")
    container_id: str
    label: str
    provider: str | None = Field(None, description="Null for a container Matt created.")
    record_kind: str | None = Field(None, description="'working': a container Matt created.")
    confidence: str | None = None
    export_key: str | None = None
    where_it_is: dict[str, Any] = Field(description="{volume, bucket, prefix: vault/propria-containers/<id>/, found_at}.")
    membership_revision: int | None = None
    tags: list[str] = Field(default_factory=list)
    package_count: int = Field(0, description="Adopted packages in this container; the same count the detail route "
                               "returns.")


class ContainerPage(BaseModel):
    """A page of the containers Matt created, ordered by container ID."""

    containers: list[ContainerSummary]
    next_cursor: str | None = Field(None, description="Pass as ``after`` for the next page; null at the end.")


class ContainerWithPackages(BaseModel):
    """One container document with its packages read back nested through it (shape C)."""

    container: ContainerSummary
    packages: list[PackageSummary]
    packages_truncated: bool = Field(False, description="True when more packages exist than were returned.")


class PackageMember(BaseModel):
    """One member of a package: a file, or a record range inside a file."""

    model_config = ConfigDict(extra="allow")
    uri: str
    role: str
    path: str
    record_pointer: str | None = None


class PackageDocument(PackageSummary):
    """One package with identity, stats and (capped) members."""

    identity: dict[str, Any] = Field(default_factory=dict, description="Detector identity (title, platform, "
                                     "format, native_conversation_id, created, context_only, ...).")
    stats: dict[str, Any] = Field(default_factory=dict)
    members: list[PackageMember] = Field(default_factory=list, description="Members, at most ``member_limit``.")
    members_truncated: bool = False


class CandidateContainerSummary(BaseModel):
    """One candidate container: what a detector suggested, from the candidate tables. Not a container."""

    candidate_container_id: str
    provider: str | None = Field(None, description="The detector that suggested it, e.g. ai_chat, google_takeout.")
    export_key: str | None = None
    account_id: str | None = None
    confidence: str | None = None
    member_count: int = Field(0, description="Files the detector grouped into it.")
    source_label: str | None = Field(None, description="The scan Matt ran that suggested it.")
    indexed_at: str | None = None
    found_at: str | None = Field(None, description="The scanned folder (vault:<root>/<path>).")
    candidate_package_count: int = 0
    tags: list[str] = Field(default_factory=list, description="Tags the detector's output suggests.")


class CandidateContainerPage(BaseModel):
    """A page of candidate containers ordered by ID."""

    candidate_containers: list[CandidateContainerSummary]
    next_cursor: str | None = Field(None, description="Pass as ``after`` for the next page; null at the end.")


class CandidatePackageSummary(BaseModel):
    """One candidate package: what a detector suggested, for Matt to adopt into a container he created."""

    candidate_package_id: str
    candidate_container_id: str | None = None
    kind: str | None = None
    group_key: str | None = None
    representation: str | None = None
    confidence: str | None = None
    selection: str | None = Field(None, description="Matt's triage choice: pending, keep, exclude, review, priority.")
    title: str | None = None
    platform: str | None = None
    format: str | None = None
    context_only: bool = False
    record_pointer: str | None = None
    source_uri: str | None = None
    members_total: int = 0
    tags: list[str] = Field(default_factory=list, description="Tags the detector's output suggests.")
    adopted_into: str | None = Field(None, description="Matt's container, once he has adopted it; else null.")


class CandidatePackagePage(BaseModel):
    """A page of candidate packages ordered by ID."""

    candidate_packages: list[CandidatePackageSummary]
    next_cursor: str | None = Field(None, description="Pass as ``after`` for the next page; null at the end.")


class CandidateContainerWithPackages(BaseModel):
    """One candidate container with its candidate packages."""

    candidate_container: CandidateContainerSummary
    candidate_packages: list[CandidatePackageSummary]
    candidate_packages_truncated: bool = False


class CoverageCounts(BaseModel):
    expected_count: int | None = None
    present_count: int | None = None
    unresolved_count: int | None = None
    relocated_candidates: int | None = None


class CoverageCheck(CoverageCounts):
    section: Literal["root_sections", "chat_history", "snap_history", "memories", "takeout_index"]


class CoverageFinding(CoverageCounts):
    code: str


class ExportCoverage(BaseModel):
    state: Literal["not_verified", "checked", "limited", "unresolved"]
    basis: Literal["catalog_only", "stored_detector_scan"]
    checks: list[CoverageCheck]
    findings: list[CoverageFinding]
    findings_truncated: bool = False


class ExportFormCandidate(BaseModel):
    candidate_package_id: str
    name: str
    form: Literal["archive", "extracted"]


class CandidatePackageDocument(CandidatePackageSummary):
    """One candidate package with identity, stats and (capped) members."""

    identity: dict[str, Any] = Field(default_factory=dict)
    stats: dict[str, Any] = Field(default_factory=dict)
    members: list[PackageMember] = Field(default_factory=list)
    members_truncated: bool = False
    detector_provider: str | None = None
    export_coverage: ExportCoverage | None = None
    related_export_forms: list[ExportFormCandidate] = Field(default_factory=list)
    related_export_forms_truncated: bool = False
    excluded_bad_copies: dict[str, Any] | None = Field(
        None, description="Counts of the members left out because Unity marks their file excluded (scrambled, "
                          "zero-filled, empty; copy_quality.yaml). Matt 2026-11-24 16:05. None when not checked.")


class TurnSource(BaseModel):
    """The original file a conversation was read from, pinned by hash."""

    uri: str = Field(description="The export file, e.g. b2://salem-data/archive/vault/v1/.../conversations.json.")
    zip_member: str | None = Field(None, description="The JSON file inside a ZIP export, when the export is zipped.")
    record_pointer: str | None = Field(None, description="The package's record range, e.g. json:/[22].")
    export_json_pointer: str = Field(description="RFC 6901 pointer to the conversation in the export, e.g. /22.")
    sha256: str = Field(description="SHA-256 of the bytes read (the export file, or the ZIP member).")
    bytes: int = Field(description="Size of the bytes read.")
    version_id: str | None = Field(None, description="B2 object version, when the catalog recorded one.")
    source_version_id: str = Field(description="The decoder's source pin: version_id, else sha256:<hex>.")


class PackageTurn(BaseModel):
    """One text field of one message on the conversation's selected path, with its trace to the original file."""

    turn_id: str = Field(description="Stable UUIDv5 of source_uri + native_json_pointer (the decoder's record_id).")
    ordinal: int = Field(description="0-based position in this response's turn list.")
    message_index: int | None = Field(None, description="Message position on the selected path (shared by the "
                                      "parts of one message).")
    native_message_id: str | None = Field(None, description="The platform's own message ID (ChatGPT node ID, Claude "
                                          "message UUID).")
    role: str | None = Field(None, description="user, assistant, system, tool (ChatGPT) or human/assistant (Claude).")
    at: str | None = Field(None, description="Message time, ISO 8601 (UTC for ChatGPT epoch seconds).")
    at_native: Any = Field(None, description="Message time as the export gives it.")
    text: str
    native_json_pointer: str = Field(description="RFC 6901 pointer to this text in the export file.")
    text_sha256: str | None = Field(None, description="SHA-256 of ``text`` (UTF-8).")
    package_id: str
    container_id: str
    owner_container_id: str | None = None
    source_uri: str


class PackageTurns(BaseModel):
    """A package's conversation as turns, decoded by Probata's native ChatGPT/Claude decoder."""

    package_id: str
    container_id: str
    owner_container_id: str | None = None
    title: str | None = None
    platform: str | None = None
    format: str | None = None
    context_only: bool = True
    tags: list[str] = Field(default_factory=list)
    source: TurnSource
    decoder: str = Field(description="The decoder used, e.g. server.analysis.ai_content.decode_native_conversations.")
    turn_count: int
    turns: list[PackageTurn]


class ErrorBody(BaseModel):
    """A typed error: ``code`` is stable, ``message`` says what to fix."""

    code: str
    message: str


class ErrorResponse(BaseModel):
    """Error envelope used by every document route."""

    error: ErrorBody


ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "Unknown container, package or candidate."},
    403: {"model": ErrorResponse, "description": "The package's file is outside the authorized vault roots."},
    422: {"model": ErrorResponse, "description": "Invalid parameter or unsupported package format."},
    501: {"model": ErrorResponse, "description": "No conversation decoder in this host (desktop build)."},
    503: {"model": ErrorResponse, "description": "Documents not readable (workspace not connected or not ready)."},
}
