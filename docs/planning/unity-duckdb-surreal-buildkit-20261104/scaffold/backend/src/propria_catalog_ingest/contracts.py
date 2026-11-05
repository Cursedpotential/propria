"""Reference-only workflow values; reconcile with the operation contract in B1-B3."""
from dataclasses import dataclass


@dataclass(frozen=True)
class SourceScope:
    """An authorized source-root reference, never a credential or arbitrary server path."""

    root_id: str
    subpath: str
    provider: str = "auto"


@dataclass(frozen=True)
class BatchRef:
    """A published normalized generation; source bytes stay outside workflow history."""

    batch_id: str
    container_id: str
    membership_revision: str
    manifest_ref: str


@dataclass(frozen=True)
class ProjectionReceiptRef:
    """A separate Surreal projection receipt, not proof until independently read back."""

    batch_id: str
    receipt_ref: str


@dataclass(frozen=True)
class PlacementPlanRef:
    """A plan revision whose membership/source guards must be checked before copying."""

    plan_id: str
    plan_revision: str
    container_id: str
    membership_revision: str
