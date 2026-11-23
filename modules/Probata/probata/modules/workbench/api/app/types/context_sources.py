"""Typed request models for submitting AI-chat, human-message and document context sources.

Inputs: source locators, provider versions and optional lineage/attribution from the browser.
Outputs: validated, bounded request bodies forwarded to the Go context workflow. Effects:
none (validation only). Re-exported from `app.runtime.context_sources`, which owns the routes.
"""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class AIContextSource(BaseModel):
    """Identify one complete original AI-chat source and its provider version.

    Inputs: source locator, exact provider version, optional package locator and
    explicit native-format selection. Output: bounded Go starter request.
    Effects: none; choose only for an AI-chat export, never generic JSON/SMS.
    """

    source_ref: str = Field(min_length=8, max_length=2048)
    provider_version_id: str = Field(min_length=1, max_length=512)
    package_ref: str | None = Field(default=None, max_length=2048)
    source_kind: Literal["ai_chat"] = "ai_chat"
    # chat_gemini_md is the registry ID; gemini_markdown, its ID before the 2026-11-22 rename, stays accepted.
    declared_format: Literal["chatgpt", "claude", "chat_gemini_md", "gemini_markdown"]
    historical_source_version_id: str | None = Field(default=None, max_length=36)
    source_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    matter_id: str | None = Field(default=None, min_length=1, max_length=160)
    court_case_id: str | None = Field(default=None, min_length=1, max_length=160)
    max_source_bytes: int | None = Field(default=None, ge=1, le=32 * 1024 * 1024)
    max_records: int | None = Field(default=None, ge=1, le=1024)
    max_text_bytes: int | None = Field(default=None, ge=1, le=2 * 1024 * 1024)
    max_chunks: int | None = Field(default=None, ge=1, le=256)
    max_model_calls: int | None = Field(default=None, ge=1, le=512)

    @model_validator(mode="after")
    def validate_recovery_identity(self) -> "AIContextSource":
        """Validate paired recovery and case coordinates before forwarding a native import.

        Inputs: optional historical UUID/hash and case identifiers. Output: unchanged
        request. Effects: none; use to reject incomplete lineage without reading chat text.
        """
        if (self.historical_source_version_id is None) != (self.source_sha256 is None):
            raise ValueError("historical_source_version_id and source_sha256 must be supplied together")
        if self.historical_source_version_id is not None:
            if str(UUID(self.historical_source_version_id)) != self.historical_source_version_id:
                raise ValueError("historical_source_version_id must be a canonical UUID")
        if (self.matter_id is None) != (self.court_case_id is None):
            raise ValueError("matter_id and court_case_id must be supplied together")
        return self


class HumanContextSource(BaseModel):
    """Relay native SMS source coordinates and attribution to the existing Go starter.

    Inputs: original source/version, optional registry references and provider pins.
    Outputs: bounded request. Effects: none; no AI normalization or legacy handler prerequisite.
    """

    source_ref: str = Field(min_length=8, max_length=2048)
    provider_version_id: str = Field(default="", max_length=512)
    package_ref: str | None = Field(default=None, max_length=2048)
    source_kind: Literal["sms"]
    # smsbackuprestore_sms_xml is the registry ID; smsbackuprestore_xml, its ID before the 2026-11-22 rename, stays accepted.
    declared_format: Literal["smsbackuprestore_sms_xml", "smsbackuprestore_xml"]
    matter_id: str = Field(default="", max_length=160)
    court_case_id: str = Field(default="", max_length=160)
    owner_person_ref: str | None = Field(default=None, max_length=160)
    perspective_person_ref: str | None = Field(default=None, max_length=160)
    perspective: str | None = Field(default=None, max_length=160)
    byte_length: int = Field(default=0, ge=0)
    etag: str | None = Field(default=None, max_length=1024)


class DocumentContextSource(BaseModel):
    """Submit an attributed text document to the existing Go context orchestrator.

    Inputs: durable source locator, optional version/title and attribution. Outputs:
    bounded reference-only starter JSON. Effects: none; no original or evidence gate.
    """

    source_ref: str = Field(min_length=8, max_length=2048)
    provider_version_id: str = Field(default="", max_length=512)
    source_kind: Literal["narrative", "document", "ai_derived_document"]
    declared_format: Literal["plain_text", "markdown"]
    historical_source_version_id: str | None = Field(default=None, max_length=36)
    source_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    title: str = Field(default="", max_length=512)
    attribution: Literal["unspecified", "owner_account", "ai_derived", "mixed"] = "unspecified"
    matter_id: str = Field(default="", max_length=160)
    court_case_id: str = Field(default="", max_length=160)
    max_source_bytes: int | None = Field(default=None, ge=1, le=32 * 1024 * 1024)
    max_text_bytes: int | None = Field(default=None, ge=1, le=2 * 1024 * 1024)
    max_chunks: int | None = Field(default=None, ge=1, le=256)


    @model_validator(mode="after")
    def validate_document_lineage(self) -> "DocumentContextSource":
        """Preserve optional historical lineage while allowing ordinary unhashed context.

        Inputs: optional historical UUID and digest. Output: unchanged fields.
        Effects: none; use only when reconciling an existing source version.
        """
        if self.historical_source_version_id is not None:
            if not self.source_sha256:
                raise ValueError("historical_source_version_id requires its original source_sha256")
            if str(UUID(self.historical_source_version_id)) != self.historical_source_version_id:
                raise ValueError("historical_source_version_id must be a canonical UUID")
        return self


class DocumentResumeRequest(BaseModel):
    """Pin document recovery to an existing run and source version without accepting new generation inputs.

    Inputs: last observed run/version. Output: bounded Go resume request. Effects: none.
    """
    model_config = {"extra": "forbid"}
    run_id: str = Field(min_length=1, max_length=160)
    source_version_ref: str = Field(min_length=1, max_length=160)
