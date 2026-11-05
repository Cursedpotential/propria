"""Streaming parser and durable publication seam; no data writes in the scaffold."""
from .contracts import BatchRef


def normalize_and_publish(run_id: str, membership_revision: str) -> BatchRef:
    """Normalize a pinned package revision and publish one complete durable batch.

    Inputs: durable run and membership references. Output: completed manifest reference.
    Intended effects: native source reads, versioned Delta writes, operational receipt.
    Choose after discovery; attachment gaps remain metadata and do not hide usable context.
    """
    # TODO(codex) [B2]: stream existing native parsers; preserve branches, parts, occurrences.
    # Resolve attachments, reconcile lost acknowledgements, then publish/read back the manifest.
    raise NotImplementedError("B2: streaming normalization and batch publication are not wired")
