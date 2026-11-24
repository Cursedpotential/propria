"""Bind Brain-native outcomes to exact approved publication records."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from server.contracts.intermediate_graph import StrictModel, Text

from .committed_publication import PublicationHold, PublicationKeep


class BrainRelationshipReceipt(StrictModel):
    """One explicit resolver relationship and its stable readback reference."""

    kind: Literal["contradiction", "corroboration", "supersession"]
    readback_ref: Text
    subject_commit_ref: Text
    object_commit_ref: Text
    reason: Text | None = None


class BrainOutcomeReceipt(StrictModel):
    """Normalized adapter input from Brain's applied owner decision readback."""

    decision_id: Text
    candidate_id: Text
    commit_ref: Text
    selected_outcome: Literal["keep_both", "replace", "append", "add"]
    relationships: tuple[BrainRelationshipReceipt, ...]


@dataclass(frozen=True)
class BoundBrainRelationship:
    receipt: BrainRelationshipReceipt
    subject: PublicationKeep
    object: PublicationKeep


@dataclass(frozen=True)
class ReviewedBrainOutcome:
    receipt: BrainOutcomeReceipt
    primary: PublicationKeep
    relationships: tuple[BoundBrainRelationship, ...]


def filter_reviewed_brain_outcome(
    *,
    receipt: BrainOutcomeReceipt,
    primary: PublicationKeep,
    resolved_keeps: Mapping[str, PublicationKeep],
) -> ReviewedBrainOutcome | PublicationHold:
    """Preserve the explicit owner choice and bind every returned relationship.

    The caller supplies a normalized applied decision receipt from the Brain
    adapter and authorized records accepted by the committed publication filter.
    Relationships are bound by commitRef and retain each exact revision and
    original span through its PublicationKeep. No outcome is inferred.
    """
    if (receipt.decision_id, receipt.candidate_id, receipt.commit_ref) != (
        primary.decision_id, primary.candidate_id, primary.committed_id,
    ):
        return PublicationHold(primary.candidate_id, "Brain outcome does not bind the approved decision and commitRef")

    relationships: list[BoundBrainRelationship] = []
    for relation in receipt.relationships:
        subject_ref, object_ref = relation.subject_commit_ref, relation.object_commit_ref
        if subject_ref == object_ref or receipt.commit_ref not in (subject_ref, object_ref):
            return PublicationHold(primary.candidate_id, "Brain relationship has no distinct pair for this commitRef")
        subject = primary if subject_ref == receipt.commit_ref else resolved_keeps.get(subject_ref)
        object_keep = primary if object_ref == receipt.commit_ref else resolved_keeps.get(object_ref)
        if (
            subject is None or object_keep is None
            or (subject.committed_id, object_keep.committed_id) != (subject_ref, object_ref)
            or subject.record.item_id == object_keep.record.item_id
            or subject.record.matter_ref != object_keep.record.matter_ref
        ):
            return PublicationHold(primary.candidate_id, "Brain relationship lacks two exact authorized Analysis pins")
        relationships.append(BoundBrainRelationship(relation, subject, object_keep))

    return ReviewedBrainOutcome(receipt, primary, tuple(relationships))
