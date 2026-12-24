"""Stage and publish one reviewed observation from a completed SMS discourse run."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from server.analysis.chat_claim_runs import SAVE_CANDIDATES, analysis_connection, key
from server.analysis.message_discourse import DISCOURSE_RECIPE, DiscourseReceipt, pin_discourse_run
from server.analysis.message_revisions import MESSAGE_PIN, MESSAGE_SOURCE_VERSION
from server.analysis.message_sentiment import Selection, read_selection
from server.temporal.package_analysis_projection import _checked_query, datetime_value, record_id, ref

KIND = "behavior_observation"
SOURCE_KIND = "human_messaging"
LIMITATION = "This observation describes one recorded exchange. It does not establish motive or factual truth."


def _read_turns(db, ids: list[str]) -> list[dict]:
    bindings = {f"m{i}": value for i, value in enumerate(ids)}
    records = ", ".join(f"type::record($m{i})" for i in range(len(ids)))
    return db.query(
        "SELECT id, <string>id AS source_id, <string>raw AS raw_id, <string>sender AS actor, sender.ref_rev AS actor_revision, "
        "sender.name AS speaker, direction, <string>thread AS thread_id, body, date, <string>date AS said_at, "
        f"{MESSAGE_SOURCE_VERSION} AS source_version, "
        f"{MESSAGE_PIN} AS revision FROM [{records}] WHERE raw.id != NONE ORDER BY date, id",
        bindings,
    ).first()


def verify_message_stretch(candidate: dict, *, worker: bool = False) -> list[dict]:
    """Return the exact saved turns or fail before any review decision is published."""
    pins = candidate["payload"]["message_pins"]
    with analysis_connection(worker=worker) as db:
        turns = _read_turns(db, [pin["id"] for pin in pins])
    if ([_turn_pin(turn) for turn in turns] != pins or len(turns) < 2
            or any(turn["thread_id"] != candidate["payload"]["thread_id"] for turn in turns)
            or [(turn["body"], 0, len(turn["body"] or "")) for turn in turns]
            != [(anchor["exact_text"], anchor["cp_start"], anchor["cp_end"]) for anchor in candidate["anchors"]]):
        raise ValueError("The saved stretch no longer matches its exact messages")
    return turns


def _turn_pin(turn: dict) -> dict:
    return {"id": turn["source_id"], "raw_id": turn["raw_id"],
            "revision": turn["revision"], "source_version": turn.get("source_version"),
            "actor": turn["actor"], "actor_revision": turn.get("actor_revision")}


def stage_message_stretch(
    receipt: DiscourseReceipt, claim_id: str | None, anchor_id: str, revision: str, *,
    stretch_start: int | None = None, matter_id: UUID | None = None, approved_by: str | None = None,
) -> str:
    """Stage a completed, explicitly scoped stretch without asserting that its description is true."""
    if (claim_id is None) == (matter_id is None):
        raise ValueError("Provide a comparison or an explicitly approved matter, not both")
    standalone = matter_id is not None
    matter = None
    if standalone:
        if not approved_by:
            raise ValueError("Owner must approve the standalone source scope")
        from server.case_management.service import get_matter

        matter = str(get_matter(matter_id).id)

    if receipt.recipe != DISCOURSE_RECIPE:
        raise ValueError("Start current conversation analysis to stage a review")
    ids = [source.message_id for source in receipt.inputs]
    if (standalone or stretch_start is None) and anchor_id not in ids:
        raise ValueError("The cited message is outside this run")
    selected = read_selection(Selection(message_ids=ids))
    if pin_discourse_run(selected, receipt.model, receipt.decision_model, receipt.applied_rule, receipt.providers)["run_id"] != receipt.run_id:
        raise ValueError("The completed run no longer matches its source")
    position = ids.index(anchor_id) + 1 if stretch_start is None else stretch_start
    stretches = [stretch for chunk in receipt.chunks for stretch in chunk.stretches
                 if (stretch.start == position if stretch_start is not None else stretch.start <= position <= stretch.end)]
    if len(stretches) != 1:
        raise ValueError("This run does not contain one matching stretch")
    stretch = stretches[0]
    stretch_ids = ids[stretch.start - 1:stretch.end]
    if standalone and anchor_id not in stretch_ids:
        raise ValueError("The cited message is outside the chosen stretch")
    selected_id = anchor_id if standalone or stretch_start is None else stretch_ids[0]
    scope_key = ["owner-selected-matter", matter, selected_id] if standalone else [claim_id]
    stage_key = key([receipt.run_id, stretch.start, stretch.end, *scope_key])
    run = record_id("processing_run", stage_key)
    stamp = datetime_value(datetime.now(UTC))
    with analysis_connection() as db:
        if not standalone:
            from server.analysis.claim_assessment import read_assessment

            assessment = read_assessment(db, claim_id)
            if not assessment or not any(message["source_id"] == anchor_id and message["revision"] == revision
                                         and message["thread_id"] == receipt.thread_id
                                         for message in assessment["messages"]):
                raise ValueError("The source conversation does not match a pinned message in this comparison")
            matter = db.query("SELECT VALUE matter_ref FROM ONLY $record",
                              {"record": record_id("analysis_candidate", claim_id)}).first()
        turns = _read_turns(db, stretch_ids)
        original = {row["message_id"]: row for row in selected}
        if (not matter or [turn["source_id"] for turn in turns] != stretch_ids or len(turns) < 2
                or any(turn["thread_id"] != receipt.thread_id or not turn.get("body")
                       or not turn.get("source_version") or not turn.get("actor_revision")
                       or turn["body"] != original[turn["source_id"]]["body"]
                       or turn["raw_id"] != original[turn["source_id"]]["raw_id"]
                       or turn.get("source_version") != original[turn["source_id"]].get("source_version")
                       for turn in turns)
                or ((standalone or stretch_start is None) and not any(turn["source_id"] == anchor_id and turn["revision"] == revision
                                                      for turn in turns))):
            raise ValueError("The saved stretch changed while reopening its input turns")
        pins = [_turn_pin(turn) for turn in turns]
        anchors = [{"source": turn["id"], "conversation_id": receipt.thread_id,
                    "cp_start": 0, "cp_end": len(turn["body"]), "exact_text": turn["body"],
                    "locator": turn["raw_id"], "version_id": turn.get("source_version")}
                   for turn in turns]
        refs = [ref("analysis/main", pin["id"], pin["revision"]) for pin in pins]
        run_content = {
            "started_at": stamp, "completed_at": stamp, "outcome": "completed",
            "coverage": {"search_or_selection_method": receipt.recipe, "included_source_refs": refs,
                         "failed_source_refs": [], "omitted_source_refs": [], "limitations": [LIMITATION]},
            "processing_identity": {"run_id": receipt.run_id, "idempotency_key": stage_key,
                                    "recipe_version": receipt.recipe, "input_snapshot": refs[0]},
        }
        content = {
            "extraction_run_id": receipt.run_id, "processing_run": run, "matter_ref": matter,
            "source_kind": SOURCE_KIND, "source_role": "human", "candidate_type": KIND,
            "statement": stretch.description, "exact_text": turns[stretch_ids.index(selected_id)]["body"],
            "status": "pending", "anchors": anchors,
            "payload": {"message_pins": pins, "thread_id": receipt.thread_id, "selected_id": selected_id,
                        "analysis": stretch.model_dump(),
                        "recipe": receipt.recipe, "segmentation_model": receipt.model,
                        "decision_model": receipt.decision_model, "input_cutoff": receipt.cutoff},
            "provenance": {"origin": "ai_proposal", "author": receipt.model, "model_name": receipt.decision_model,
                           "recipe_version": receipt.recipe, "run": receipt.run_id},
        }
        if standalone:
            content["payload"]["scope_approval"] = {"matter_id": matter, "approved_by": approved_by,
                                                     "selection_run": receipt.run_id}
        else:
            content["payload"]["comparison_candidate"] = claim_id
        _checked_query(db, SAVE_CANDIDATES, {"run": run, "receipt": run_content, "message_pins": pins,
                     "candidates": [{"id": record_id("analysis_candidate", stage_key), "content": content}]})
        stored = db.query("SELECT payload FROM ONLY $candidate", {"candidate": record_id("analysis_candidate", stage_key)}).first()
        if not stored or any(stored["payload"].get(field) != value for field, value in content["payload"].items()):
            raise ValueError("This stretch is already staged with different source scope or anchor")
    return stage_key


def message_stretch_publication(candidate: dict, candidate_id: str, moment: datetime, decision, edit: str | None) -> dict:
    """Parameters for the existing atomic disposition transaction and revision writer."""
    turns = verify_message_stretch(candidate, worker=True)
    pins = candidate["payload"]["message_pins"]
    refs = [ref("analysis/main", pin["id"], pin["revision"]) for pin in pins]
    target = record_id(KIND, candidate_id)
    snapshot = record_id("knowledge_snapshot", candidate_id)
    revision = record_id("item_revision", [target, 2 if edit is not None else 1])
    actors = {(turn["actor"], turn["actor_revision"]):
              ref("analysis/main", turn["actor"], str(turn["actor_revision"])) for turn in turns}
    anchor = next(turn for turn in turns if turn["source_id"] == candidate["payload"]["selected_id"])
    content = {
        "matter_ref": candidate["matter_ref"], "anchors": candidate["anchors"], "source_role": "human",
        "described_conduct": candidate["statement"], "knowledge_basis": "recorded_communication",
        "account_statement_refs": refs, "source_span_refs": refs, "input_revision_refs": refs,
        "author_ref": actors[(anchor["actor"], anchor["actor_revision"])], "actor_refs": list(actors.values()),
        "occurred": {"precision": "unknown"}, "occurred_stated": {"precision": "unknown"},
        "knowledge_snapshot_ref": ref("analysis/main", str(snapshot), candidate_id),
        "run_ref": ref("analysis/main", str(candidate["processing_run"]), candidate["payload"]["recipe"]),
        "provenance": candidate["provenance"], "rev": 1, "stage": "analysis", "review_state": "reviewed",
        "kept": decision, "uncertainties": [LIMITATION],
    }
    prior = None
    if edit is not None:
        prior = {**content, "stage": "context", "review_state": "candidate", "kept": None}
        content.update(described_conduct=edit, rev=2)
    return {"claim": target, "revision": revision, "snapshot": snapshot, "claim_content": content, "item_table": KIND,
            "people": [], "related": None,
            "prior_revision": record_id("item_revision", [target, 1]) if prior else None, "prior_content": prior,
            "snapshot_content": {"as_of": datetime_value(moment), "generations": [],
                                 "included": [pin["id"] for pin in pins], "limitations": [LIMITATION]}}
