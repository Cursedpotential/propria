"""Versioned extraction recipes and exact prepared-text coordinate maps.

Recipes are task data, not a new model router. The existing gateway resolves
model_route; examples and held-out evaluation samples retain separate identities.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from server.contracts.intermediate import Intent, Phase
from server.contracts.intermediate_graph import RevisionRef, StrictModel

SourceRole = Literal["user", "assistant", "system", "tool", "human", "unknown"]


class ExtractionRecipe(StrictModel):
    """One reproducible task configuration, independent of a model winner."""

    ref: RevisionRef
    prompt_ref: RevisionRef
    model_route: str = Field(min_length=1)
    role: Literal["routing", "ner", "source_extraction", "analysis"]
    phase: Phase = "context"
    intent: Intent = "source_extraction"
    allowed_record_types: list[str] = Field(min_length=1, max_length=31)
    example_refs: list[RevisionRef] = Field(default_factory=list)
    evaluation_refs: list[RevisionRef] = Field(default_factory=list)
    held_out_refs: list[RevisionRef] = Field(default_factory=list)
    instructions: str = Field(min_length=1)
    extraction_passes: int = Field(default=1, ge=1, le=3)

    @model_validator(mode="after")
    def separate_evaluation_roles(self) -> ExtractionRecipe:
        examples = {(r.item_id, r.revision_id) for r in self.example_refs}
        held_out = {(r.item_id, r.revision_id) for r in self.held_out_refs}
        if examples & held_out:
            raise ValueError("Held-out evaluation samples cannot also be prompt examples")
        if self.role == "analysis" and (self.phase != "analysis" or self.intent != "new_analysis"):
            raise ValueError("An analysis recipe must explicitly name the analysis operation")
        return self


class SourceTurn(StrictModel):
    """Exact retained source text plus existing native source/package identities."""

    ref: RevisionRef
    source_occurrence_id: str = Field(min_length=1)
    source_version_id: str = Field(min_length=1)
    conversation_id: str = Field(min_length=1)
    turn_id: str = Field(min_length=1)
    native_locator: str = Field(min_length=1)
    role: SourceRole
    source_kind: Literal["ai_conversation", "human_messaging", "document", "image", "geodata", "unknown"] = "unknown"
    attribution: Literal["first_party", "second_party", "owner_ai", "unknown"] = "unknown"
    speaker: str | None = None
    text: str
    statement_time_ref: RevisionRef | None = None


class ExtractionContext(StrictModel):
    """Server-resolved scope and existing input pins for one atomic operation."""

    matter_ref: str = Field(min_length=1)
    container_ref: str = Field(min_length=1)
    package_ref: str = Field(min_length=1)
    generation_ref: RevisionRef
    snapshot_ref: RevisionRef
    run_ref: RevisionRef
    author_ref: RevisionRef
    conversation_ref: RevisionRef


class LoadedSelection(StrictModel):
    """Select retained parser output; the server supplies matter, actor and package.

    Inputs: exact source/version/generation and a bounded native conversation or
    document window. Output: validated pins. Effects: none; never starts loading
    or accepts arbitrary SQL, source text, source paths or credentials.
    """

    occurrence_id: str = Field(min_length=1, max_length=512)
    version_id: str = Field(min_length=1, max_length=512)
    generation_id: str = Field(min_length=1, max_length=512)
    conversation_id: str = Field(min_length=1, max_length=512)
    after_ordinal: int = Field(default=-1, ge=-1)
    max_turns: int = Field(default=128, ge=1, le=128)


class GroundedExtraction(StrictModel):
    """Provider-neutral LangExtract output before authoritative ID assignment."""

    extraction_class: str = Field(min_length=1)
    extraction_text: str = Field(min_length=1)
    start: int | None = Field(default=None, ge=0)
    end: int | None = Field(default=None, ge=1)
    attributes: dict[str, Any] = Field(default_factory=dict)


class PromptExample(StrictModel):
    """A source-aligned few-shot example with its independent revision identity."""

    ref: RevisionRef
    text: str = Field(min_length=1)
    extractions: list[GroundedExtraction]
