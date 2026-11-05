"""Surreal projection seam consuming completed normalized generations only."""
from .contracts import BatchRef, ProjectionReceiptRef


def project_to_surreal(batch: BatchRef) -> ProjectionReceiptRef:
    """Apply a published batch with resumable deterministic record and edge keys.

    Input: manifest reference. Output: independently verified projection receipt reference.
    Intended effects: Surreal writes/readback and operational checkpoint updates.
    Choose for serving/graph projection; never reparse originals just to change embeddings.
    """
    # TODO(codex) [B3]: read selected table generations; upsert bounded pages and source links.
    # Preserve owner annotations separately; no exactly-once delivery assumption.
    raise NotImplementedError("B3: Surreal projection, checkpoint, and readback are not wired")
