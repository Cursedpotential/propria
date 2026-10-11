"""Exact ordinary-source placement transport, independent of case enrollment.

Inputs: catalog identities and native member pins. Outputs: shared backend records.
Effects: none. Choose these over legacy local source-unit marks for G01–G07.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Pin = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]
Category = Literal["social", "sms", "calls", "email", "screenshots", "photos", "video", "audio", "geospatial", "financial", "public-record", "documents", "exports"]


class PlacementModel(BaseModel):
    """Reject unknown placement inputs; outputs are exact shared service fields."""
    model_config = ConfigDict(extra="forbid")


class Location(PlacementModel):
    """Pin provider coordinates and retained version; no I/O or identity inference."""
    provider: Pin
    bucket: str = ""
    key: Pin
    version_id: str


class Member(PlacementModel):
    """Keep native member identity, required status and exact original pin together."""
    member_id: Pin
    native_path: Pin
    required: bool
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    bytes: Annotated[int, Field(ge=0)]
    source: Location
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
    member_revision: Annotated[int, Field(ge=1)] = 1
    revision: Annotated[int, Field(ge=1)] = 1
    boundary: Literal["independent_source", "atomic_package"]
    package_format: str = ""
    category: Category
    decision_ref: Pin
    members: Annotated[list[Member], Field(min_length=1, max_length=10000)]


class UnitEdit(PlacementModel):
    """Compare-and-swap selected catalog facts; omitted facts remain unchanged."""
    unit_id: Pin
    expected_revision: Annotated[int, Field(ge=1)]
    expected_member_revision: Annotated[int, Field(ge=1)] | None = None
    boundary: Literal["independent_source", "atomic_package"] | None = None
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
    member_revision: Annotated[int, Field(ge=1)]
    expected_revision: Annotated[int, Field(ge=1)]


class AdmissionRequest(PlacementModel):
    """Select exact completed placement proof for application processing only."""
    unit_id: Pin
    content_version: Pin
    member_revision: Annotated[int, Field(ge=1)]
    receipt_id: Pin
    member_ids: Annotated[list[Pin], Field(min_length=1, max_length=10000)]
