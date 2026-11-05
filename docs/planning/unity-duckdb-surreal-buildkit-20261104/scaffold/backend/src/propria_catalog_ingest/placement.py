"""Whole-container placement planning seam; never moves data on import or preview."""
from .contracts import PlacementPlanRef


def plan_placement(container_id: str, membership_revision: str) -> PlacementPlanRef:
    """Prepare a destination and collision report for one complete membership revision.

    Inputs: stable container ID and expected membership. Output: versioned plan reference.
    Intended effects: readonly source/destination checks and durable plan recording only.
    Choose before a separately scoped execution through the existing placement workflow.
    """
    # TODO(codex) [B4]: integrate existing placement resolve/copy/verify/finalize and aliases.
    # No source deletion implementation belongs in this scaffold.
    raise NotImplementedError("B4: guarded placement plan and authority adapter are not wired")
