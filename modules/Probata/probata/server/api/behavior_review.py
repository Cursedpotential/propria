"""Run the shared specialist models on an exact, already reviewed SMS stretch."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel

from server.analysis.chat_claim_runs import analysis_connection, key
from server.analysis.message_revisions import CHECK_MESSAGE_PINS
from server.analysis.message_stretch_review import KIND, SOURCE_KIND, verify_message_stretch
from server.decider import Decider, require_decider
from server.temporal.package_analysis_projection import _checked_query, record_id

Owner = Annotated[Decider, Depends(require_decider)]
CandidateId = Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")]
_RUN_LOCK = Lock()


class HeadReceipt(BaseModel):
    model: str
    revision: str
    calibrated: bool
    precision: str | None = None
    onnx_sha256: str | None = None
    weights_sha256: str | None = None
    label_source: str | None = None
    scores: dict[str, float] | None = None
    regression: float | None = None
    abstain: str | None = None
    error: str | None = None


class TurnReceipt(BaseModel):
    source_id: str
    source_version: str
    revision: str
    cp_start: int
    cp_end: int
    lexical_hints: list[str]
    models: dict[str, HeadReceipt]


class GateReceipt(BaseModel):
    candidate_type: str
    anchored: bool
    disposition: str
    reason: str


class SpecialistReceipt(BaseModel):
    run_id: str
    observation_revision: int
    reviewed_description: str
    completed_at: datetime
    turns: list[TurnReceipt]
    gates: list[GateReceipt]


class SpecialistReview(BaseModel):
    receipt: SpecialistReceipt | None = None


def _review(candidate_id: str) -> tuple[dict, dict]:
    with analysis_connection() as db:
        row = db.query("SELECT * FROM ONLY $candidate", {
            "candidate": record_id("analysis_candidate", candidate_id),
        }).first()
        if not row or row["source_kind"] != SOURCE_KIND or row["candidate_type"] != KIND:
            raise HTTPException(404, "SMS review unavailable")
        target = row.get("published_target")
        if row["status"] not in {"accepted", "edited"} or not target:
            raise HTTPException(409, "Open a reviewed SMS observation before running specialists")
        observation = db.query(
            "SELECT rev, described_conduct FROM ONLY $target "
            "WHERE kept = $decision AND review_state = 'reviewed'",
            {"target": target, "decision": row["decision"]},
        ).first()
    if not observation:
        raise HTTPException(409, "The reviewed observation changed")
    return row, observation


def _turns(row: dict) -> list[dict]:
    try:
        return verify_message_stretch(row)
    except ValueError as exc:
        raise HTTPException(409, "The stored SMS source changed. Reopen the observation.") from exc


def _saved(row: dict, observation: dict, turns: list[dict]) -> SpecialistReceipt | None:
    raw = row["payload"].get("specialist_receipt")
    if raw is None:
        return None
    receipt = SpecialistReceipt.model_validate(raw)
    if (receipt.observation_revision != observation["rev"]
            or receipt.reviewed_description != observation["described_conduct"]
            or [(t.source_id, t.revision, t.source_version, t.cp_start, t.cp_end) for t in receipt.turns]
            != [(t["source_id"], t["revision"], t["source_version"], 0, len(t["body"])) for t in turns]):
        raise HTTPException(409, "The saved model receipt no longer matches the reviewed source")
    return receipt


def _read(candidate_id: str) -> SpecialistReview:
    row, observation = _review(candidate_id)
    if row["payload"].get("specialist_receipt") is None:
        return SpecialistReview()
    return SpecialistReview(receipt=_saved(row, observation, _turns(row)))


def _persist(row: dict, observation: dict, receipt: SpecialistReceipt, actor: Decider):
    with analysis_connection() as db:
        try:
            _checked_query(db, f"""
BEGIN TRANSACTION;
LET $now_target = SELECT VALUE published_target FROM ONLY $candidate;
IF $now_target != $target {{ THROW 'review_changed'; }};
LET $current = SELECT VALUE id FROM ONLY $target
    WHERE rev = $revision AND kept = $decision AND review_state = 'reviewed';
