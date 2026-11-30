"""S5's native Brain commit: Matt's P3 keeps and drops go through the Brain's own review route first (TASK-22).

Byline: Claude Code · Opus 5.5 · 2026-11-29. ``POST /v1/documents/{id}/review`` (``brain:admin``) is the only way a
held candidate reaches the Brain graph (fork ``docs/api.md`` § Hold-for-review). S5 sends one review per recorded
document that has a kept or dropped candidate, then reads the candidate audit view back and takes each kept
candidate's ``commitRef`` from it. A replay answer is not taken as proof: the readback decides. "Not now" candidates
are not listed, so they stay held. Matt's P3 corrections stay on the Analysis side; the Brain proposal is kept as
proposed (Brain corrections use UTF-16 offsets and a smaller field set).

The key is the Brain's review key ``BRAIN_COMMIT_KEY_FILE`` (``brain:admin``). Without it S5 refuses before any
Analysis write.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

from temporalio.exceptions import ApplicationError

COMMIT_KEY_ENV = "BRAIN_COMMIT_KEY_FILE"
COMMITTED = frozenset({"committed", "merged", "duplicate"})
MAX_LISTED = 2000  # the Brain review route's own bound on one decision's approve and reject lists


def commit_client(env: Mapping[str, str]) -> Any:
    """The Brain client holding the review key; refuse S5 when the key is not configured."""
    from server.temporal.package_brain_activities import BrainClient

    if not env.get(COMMIT_KEY_ENV, "").strip():
        raise ApplicationError(
            f"S5 needs the Brain review key ({COMMIT_KEY_ENV}, brain:admin) to commit the kept candidates natively",
            type="AnalysisPublishAwaitingBrainKey", non_retryable=True)
    return BrainClient.from_env(env, key_env=COMMIT_KEY_ENV)


def brain_decision_id(decision_id: str, document_id: str) -> str:
    """One deterministic Brain decision per P3 decision and document, so a retried S5 replays it."""
    value = f"{decision_id}/{document_id}"
    if len(value) > 128:
        raise ApplicationError("Brain review decision id exceeds 128 characters", type="AnalysisPublishInvalid",
                               non_retryable=True)
    return value


def commit_reviewed(brain: Any, decision_id: str, decided_by: str,
                    per_document: Mapping[str, tuple[list[str], list[str]]]) -> dict[str, dict[str, dict[str, Any]]]:
    """Commit each document's kept candidates and record its drops, then read every candidate's native outcome.

    Inputs: the review-key client, the P3 decision ID and decider, and ``{document_id: (kept_ids, dropped_ids)}``.
    Output: ``{document_id: {candidate_id: {status, commitRef}}}`` from the audit view after the reviews.
    Effects: one review POST per document with something listed (a repeat replays), one audit GET per document.
    """
    outcomes: dict[str, dict[str, dict[str, Any]]] = {}
    for document_id, (kept, dropped) in per_document.items():
        if len(kept) > MAX_LISTED or len(dropped) > MAX_LISTED:
            raise ApplicationError(f"Brain document {document_id} lists more than {MAX_LISTED} reviewed candidates",
                                   type="AnalysisPublishInvalid", non_retryable=True)
        path = f"/v1/documents/{quote(document_id, safe='')}"
        audit = {row.get("id"): row for row in (brain.get(path + "/candidates") or {}).get("candidates") or []}
        settled = lambda ids, statuses: [i for i in ids if (audit.get(i) or {}).get("status") not in statuses]  # noqa: E731
        approve, reject = settled(kept, COMMITTED), settled(dropped, {"rejected"})
        if approve or reject:
            body = {"decisionId": brain_decision_id(decision_id, document_id), "approve": approve, "reject": reject,
                    "decidedBy": decided_by}
            brain.review(document_id, body)
            audit = {row.get("id"): row for row in (brain.get(path + "/candidates") or {}).get("candidates") or []}
        outcomes[document_id] = {cid: {"status": (audit.get(cid) or {}).get("status"),
                                       "commitRef": (audit.get(cid) or {}).get("commitRef")} for cid in kept + dropped}
    return outcomes
