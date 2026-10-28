"""Exact ordinary-source placement transport, independent of case enrollment.

Inputs: catalog identities and native member pins. Outputs: shared backend records.
Effects: none. Choose these over legacy local source-unit marks for G01–G07.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

from app.types.placement_revisions import revision_input

Revision = Annotated[int, Field(ge=1, le=2**63 - 1), BeforeValidator(revision_input)]

Pin = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]
Category = Literal["social", "sms", "calls", "email", "screenshots", "photos", "video", "audio", "geospatial", "financial", "public-record", "documents", "exports"]


class PlacementModel(BaseModel):
    """Reject unknown placement inputs; outputs are exact shared service fields."""
    model_config = ConfigDict(extra="forbid")


class Location(PlacementModel):
    """Carry exact coordinates or the zero location of an unresolved preparation slot.

    Inputs: received provider pins or empty fields. Outputs: unchanged bounded fields.
    Effects: none; Go validates received pins and rejects unresolved members at placement/admission.
    """
    provider: Annotated[str, StringConstraints(max_length=4096)] = ""
    bucket: str = ""
    key: Annotated[str, StringConstraints(max_length=4096)] = ""
    version_id: str = ""


class Member(PlacementModel):
    """Keep native identity and required status while permitting an unresolved preparation slot.

    Inputs: received pins or empty digest/location with zero size. Outputs: shared member.
    Effects: none; missing slots confer no placement proof and never admit processing.
    """
    member_id: Pin
    native_path: Pin
    required: bool
    sha256: Annotated[str, StringConstraints(pattern=r"^(?:[0-9a-f]{64})?$")] = ""
    bytes: Annotated[int, Field(ge=0)] = 0
    source: Location = Field(default_factory=Location)
    acquisition_provenance: "IdentityProvenance | None" = None


class IdentityProvenance(PlacementModel):
    """Pass server-issued acquisition proof without claiming caller-verified identity."""
    kind: Literal["new-upload", "legacy-occurrence"]
    acquisition_id: str = ""
    acquisition_ref: str = ""
    validation_ref: Pin
    source: str = ""
    scope: str = ""
    path: str = ""
    source_id: str = ""
    generation: str = ""
    original_unit_id: str = ""


class RegisterUnit(PlacementModel):
    """Propose a catalog unit without claiming server-verified identity or final placement."""
    unit_id: Pin
    unit_slug: Pin
    identity_ref: Pin
    identity_provenance: IdentityProvenance
    content_version: Pin
    member_revision: Revision = 1
    revision: Revision = 1
    boundary: Literal["independent", "atomic-package"]
    package_format: str = ""
    category: Category
    decision_ref: Pin
    members: Annotated[list[Member], Field(min_length=1, max_length=10000)]


class UnitEdit(PlacementModel):
    """Compare-and-swap selected catalog facts; omitted facts remain unchanged."""
    unit_id: Pin
    expected_revision: Revision
    expected_member_revision: Revision | None = None
    boundary: Literal["independent", "atomic-package"] | None = None
    category: Category | None = None
    package_format: str | None = None
    content_version: Pin | None = None
    members: Annotated[list[Member], Field(min_length=1, max_length=10000)] | None = None
    decision_ref: Pin


class PlanRequest(PlacementModel):
    """Pin a catalog snapshot and stable replay operation for placement or retain verification."""
    operation_id: Pin
    unit_id: Pin
    content_version: Pin
    member_revision: Revision
    expected_revision: Revision


class AdmissionRequest(PlacementModel):
    """Select exact completed placement proof for application processing only."""
    unit_id: Pin
    content_version: Pin
    member_revision: Revision
    receipt_id: Pin
    member_ids: Annotated[list[Pin], Field(min_length=1, max_length=10000)]
