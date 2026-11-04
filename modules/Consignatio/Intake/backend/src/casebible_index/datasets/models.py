"""Validate dataset operations without accepting storage credentials or source bytes.

Inputs: bounded native API bodies. Outputs: typed operation contracts. Effects:
none; choose these contracts for the HTTP API and Activity publication alike.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from ..context.models import SourceVersion

Name = Annotated[str, Field(min_length=1, max_length=256)]
Identity = Annotated[str, Field(min_length=1, max_length=512)]
Metadata = dict[str, JsonValue]


class Contract(BaseModel):
    """Reject unrecognized operation fields before storage or dispatch.

    Inputs: API JSON. Outputs: validated values. Effects: none; use as the base
    for external contracts while native source metadata retains arbitrary JSON.
    """

    model_config = ConfigDict(extra="forbid")


class RetrievalConfig(Contract):
    """Retain an explicit retrieval preference independently of actual availability.

    Inputs: mode and candidate limit. Outputs: saved preferences. Effects: none;
    unsupported configured providers never become automatic fallback searches.
    """

    mode: Literal["keyword", "vector", "hybrid"] = "keyword"
    top_k: int = Field(default=10, ge=1, le=50)


class DatasetConfig(Contract):
    """Retain native parser, chunker and provider selections for later Activities.

    Inputs: named implementations and options. Outputs: configuration only.
    Effects: none; saving configuration never claims a parser or model was run.
    """

    parser_id: Name = "plain_text"
    parser_config: Metadata = Field(default_factory=dict)
    chunker_id: Name = "chonkie"
    chunker_config: Metadata = Field(default_factory=dict)
    embedding_model_id: Name | None = None
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)


class DatasetCreate(Contract):
    """Create an empty dataset without adopting any existing Intake rows.

    Inputs: name, description, configuration. Outputs: a create request. Effects:
    none; use explicit document registration after creation to add membership.
    """

    name: Name
    description: str = Field(default="", max_length=10000)
    config: DatasetConfig = Field(default_factory=DatasetConfig)


class Revision(Contract):
    """Require the revision displayed by the caller before any derived mutation.

    Inputs: positive dataset revision. Outputs: compare-and-swap expectation.
    Effects: none; use on every mutation to reject concurrent stale changes.
    """

    expected_revision: int = Field(ge=1)


class DatasetUpdate(Revision):
    """Update dataset labels or configuration using optimistic concurrency.

    Inputs: expected revision and changed fields. Outputs: a patch. Effects:
    none; use full config values to replace configuration atomically.
    """

    name: Name | None = None
    description: str | None = Field(default=None, max_length=10000)
    config: DatasetConfig | None = None


class DocumentCreate(Revision):
    """Attach an explicit original occurrence/version without uploading or moving it.

    Inputs: original pin and parser options. Outputs: dataset membership request.
    Effects: none; source references do not imply parser execution or acceptance.
    """

    name: Name
    source: SourceVersion
    parser_id: Name | None = None
    parser_config: Metadata = Field(default_factory=dict)
    metadata: Metadata = Field(default_factory=dict)


class DocumentUpdate(Revision):
    """Change derived document settings while preserving immutable original pins.

    Inputs: expected dataset revision and selected options. Outputs: patch.
    Effects: none; metadata values replace the document's previous values.
    """

    name: Name | None = None
    enabled: bool | None = None
    parser_id: Name | None = None
    parser_config: Metadata | None = None
    metadata: Metadata | None = None


class ChunkCreate(Revision):
    """Add a derived chunk with its actual source generation and locator.

    Inputs: document, content, generation, native locator and options. Outputs:
    typed chunk request. Effects: none; never infer a latest source generation.
    """

    document_id: Identity
    content: str = Field(min_length=1, max_length=500000)
    generation_id: Identity
    locator: Annotated[Metadata, Field(min_length=1)]
    ordinal: int = Field(default=0, ge=0)
    enabled: bool = True
    metadata: Metadata = Field(default_factory=dict)
    keywords: list[Name] = Field(default_factory=list, max_length=256)


class ChunkUpdate(Revision):
    """Revise or enable a derived chunk without changing its source generation pin.

    Inputs: expected dataset revision, generation and changed fields. Outputs:
    typed patch. Effects: none; old content remains in immutable revision history.
    """

    generation_id: Identity
    content: str | None = Field(default=None, min_length=1, max_length=500000)
    enabled: bool | None = None
    metadata: Metadata | None = None
    keywords: list[Name] | None = Field(default=None, max_length=256)


class MetadataField(Contract):
    """Define one dataset metadata field without flattening source native metadata.

    Inputs: name, type and requirement. Outputs: field schema. Effects: none;
    document values are validated against this schema on every change.
    """

    name: Name
    type: Literal["text", "number", "boolean", "date", "json"] = "text"
    description: str = Field(default="", max_length=4000)
    required: bool = False


class MetadataUpdate(Revision):
    """Replace the dataset metadata schema after validating retained document values.

    Inputs: expected revision and complete field list. Outputs: schema request.
    Effects: none; choose document PATCH for individual metadata values.
    """

    fields: list[MetadataField] = Field(max_length=128)

    @model_validator(mode="after")
    def unique_names(self):
        """Reject duplicate field names before persistence.

        Inputs: field list. Outputs: unchanged request. Effects: none; names are
        exact, so values do not silently bind to a normalized alternate field.
        """
        if len({field.name for field in self.fields}) != len(self.fields):
            raise ValueError("Metadata field names must be unique")
        return self


class RetrievalTest(Contract):
    """Query only enabled chunks explicitly belonging to one dataset revision.

    Inputs: query, retrieval mode and optional document subset. Outputs: validated
    request. Effects: none; vector/hybrid requests require registered providers.
    """

    query: str = Field(min_length=1, max_length=4000)
    mode: Literal["keyword", "vector", "hybrid"] = "keyword"
    top_k: int = Field(default=10, ge=1, le=50)
    document_ids: list[Identity] = Field(default_factory=list, max_length=200)
    include_disabled: bool = False
    metadata_filter: Metadata = Field(default_factory=dict)
    min_score: float = Field(default=0, ge=0)
    vector_weight: float = Field(default=0.5, ge=0, le=1)


class ArtifactCreate(Revision):
    """Retain a bounded derived artifact as one canonical SurrealFS payload.

    Inputs: kind, JSON content and exact source pins. Outputs: publication request.
    Effects: none; original bytes and external arbitrary file paths are disallowed.
    """

    document_id: Identity | None = None
    kind: Name
    name: Name
    content: JsonValue
    source_pins: list[SourceVersion] = Field(min_length=1, max_length=200)
    metadata: Metadata = Field(default_factory=dict)


class ProcessRequest(Revision):
    """Request one named processing operation through an existing Activity dispatcher.

    Inputs: revision and operation. Outputs: validated dispatch choice. Effects:
    none; unavailable dispatchers produce an explicit error rather than fake work.
    """

    operation: Literal["parse", "scan_tag", "split", "chunk", "embed", "compile"]
