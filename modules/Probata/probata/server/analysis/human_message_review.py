"""Owner-scoped human typed previews and P3 publication on the existing candidate store."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from server.analysis.chat_claim_runs import SAVE_CANDIDATES, analysis_connection, key
from server.analysis.human_message_extraction import RECIPE, message_window, preview_message_readings, said_at
from server.analysis.message_stretch_review import SOURCE_KIND, _read_turns, _turn_pin
from server.temporal.package_analysis_projection import _checked_query, datetime_value, record_id, ref

WORKFLOW = "PreviewHumanMessageReadings"
RUN_PREFIX = "human-message-preview-"
TYPES = {"assertion", "event_candidate"}
LIMITATION = "An attributed communication is not proof that a reported event occurred."


def _request_id(request):
    return RUN_PREFIX + key({k: v for k, v in request.items() if k != "run_id"})


def prepare_preview(ids: list[str], matter_id: UUID, approved_by: str, tasks: dict) -> dict:
    """Explicit owner source-scope approval precedes the bounded model preview."""
    from server.case_management.service import get_matter

    if not approved_by or not 2 <= len(ids) <= 32 or len(set(ids)) != len(ids):
        raise ValueError("Approve a unique bounded message selection first")
    matter = str(get_matter(matter_id).id)
    with analysis_connection() as db:
        turns = _read_turns(db, ids)
    if {turn["source_id"] for turn in turns} != set(ids):
        raise ValueError("A selected source is unavailable")
    message_window(turns)
    request = {
        "recipe": RECIPE,
        "matter_id": matter,
        "approved_by": approved_by,
        "thread_id": turns[0]["thread_id"],
        "message_pins": [_turn_pin(turn) for turn in turns],
        "tasks": tasks,
    }
    request["run_id"] = _request_id(request)
    return request


def _exact_turns(db, request):
    pins = request["message_pins"]
    turns = _read_turns(db, [pin["id"] for pin in pins])
    if [_turn_pin(turn) for turn in turns] != pins or any(turn["thread_id"] != request["thread_id"] for turn in turns):
        raise ValueError("The approved source selection changed")
    message_window(turns)
    return turns


def _compact(data):
    """No original source text or model-created prose in Temporal history."""
    if isinstance(data, list):
        return [_compact(value) for value in data]
    if isinstance(data, dict):
        # Surreal omits NONE-valued optional object members. Preserve the same canonical
        # shape across Temporal, candidate persistence and exact readback.
        return {
            key: _compact(value)
            for key, value in data.items()
            if key not in {"exact_text", "statement"} and value is not None
        }
    return data


def preview_activity(request: dict) -> dict:
    if (
        request.get("recipe") != RECIPE
        or not request.get("approved_by")
        or request.get("run_id") != _request_id(request)
    ):
        raise ValueError("Unapproved or changed human preview request")
    with analysis_connection(worker=True) as db:
        turns = _exact_turns(db, request)
    result = preview_message_readings(turns, request["tasks"])
    return {"request": request, **_compact(result)}


def _restore(data, by_id):
    if isinstance(data, list):
        return [_restore(value, by_id) for value in data]
    if not isinstance(data, dict):
        return data
    result = {field: _restore(value, by_id) for field, value in data.items()}
    if "source_id" in data and "cp_start" in data:
        turn = by_id.get(data["source_id"])
        if (
            not turn
            or any(data.get(field) != value for field, value in _turn_pin(turn).items() if field != "id")
            or data.get("said_at") != said_at(turn)
        ):
            raise ValueError("The preview source pin changed")
        left, right = data["cp_start"], data["cp_end"]
        if type(left) is not int or type(right) is not int or not 0 <= left < right <= len(turn["body"] or ""):
            raise ValueError("The preview source span changed")
        result["exact_text"] = turn["body"][left:right]
    return result


def _spans(data):
    if isinstance(data, list):
        for value in data:
            yield from _spans(value)
    elif isinstance(data, dict):
        if "source_id" in data and "cp_start" in data:
            yield data
        else:
            for value in data.values():
                yield from _spans(value)


def _anchors(preview, turns):
    by_id = {turn["source_id"]: turn for turn in turns}
    result = {}
    for span in _spans(preview):
        turn = by_id[span["source_id"]]
        result[(span["source_id"], span["cp_start"], span["cp_end"])] = {
            "source": turn["id"],
            "conversation_id": turn["thread_id"],
            "cp_start": span["cp_start"],
            "cp_end": span["cp_end"],
            "exact_text": span["exact_text"],
            "locator": turn["raw_id"],
            "version_id": turn["source_version"],
        }
    return list(result.values())


def reopen_preview(receipt: dict) -> dict:
    request = receipt["request"]
    if request.get("run_id") != _request_id(request):
        raise ValueError("The preview request changed")
    with analysis_connection() as db:
        turns = _exact_turns(db, request)
    by_id = {turn["source_id"]: turn for turn in turns}
    candidates = []
    for candidate in receipt["candidates"]:
        restored = _restore(candidate, by_id)
        restored["statement"] = restored["anchor"]["exact_text"]
        candidates.append(restored)
    return {**receipt, "candidates": candidates}


def stage_preview(receipt: dict, preview_ids: list[str], approved_by: str) -> list[str]:
    """Only explicitly selected preview items become pending, never published automatically."""
    if not approved_by or not preview_ids or len(set(preview_ids)) != len(preview_ids):
        raise ValueError("Choose distinct preview items and approve their source scope")
    request = receipt["request"]
    if request.get("run_id") != _request_id(request):
        raise ValueError("The preview request changed")
    from server.case_management.service import get_matter

    if str(get_matter(UUID(request["matter_id"])).id) != request["matter_id"]:
        raise ValueError("The selected matter changed")
    selected = {
        candidate["preview_id"]: candidate
        for candidate in receipt["candidates"]
        if candidate["preview_id"] in preview_ids
    }
    if set(selected) != set(preview_ids) or any(p["candidate_type"] not in TYPES for p in selected.values()):
        raise ValueError("Choose supported claim or event previews")
    batch = key([request["run_id"], sorted(preview_ids)])
    run = record_id("processing_run", batch)
    moment = datetime_value(datetime.now(UTC))
    candidate_keys = []
    with analysis_connection() as db:
        turns = _exact_turns(db, request)
        by_id = {turn["source_id"]: turn for turn in turns}
        refs = [ref("analysis/main", pin["id"], pin["revision"]) for pin in request["message_pins"]]
        candidates = []
        for pid in sorted(selected):
            proposal = _restore(selected[pid], by_id)
            anchor = proposal["anchor"]
            cid = key([request["run_id"], pid])
            candidate_keys.append(cid)
            content = {
                "extraction_run_id": request["run_id"],
                "processing_run": run,
                "matter_ref": request["matter_id"],
                "source_kind": SOURCE_KIND,
                "source_role": "human",
                "candidate_type": proposal["candidate_type"],
                "status": "pending",
                "statement": anchor["exact_text"],
                "exact_text": anchor["exact_text"],
                "anchors": _anchors(proposal, turns),
                "payload": {
                    "message_pins": request["message_pins"],
                    "thread_id": request["thread_id"],
                    "selected_id": anchor["source_id"],
                    "typed_preview": proposal,
                    "scope_approval": {"approved_by": approved_by, "preview_run": request["run_id"]},
                    "recipe": RECIPE,
                    "reading": proposal["reading"],
                },
                "provenance": {
                    "origin": "ai_proposal",
                    "author": RECIPE,
                    "run": request["run_id"],
                    "recipe_version": RECIPE,
                    "model_name": request["tasks"]["extraction"]["model"],
                },
            }
            candidates.append({"id": record_id("analysis_candidate", cid), "content": content})
        run_content = {
            "started_at": moment,
            "completed_at": moment,
            "outcome": "completed",
            "coverage": {
                "search_or_selection_method": RECIPE,
                "included_source_refs": refs,
                "failed_source_refs": [],
                "omitted_source_refs": [],
                "limitations": [LIMITATION],
            },
            "processing_identity": {
                "run_id": request["run_id"],
                "idempotency_key": batch,
                "recipe_version": RECIPE,
                "input_snapshot": refs[0],
            },
        }
        _checked_query(
            db,
            SAVE_CANDIDATES,
            {"run": run, "receipt": run_content, "message_pins": request["message_pins"], "candidates": candidates},
        )
        for item in candidates:
            saved = db.query(
                "SELECT matter_ref, payload, candidate_type FROM ONLY $candidate", {"candidate": item["id"]}
            ).first()
            content = item["content"]
            if (
                not saved
                or saved["matter_ref"] != content["matter_ref"]
                or saved["candidate_type"] != content["candidate_type"]
                or saved["payload"]["typed_preview"] != content["payload"]["typed_preview"]
                or saved["payload"]["message_pins"] != content["payload"]["message_pins"]
            ):
                raise ValueError("A staged reading no longer matches its approved source")
    return candidate_keys


def verify_typed_message(candidate: dict, *, worker=False) -> list[dict]:
    payload = candidate["payload"]
    if (
        candidate["source_kind"] != SOURCE_KIND
        or candidate["candidate_type"] not in TYPES
        or payload.get("recipe") != RECIPE
    ):
        raise ValueError("Unsupported typed human review")
    with analysis_connection(worker=worker) as db:
        turns = _exact_turns(db, payload)
    preview = _restore(payload["typed_preview"], {turn["source_id"]: turn for turn in turns})
    expected = _anchors(preview, turns)
    actual = [{field: anchor.get(field) for field in exact} for anchor, exact in zip(candidate["anchors"], expected)]
    if (
        preview != payload["typed_preview"]
        or preview["anchor"]["exact_text"] != candidate["exact_text"]
        or len(candidate["anchors"]) != len(expected)
        or actual != expected
    ):
        raise ValueError("The approved typed source no longer matches the recorded message span")
    return turns


def typed_message_publication(candidate: dict, cid: str, moment: datetime, decision, edit: str | None) -> dict:
    """Apply existing P3 transaction parameters to source-pinned claims or unresolved events."""
    verify_typed_message(candidate, worker=True)
    payload = candidate["payload"]
    preview = payload["typed_preview"]
    anchor = preview["anchor"]
    pins = payload["message_pins"]
    refs = [ref("analysis/main", pin["id"], pin["revision"]) for pin in pins]
    source = ref("analysis/main", anchor["source_id"], anchor["revision"])
    table = "claim" if candidate["candidate_type"] == "assertion" else "event"
    target = record_id(table, cid)
    snapshot = record_id("knowledge_snapshot", cid)
    times = [time for time in preview["times"] if time["clock"] == "occurrence"]
    stated = {"precision": "unknown"}
    if len(times) == 1:
        stated = {
            "precision": "unknown",
            "stated_words": times[0]["source"]["exact_text"],
            "basis": "Unresolved source time wording",
        }
    content = {
        "matter_ref": candidate["matter_ref"],
        "anchors": candidate["anchors"],
        "source_role": "human",
        "author_ref": ref("analysis/main", anchor["actor"], str(anchor["actor_revision"])),
        "said_at": datetime_value(anchor["said_at"]),
        "said_at_source": "Exact normalized message timestamp",
        "occurred": {"precision": "unknown"},
        "occurred_stated": stated,
        "unresolved_time": [time["source"]["exact_text"] for time in times],
        "knowledge_snapshot_ref": ref("analysis/main", str(snapshot), cid),
        "source_span_refs": refs,
        "statement_time_refs": [source],
        "input_revision_refs": refs,
        "run_ref": ref("analysis/main", str(candidate["processing_run"]), RECIPE),
        "provenance": candidate["provenance"],
        "rev": 1,
        "stage": "analysis",
        "review_state": "reviewed",
        "kept": decision,
        "uncertainties": [LIMITATION],
    }
    if table == "claim":
        form = preview["form"]
        basis = preview["knowledge_basis"]
        content.update(
            quote=candidate["exact_text"],
            proposition=candidate["statement"],
            kind_label="claim",
            statement_kind=form if form in {"observation", "allegation", "admission", "denial"} else "assertion",
            stance="uncertain",
            knowledge_basis=basis if basis in {"firsthand", "reported"} else "unknown",
            attribution_note="Message author is the reporter; preserve quoted-speaker uncertainty",
            statement_source_relation="reports" if form == "reported_statement" else "asserts",
        )
    else:
        content.update(description=candidate["statement"], resolution_state="unresolved")
    prior = None
    if edit is not None:
        prior = {**content, "stage": "context", "review_state": "candidate", "kept": None}
        content.update({"proposition" if table == "claim" else "description": edit, "rev": 2})
    return {
        "claim": target,
        "revision": record_id("item_revision", [target, content["rev"]]),
        "snapshot": snapshot,
        "claim_content": content,
        "item_table": table,
        "people": [],
        "related": None,
        "prior_revision": record_id("item_revision", [target, 1]) if prior else None,
        "prior_content": prior,
        "snapshot_content": {
            "as_of": datetime_value(moment),
            "generations": [],
            "included": [pin["id"] for pin in pins],
            "limitations": [LIMITATION],
        },
    }
