"""Describe exact source-to-workspace lookup without inventing source identity.

Inputs: current source selection and optional explicit candidate. Outputs: validated pins.
Effects: none; choose for workspace lookup independently of source preview/processing.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.types.source_inspection import SourceInspectionRequest

WorkspaceID = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:-]{1,256}$")]


class WorkspaceCandidate(BaseModel):
    """Pin an existing package occurrence; input/output are references, with no side effects."""

    model_config = ConfigDict(extra="forbid")
    unit_id: WorkspaceID
    revision: Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{0,18}$")]
    receipt_id: WorkspaceID
    member_id: Annotated[str, StringConstraints(min_length=1, max_length=1024)]


class WorkspaceSelectionRequest(BaseModel):
    """Carry a selected source and optional disambiguation; validation does not register it."""

    model_config = ConfigDict(extra="forbid")
    source: SourceInspectionRequest
    candidate: WorkspaceCandidate | None = None