IF $current = NONE {{ THROW 'review_changed'; }};
{CHECK_MESSAGE_PINS}
UPDATE ONLY $candidate SET payload.specialist_receipt = $receipt
    WHERE status IN ['accepted', 'edited'] AND payload.specialist_receipt = NONE;
COMMIT TRANSACTION;
""", {"candidate": row["id"], "target": row["published_target"], "revision": observation["rev"],
      "decision": row["decision"], "message_pins": row["payload"]["message_pins"],
      "receipt": {**receipt.model_dump(mode="json"), "requested_by": actor.principal or actor.subject}})
        except RuntimeError as exc:
            raise HTTPException(409, "The review changed during specialist inference. Reopen its source.") from exc


def _run(candidate_id: str, actor: Decider) -> SpecialistReview:
    from server.analysis.behavioral.native import score_page
    from server.analysis.behavioral.ontology_gates import DECEPTION, GASLIGHTING, gate_negative_claim
    from server.analysis.behavioral.pipeline import load_lexicon, run_lexical_layer

    with _RUN_LOCK:
        row, observation = _review(candidate_id)
        turns = _turns(row)
        existing = _saved(row, observation, turns)
        if existing is not None:
            return SpecialistReview(receipt=existing)
        if len(turns) > 32:
            raise HTTPException(422, "Choose a reviewed stretch of at most 32 turns")
        try:
            outputs = score_page(
                [{"body": t["body"], "direction": t["direction"]} for t in turns],
                observation["described_conduct"],
            )
        except (KeyError, OSError, ValueError) as exc:
            raise HTTPException(503, "The pinned specialist bundle is unavailable") from exc
        if not any(head.get("scores") or head.get("regression") is not None
                   for heads in outputs for head in heads.values()):
            raise HTTPException(503, "The pinned models returned no scores")
        lexicon = load_lexicon()
        receipts = [
            TurnReceipt(source_id=t["source_id"], source_version=t["source_version"], revision=t["revision"],
                        cp_start=0, cp_end=len(t["body"]), lexical_hints=run_lexical_layer(t["body"], lexicon),
                        models={name: HeadReceipt.model_validate(result) for name, result in outputs_for_turn.items()})
            for t, outputs_for_turn in zip(turns, outputs, strict=True)
        ]
        # This bounded review has no qualified contradiction anchor. The
        # ontology gates run without treating head scores as anchor evidence.
        gates = [
            GateReceipt.model_validate(gate_negative_claim(kind, anchor_scope="1",
                                                          contradiction_anchor_refs=[]).model_dump())
            for kind in (GASLIGHTING, DECEPTION)
        ]
        receipt = SpecialistReceipt(
            run_id=key([candidate_id, observation["rev"], row["payload"]["message_pins"],
                        [{name: [m.model, m.revision, m.precision, m.onnx_sha256, m.weights_sha256,
                                 m.label_source, sorted(m.scores or {}) if m.label_source else None]
                          for name, m in t.models.items()} for t in receipts]]),
            observation_revision=observation["rev"], reviewed_description=observation["described_conduct"],
            completed_at=datetime.now(UTC), turns=receipts, gates=gates,
        )
        _persist(row, observation, receipt, actor)
        return _read(candidate_id)


def behavior_review_router() -> APIRouter:
    router = APIRouter(prefix="/v1/analysis/behavior", tags=["behavior-review"])

    @router.get("/stretch-reviews/{candidate_id}", operation_id="readSmsSpecialistReview")
    async def read_specialists(candidate_id: CandidateId, actor: Owner) -> SpecialistReview:
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot read real specialist reviews")
        return await asyncio.to_thread(_read, candidate_id)

    @router.post("/stretch-reviews/{candidate_id}", operation_id="runSmsSpecialistReview")
    async def run_specialists(candidate_id: CandidateId, actor: Owner) -> SpecialistReview:
        if actor.is_test:
            raise HTTPException(403, "The test caller cannot run specialists on real reviews")
        return await asyncio.to_thread(_run, candidate_id, actor)

    return router
