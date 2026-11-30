"""Map exact, owner-kept AI-chat items into the Phase 4 Analysis graph."""

from __future__ import annotations

import json
import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo

from temporalio.exceptions import ApplicationError

from server.context_chunks import brain_handoff as bh
from server.context_chunks.package_plan import digest, parse_time
from server.review.models import CandidateDecision
from server.temporal.package_analysis_publish import invalid
from server.temporal.package_chunk_plan_activities import PlatformReader

NAMESPACE, DATABASE = "analysis", "main"
RECIPE = "package-analysis-publish/v1"
# The record types S5 has an Analysis writer for, and the table kind each writes (the mapping names the table).
WRITERS = {"assertion": "claim", "event_candidate": "event"}
CLAIM_LABELS = {"claim", "ai_context", "needs_testimony"}
SUPPORTED_CORRECTIONS = {"kind", "span", "said_by", "stance", "hedge", "knowledge_basis", "certainty",
                         "occurred_at", "told_at", "refers_to_time", "event_link"}
PLATFORMS = {"chatgpt_json_array": "chatgpt", "chatgpt_json_array_legacy": "chatgpt", "claude_ai_export_json": "claude"}
UNKNOWN_TIME = {"precision": "unknown"}
# The claim table's own value sets (analysis/main DEFINE FIELD ... TYPE): statement_kind, stance, knowledge_basis.
STATEMENT_KINDS = {"assertion", "observation", "allegation", "admission", "denial"}
STANCES = {"affirmed", "denied", "qualified", "uncertain"}
KNOWLEDGE_BASES = {"firsthand", "reported", "inferred", "unknown"}


def text(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def ref(store: str, item: str, revision: str) -> dict[str, str]:
    namespace, database = store.split("/", 1)
    return {"namespace": namespace, "database": database, "item_id": item, "revision_id": revision}


def datetime_value(value: Any):
    """Provide the SDK's typed datetime, including when bound inside another value."""
    from surrealdb import Datetime

    moment = value if isinstance(value, datetime) and value.tzinfo else parse_time(value)
    return Datetime(moment.isoformat()) if moment is not None else None


def record_id(table: str, key: Any):
    from surrealdb import RecordID

    return RecordID(table, key)


def scoped_id(value: Any) -> Any:
    if not isinstance(value, str) or not re.fullmatch(r"person:[A-Za-z0-9_-]+", value):
        return None
    table, identifier = value.split(":", 1)
    return record_id(table, identifier)


def selected_type(candidate: dict, corrections: dict) -> tuple[str | None, str | None, str | None]:
    """The Analysis kind and claim label for one kept item, or (None, None, hold reason).

    The kept item's mapping rule (pack-mapping.json) names its record type and table; Matt's P3 ``kind`` correction
    can relabel it as an event or a claim (claim, AI context, needs testimony). A record type without an Analysis
    writer, or a table that does not match the writer, stays held with that reason.
    """
    rule = candidate["rule"]
    label = corrections.get("kind")
    if label == "event":
        return "event", None, None
    if label in CLAIM_LABELS:
        return "claim", label, None
    if label is not None:
        return None, None, f"No Analysis writer for the corrected kind {label}"
    kind = WRITERS.get(rule.record_type)
    if kind is None:
        return None, None, f"No Analysis writer yet for record type {rule.record_type} ({rule.table})"
    if rule.table != f"{NAMESPACE}/{DATABASE}.{kind}":
        return None, None, f"Mapping table {rule.table} is not the {kind} writer's table"
    return kind, "claim" if kind == "claim" else None, None


def corrections_by_id(decision: CandidateDecision) -> dict[str, dict]:
    grouped: dict[str, dict] = defaultdict(dict)
    for item in decision.corrections:
        if item.field in grouped[item.candidate]:
            raise invalid("A P3 item has multiple corrections for the same field")
        grouped[item.candidate][item.field] = item.value
    return grouped


def span_bounds(span: Any) -> tuple[int, int]:
    if not isinstance(span, dict) or span.get("exact") is False:
        raise invalid("Kept candidate has no exact source span")
    lo, hi = span.get("cpStart"), span.get("cpEnd")
    if type(lo) is not int or type(hi) is not int or not 0 <= lo < hi:
        raise invalid("Source span requires half-open submitted-text cpStart and cpEnd")
    return lo, hi


def span_turns(chunk, lo: int, hi: int):
    try:
        anchors = bh.resolve_submitted_span(chunk, lo, hi)
    except bh.HandoffInputError:
        raise invalid("Source span falls outside the pinned submitted text") from None
    if not anchors.turns:
        raise invalid("Source span contains no native turn text")
    return anchors


def object_payload(value: Any) -> dict:
    if isinstance(value, str) and value.lstrip().startswith("{"):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def _bound(value: Any, quote: str, *, owner: bool) -> tuple[dict, dict]:
    """Carry occurrence words and bounds independently of the turn's timestamp."""
    if isinstance(value, str):
        value = {"date_start": value, "date_text": value,
                 "precision": "day" if re.fullmatch(r"\d{4}-\d\d-\d\d", value) else "exact"}
    obj = value if isinstance(value, dict) else {}
    precision = obj.get("precision")
    if precision not in {"exact", "day", "month", "year", "season", "range", "relative", "unknown"}:
        precision = "unknown"
    words = text(obj.get("date_text")) or text(obj.get("stated_words"))
    stated = {"precision": precision, "stated_words": words}
    if not owner and (not words or words not in quote):
        return {"precision": "unknown"}, dict(UNKNOWN_TIME)
    if precision in {"season", "relative", "unknown"}:
        return stated, dict(UNKNOWN_TIME)
    start = text(obj.get("date_start")) or text(obj.get("start"))
    end = text(obj.get("date_end")) or text(obj.get("end"))
    if not start:
        return stated, dict(UNKNOWN_TIME)
    first, last = parse_time(start), parse_time(end)
    if precision != "exact" and first is None:
        try:
            zone = ZoneInfo("America/New_York")  # Timeline date-only calendar contract.
            first = datetime.fromisoformat(start).replace(tzinfo=zone)
            last = datetime.fromisoformat(end).replace(tzinfo=zone) if end else None
            if last is not None:
                last += timedelta(days=1)
            elif precision == "day":
                last = first + timedelta(days=1)
            elif precision == "month" and first.day == 1:
                last = first.replace(month=first.month + 1) if first.month < 12 else first.replace(year=first.year+1, month=1)
            elif precision == "year" and (first.month, first.day) == (1, 1):
                last = first.replace(year=first.year+1)
        except (ValueError, OverflowError):
            return stated, dict(UNKNOWN_TIME)
    if first is None or (end and last is None) or (precision != "exact" and last is None) or (last and last <= first):
        return stated, dict(UNKNOWN_TIME)
    tagged = {**stated, "start": datetime_value(first), "end": datetime_value(last),
              "basis": "P3 owner correction" if owner else "brain proposal with native date words"}
    return (stated, tagged) if owner else (tagged, tagged.copy())


def _choice(value: Any, allowed: set[str], field: str, *, required: bool = False) -> str:
    if isinstance(value, str) and value in allowed:
        return value
    if required:
        raise invalid(f"P3 correction has an invalid {field}")
    return "unknown" if "unknown" in allowed else "uncertain" if "uncertain" in allowed else "assertion"


def _decision_action(row: dict, target, field: str, value: Any, anchor: dict, *, verdict: str = "correct") -> dict:
    decided = datetime_value(row["decided_at"])
    key = record_id("review_decision", [target, field, decided])
    return {"id": key, "content": {
        "target": target, "target_field": field, "verdict": verdict, "decided_value": {"v": value},
        "anchor": {"package_id": anchor["unit_id"], "generation": anchor["generation"],
                   "generation_key": anchor["generation_key"], "conversation": anchor["conversation"],
                   "cp_start": anchor["cp_start"], "cp_end": anchor["cp_end"]},
        "decision_scope": row["workflow_id"], "correction_group": row["decision_id"],
        "surface": "P3", "request_key": row["request_key"], "decided_by": "matt", "decided_at": decided,
    }}


def _anchor_records(chunk, parts, turn_metadata, indexed_turns, records, source, pin, gkey, platform, checksum):
    anchors, speakers = [], []
    for part in parts.turns:
        native = turn_metadata[part.ordinal]
        fields, locator = native["fields"], native["locator"]
        turn = indexed_turns[part.ordinal]
        anchors.append({
            "platform": platform,
            "account": text(fields.get("account_id")) or text(locator.get("account_id")),
            "export": checksum, "conversation": chunk.conversation_id,
            "turn": text(locator.get("mapping_key")) or part.native_id,
            "generation": pin.generation_id, "cp_start": part.turn_cp_start, "cp_end": part.turn_cp_end,
            "exact_text": turn[1][part.turn_cp_start:part.turn_cp_end], "generation_key": gkey,
            "context_record_id": records[part.ordinal], "ordinal": part.ordinal, "unit_id": source["unit_id"],
            "occurrence_id": pin.occurrence_id, "version_id": pin.version_id, "conversation_id": chunk.conversation_id,
        })
        speakers.append({
            "role": part.role, "native_id": part.native_id, "message_id": part.message_id,
            "raw_speaker": turn[0].raw_speaker, "p2_speaker": turn[0].plan_speaker,
            "p2_speaker_source": turn[0].plan_speaker_source, "source_time": turn[0].base_occurred_at,
            "source_time_basis": turn[0].base_time_source, "p2_time": turn[0].plan_occurred_at,
            "p2_time_basis": turn[0].plan_time_source,
            "conversation_title": text(fields.get("conversation_title")) or text(fields.get("title"))
                                  or text(locator.get("conversation_title")) or text(locator.get("title")),
        })
    return anchors, speakers


def _source_catalog(pin, source: dict, env: Mapping[str, str]) -> tuple[str, str]:
    """Join Studio's existing copied-destination receipt to the source's exact pins."""
    base = (env.get("PROPRIA_PLACEMENT_PLATFORM_URL") or env.get("PLATFORM_API_URL") or "").strip()
    reader = PlatformReader(base)
    try:
        listing = reader._get(f"/v1/studio/packages/{quote(pin.package_id, safe='')}/processing-input")
    finally:
        reader.client.close()
    meta = source["metadata"]
    if (listing.get("contract") != "container-studio.processing-input/v1" or listing.get("package_id") != pin.package_id
        or listing.get("container_id") != meta.get("container_id") or not meta.get("path")):
        raise invalid("Studio's catalog receipt does not belong to the pinned source package")
    matching = [member for member in listing.get("members", [])
                if member.get("path") == meta["path"] and member.get("source_ref") == source["source_ref"]
                and member.get("b2_version") == source.get("provider_version_id")]
    if len(matching) != 1:
        raise invalid("The pinned native export has no unique exact Studio catalog receipt")
    receipt = matching[0].get("location_receipt") or {}
    indexed = receipt.get("indexed_source") or {}
    sha1 = text(indexed.get("sha1"))
    catalog, version = text(indexed.get("catalog")), indexed.get("catalog_version")
    if (not sha1 or not re.fullmatch(r"[0-9a-fA-F]{40}", sha1) or sha1 != receipt.get("sha1")
        or not catalog or type(version) not in {int, str} or not str(version)):
        raise invalid("The native export's initial Holdings SHA-1 and catalog revision cannot be verified")
    return sha1, f"{catalog}:{version}"


def _link_accounts(by_candidate: dict[str, dict]) -> list[dict]:
    """Use only an explicit kept claim-to-kept event correction as an account link."""
    links = []
    for entry in by_candidate.values():
        event_key = entry["link"]
        if event_key is None:
            continue
        event = by_candidate.get(event_key) if isinstance(event_key, str) else None
        if entry["kind"] != "claim" or not event or event["kind"] != "event":
            raise invalid("The P3 account link must name a kept event candidate in the exact batch")
        event["content"]["account_refs"].append(entry["revision"])
        links.append({"claim": entry["id"], "event": event["id"], "decision": entry["content"]["kept"]})
    return links


def _packet(conversation: str, entries: list[dict], consumed: dict, plan_ref: dict, processing: dict,
            coverage: dict, gkey: str, run_key: str) -> dict:
    packet = record_id("conversation_analysis_packet", [conversation, run_key])
    anchors = {key: anchor for entry in entries for anchor in entry["content"]["context_anchors"]
               if (key := (anchor["ordinal"], anchor["cp_start"], anchor["cp_end"]))}
    span_refs = {r["item_id"]: r for entry in entries for r in entry["content"]["source_span_refs"]}
    store = consumed["platform_store"]
    content = {
        **consumed["common"], "occurred_stated": UNKNOWN_TIME, "occurred": UNKNOWN_TIME, "rev": 1, "stage": "analysis",
        "review_state": "reviewed", "context_anchors": list(anchors.values()), "source_span_refs": list(span_refs.values()),
        "input_revision_refs": [plan_ref], "processing": processing,
        "conversation": ref(store, f'{next(iter(anchors.values()))["context_record_id"]}#conversation:{conversation}', gkey),
        "context_span_refs": list(span_refs.values()), "extracted_record_refs": [entry["revision"] for entry in entries],
        "coverage": coverage, "outcome": "partial" if coverage["omitted_source_refs"] else "candidate_output",
        "recorded_at": entries[0]["content"]["recorded_at"],
    }
    return {"id": packet, "revision": record_id("item_revision", [packet, 1]), "content": content}


@contextmanager
def _analysis_store(env: Mapping[str, str]):
    from surrealdb import Surreal

    url = env.get("PACKAGE_ANALYSIS_SURREAL_URL", "").strip()
    auth = env.get("PACKAGE_ANALYSIS_SURREAL_AUTH_LEVEL", "database").strip() or "database"
    if not url or auth not in {"database", "namespace", "root"}:
        raise invalid("S5 requires the dedicated Analysis URL and a supported authentication scope")
    values = {}
    for key, suffix in (("username", "USER_FILE"), ("password", "PASSWORD_FILE")):
        name = "PACKAGE_ANALYSIS_SURREAL_" + suffix
        try:
            value = Path(env[name]).read_text(encoding="utf-8").rstrip("\r\n")
        except (KeyError, OSError, UnicodeError):
            raise invalid(f"S5 requires a readable {name}") from None
        if not value:
            raise invalid(f"S5 credential {name} is empty")
        values[key] = value
    if auth in {"database", "namespace"}:
        values["namespace"] = NAMESPACE
    if auth == "database":
        values["database"] = DATABASE
    with Surreal(url) as db:
        db.signin(values)
        db.use(NAMESPACE, DATABASE)
        info = db.query("INFO FOR DB;").execute()
        required = {"claim", "event", "review_decision", "item_revision", "conversation_analysis_packet",
                    "said_by", "describes", "processing_run", "knowledge_snapshot"}
        if not isinstance(info, dict) or not required <= (info.get("tables") or {}).keys():
            raise ApplicationError("Phase 4 and the S5 lineage tables are unavailable in analysis/main",
                                   type="AnalysisPublishSchemaUnavailable")
        yield db


def _materialize(item: dict, corrections: dict, old: dict | None, consumed: dict, row: dict) -> dict:
    """Build a typed item plus its field-level review rows and pinned revision."""
    document, candidate, chunk = item["document"], item["candidate"], item["chunk"]
    candidate_payload = candidate["payload"]
    kind, label, _ = selected_type(candidate, corrections)
    rule = candidate["rule"]
    lo, hi = span_bounds(corrections.get("span", candidate.get("span")))
    parts = span_turns(chunk, lo, hi)
    if "span" not in corrections and "quote" in candidate and candidate["quote"] != chunk.submitted_text[lo:hi]:
        raise invalid("The Brain's exact quoted words do not match the pinned Intake source")
    if parts.generated and not (kind == "claim" and label == "ai_context"):
        raise invalid("Generated turn words can only be kept as explicitly labelled AI context")
    if parts.generated and corrections.get("said_by"):
        raise invalid("A person cannot be attributed generated turn words")
    anchors, speakers = _anchor_records(chunk, parts, *consumed["anchor_args"])
    quote = "\n".join(a["exact_text"] for a in anchors)
    proposition = object_payload(candidate_payload.get("object"))
    original_time = proposition if any(key in proposition for key in ("date_text", "date_start", "precision")) else candidate_payload.get("eventTime")
    stated, occurred = _bound(original_time, quote, owner=False)
    if "occurred_at" in corrections or "refers_to_time" in corrections:
        if {"occurred_at", "refers_to_time"} <= corrections.keys():
            raise invalid("P3 supplied two occurrence time corrections")
        corrected = corrections.get("occurred_at", corrections.get("refers_to_time"))
        _, occurred = _bound(corrected, quote, owner=True)
        if corrected is not None and occurred["precision"] == "unknown":
            raise invalid("P3 occurrence correction lacks a supported, bounded date")
    clocks = {s["p2_time"] for s in speakers}
    said_at = datetime_value(next(iter(clocks))) if len(clocks) == 1 else None
    if "told_at" in corrections:
        said_at = datetime_value(corrections["told_at"])
        if said_at is None and corrections["told_at"] is not None:
            raise invalid("P3 statement date needs an offset-aware timestamp")
    speaker = corrections.get("said_by")
    if speaker is not None and not text(speaker):
        raise invalid("P3 speaker correction requires a name or confirmed person reference")
    speaker_ref = scoped_id(speaker)
    displayed_speakers = sorted({s["p2_speaker"] or s["raw_speaker"] or s["role"] for s in speakers})
    attribution = speaker or ", ".join(displayed_speakers)
    if parts.generated:
        attribution = "Generated AI-chat context (" + ", ".join(sorted({s["role"] for s in speakers})) + ")"
    target = item["id"]
    version = old["rev"] + 1 if old else 1
    revision = record_id("item_revision", [target, version])
    keep = _decision_action(row, target, "keep", True, anchors[0], verdict="keep")
    actions = [keep]
    actions.extend(_decision_action(row, target, field, val, anchors[0]) for field, val in item["corrections"].items())
    for field, val in (("relevance", item["relevance"]), ("flags", item["flags"])):
        if val is not None:
            actions.append(_decision_action(row, target, field, val, anchors[0]))
    turn_refs = [ref(consumed["platform_store"], a["context_record_id"], a["generation_key"]) for a in anchors]
    span_refs = [ref(consumed["platform_store"], f'{a["context_record_id"]}#cp={a["cp_start"]}:{a["cp_end"]}', a["generation_key"])
                 for a in anchors]
    evidence_fields = {key: candidate_payload[key] for key in (
        "predicate", "kind", "eventTime", "endTime", "expectedEnd", "supersedes", "ungrounded",
        "extractionEntropy", "extractionAgreement", "indexerId", "packVersion", "executionMode", "model",
    ) if key in candidate_payload}
    content = {
        **consumed["common"], "context_anchors": anchors, "said_at": said_at,
        "occurred_stated": stated, "occurred": occurred, "rev": version,
        "parent_revision_refs": [ref("analysis/main", str(target), str(record_id("item_revision", [target, version-1])))] if old else [],
        "stage": "analysis", "review_state": "reviewed", "kept": keep["id"],
        "relevance": item["relevance"] or (old or {}).get("relevance") or "unmarked",
        "sensitivity": "restricted_analysis" if parts.generated else "case_sensitive",
        "unresolved_time": [] if occurred.get("start") else ["Occurrence time is unresolved"],
        "uncertainties": ["Multiple source turns have distinct statement times"] if len(clocks) > 1 else [],
        "source_span_refs": span_refs, "input_revision_refs": turn_refs,
        "statement_time_refs": turn_refs if said_at and "told_at" not in corrections else [],
        "provenance_brain": {
            "candidate_id": candidate["id"], "match_key": candidate["matchKey"], "run_id": candidate["runId"],
            "document_id": document["document_id"], "chunk_id": chunk.chunk_id, "record_locator": chunk.record_locator,
            "temporal_scope": {"chunk_from": chunk.occurred_from, "chunk_to": chunk.occurred_to},
            "span": {"cpStart": lo, "cpEnd": hi, "touches_label": parts.touches_label}, "turn_attribution": speakers,
            "brain_proposal": evidence_fields, "brain_review": candidate.get("review"),
            "decision_id": row["decision_id"], "decision_actor": row["decided_by"],
            "decided_at": row["decided_at"].isoformat(),
            "decision_digest": row["payload_sha256"], "corrections": corrections,
            "commit_ref": candidate["brain_commit"]["commitRef"], "commit_status": candidate["brain_commit"]["status"],
            "extraction_pack": {"id": candidate["indexer_run"]["packId"], "version": candidate["indexer_run"]["packVersion"]},
            "predicate": rule.predicate, "mapping": {"version": consumed["mapping_version"],
                                                     "record_type": rule.record_type, "table": rule.table},
            "flags": item["flags"] if item["flags"] is not None else (old or {}).get("provenance_brain", {}).get("flags"),
        },
    }
    if "certainty" in corrections:
        certainty = corrections["certainty"]
        if not text(certainty):
            raise invalid("P3 certainty correction requires its stated wording")
        content["uncertainties"].append(certainty)
    if kind == "claim":
        content.update(
            statement_kind=_choice(rule.field("statement_kind", proposition), STATEMENT_KINDS, "statement kind")
                           if rule.record_type == "assertion" else "assertion",
            kind_label=label, quote=quote,
            proposition=text(rule.field("proposition", proposition)) or text(proposition.get("proposition"))
                        or text(proposition.get("claim"))
                        or (text(candidate_payload.get("object")) if not proposition else None) or quote,
            stance=_choice(corrections.get("stance", rule.field("stance", proposition)), STANCES,
                           "stance", required="stance" in corrections),
            hedge=text(corrections.get("hedge", rule.field("hedge", proposition))),
            knowledge_basis=_choice(corrections.get("knowledge_basis", rule.field("knowledge_basis", proposition)),
                                    KNOWLEDGE_BASES, "knowledge basis",
                                    required="knowledge_basis" in corrections),
            attribution_note=attribution,
        )
    else:
        content.update(description=text(proposition.get("what")) or text(candidate_payload.get("clause")) or quote,
                       resolution_state="candidate", chronology="proposed", account_refs=[])
    return {"id": target, "expected_rev": old["rev"] if old else None, "content": content,
            "revision": revision, "cause": "correction" if corrections else "review", "actions": actions,
            "speaker": speaker_ref, "speaker_changed": "said_by" in item["corrections"],
            "role": speakers[0]["role"], "kind": kind, "link": corrections.get("event_link")}


def _verify_brain_document(header: dict, chunk: bh.BrainChunkHandoff) -> None:
    """Check the native Brain document hash in its submitted-text coordinate space."""
    # Mirrors the existing DocumentStoreService's locator and access-scope hash.
    preimage = f"locator\x1f{chunk.record_locator}\x1f{chunk.submitted_text}"
    circles, user = header.get("circles"), header.get("userId")
    if circles:
        preimage = f"circle\x1f{','.join(circles)}\x1f{user or ''}\x1f{preimage}"
    elif user is not None:
        preimage = f"\0user-scope\0{user}\0{preimage}"
    if header.get("contentHash") != hashlib.sha256(preimage.encode("utf-8")).hexdigest():
        raise invalid("The Brain document hash differs from the exact submitted source text")


PUBLISH = """
BEGIN TRANSACTION;
LET $prior = SELECT VALUE id FROM ONLY $run;
IF $prior = NONE {
  CREATE ONLY $snapshot CONTENT $snapshot_content;
  LET $now = $recorded_at;
  FOR $entry IN $items {
    LET $target = $entry.id;
    LET $version = $entry.revision;
    LET $current = SELECT VALUE rev FROM ONLY $target;
    IF $current != $entry.expected_rev { THROW 'analysis_publish_revision_changed'; };
    FOR $action IN $entry.actions {
      LET $decision = $action.id;
      CREATE ONLY $decision CONTENT $action.content;
    };
    IF $current = NONE {
      CREATE ONLY $target CONTENT $entry.content;
    } ELSE {
      LET $previous = type::record('item_revision', [$target, $current]);
      LET $previous_id = SELECT VALUE id FROM ONLY $previous;
      IF $previous_id = NONE { THROW 'analysis_publish_previous_revision_missing'; };
      UPDATE ONLY $previous SET superseded_at = $now;
      UPDATE ONLY $target CONTENT $entry.content;
    };
    CREATE ONLY $version SET item = $target, item_table = record::tb($target), rev = $entry.content.rev,
      payload = $entry.content, recorded_at = $now, cause = $entry.cause, decision = $entry.content.kept;
    IF $entry.speaker_changed {
      UPDATE said_by SET status = 'rejected', decision = $entry.content.kept
        WHERE in = $target AND out != $entry.speaker AND status != 'rejected';
    };
    IF $entry.speaker != NONE {
      LET $speaker = $entry.speaker;
      LET $speaker_exists = SELECT VALUE id FROM ONLY $speaker;
      IF $speaker_exists = NONE { THROW 'analysis_publish_person_missing'; };
      LET $edge = SELECT VALUE id FROM said_by WHERE in = $target AND out = $speaker LIMIT 1;
      IF array::len($edge) = 0 {
        RELATE $target->said_by->$speaker SET speaker_role = $entry.role, basis = 'P3 attribution',
          status = 'reviewed', decision = $entry.content.kept;
      } ELSE IF $entry.speaker_changed {
        UPDATE said_by SET status = 'reviewed', decision = $entry.content.kept
          WHERE in = $target AND out = $speaker;
      };
    };
  };
  FOR $connection IN $links {
    LET $claim = $connection.claim;
    LET $event = $connection.event;
    LET $edge = SELECT VALUE id FROM describes WHERE in = $claim AND out = $event LIMIT 1;
    IF array::len($edge) = 0 {
      RELATE $claim->describes->$event SET basis = 'P3 event link', status = 'reviewed', decision = $connection.decision;
    };
  };
  FOR $entry IN $packets {
    LET $packet = $entry.id;
    LET $version = $entry.revision;
    CREATE ONLY $packet CONTENT $entry.content;
    CREATE ONLY $version SET item = $packet, item_table = 'conversation_analysis_packet', rev = 1,
      payload = $entry.content, recorded_at = $now, cause = 'review';
  };
  CREATE ONLY $run CONTENT $run_content;
};
COMMIT TRANSACTION;
"""


def _checked_query(db, sql: str, parameters: dict):
    from server.temporal.surreal_cbor import compact_datetimes

    result = db.query_raw(sql, compact_datetimes(parameters))
    if not isinstance(result, dict) or result.get("error") or not isinstance(result.get("result"), list):
        raise RuntimeError("Analysis publication did not return valid transaction results")
    statements = result["result"]
    if any(statement.get("status") != "OK" for statement in statements):
        details = " ".join(str(statement.get("result", "")) for statement in statements if statement.get("status") != "OK")
        # Surreal type errors can contain protected field values, so keep them out of child logs.
        if "analysis_publish_person_missing" in details:
            raise invalid("P3 attribution references a person absent from the Analysis reference copy")
        raise RuntimeError("Analysis transaction refused or conflicted; no partial publication was committed")
    return statements[-1].get("result") if statements else None


def _hold_reason(error: ApplicationError) -> str | None:
    """A per-candidate refusal (AnalysisPublishInvalid) becomes that candidate's hold reason; anything else raises."""
    return str(error.message) if error.type == "AnalysisPublishInvalid" else None


def _held(holds: list[tuple[str, str, str]]) -> dict[str, Any]:
    """The receipt's count of kept items left held and its count per exact reason."""
    return {"skipped": len(holds), "held_reasons": dict(Counter(reason for *_, reason in holds))}


def _prepare(document: dict, candidate: dict, changes: dict, layout: dict) -> tuple[dict | None, str | None]:
    """Check one kept item's type, corrections and exact span; the prepared item, or None and its hold reason."""
    kind, _, reason = selected_type(candidate, changes)
    if not kind:
        return None, reason
    if (changes.keys() - SUPPORTED_CORRECTIONS or candidate.get("payload", {}).get("redacted")
        or not text(candidate.get("matchKey"))):
        return None, "A kept claim or event has an unsupported correction or incomplete Brain provenance"
    if kind == "event" and {"stance", "hedge", "knowledge_basis"} & changes.keys():
        return None, "Statement corrections require a claim target"
    if kind == "event" and changes.get("said_by"):
        return None, "A graph speaker correction requires the attributed claim account"
    if kind != "claim" and "event_link" in changes:
        return None, "P3 event linkage must come from a kept claim"
    chunk = layout[document["chunk_id"]]
    try:
        original = span_turns(chunk, *span_bounds(candidate.get("span"))) if candidate.get("source") and candidate["source"].get("turns") else None
        parts = span_turns(chunk, *span_bounds(changes.get("span", candidate.get("span"))))
    except ApplicationError as error:
        if (reason := _hold_reason(error)) is None:
            raise
        return None, reason
    if parts.generated and not (kind == "claim" and changes.get("kind") == "ai_context"):
        return None, "Generated turn words can only be kept as explicitly labelled AI context"
    return {"document": document, "candidate": candidate, "identity_span": (original or parts).turns[0],
            "parts": parts, "corrections": changes, "kind": kind, "chunk": chunk}, None


def project_and_store(pin: bh.BrainPlanPin, plan: dict, revision: int, selected: list, row: dict,
                      decision: CandidateDecision, record: dict, unticked: int, env: Mapping[str, str],
                      read_retained: Callable, *, holds: list[tuple[str, str, str]], mapping_version: str):
    """Publish kept, committed, mapped derivatives with their decisions, run and conversation packets together.

    ``holds`` arrives with the kept candidates S5 could not map or the Brain did not commit; every kept item this
    step cannot publish is added with its exact reason. Held items stay out of Analysis and are counted by reason
    in the receipt and the run's coverage limitations; one held item never blocks the others.
    """
    corrections = corrections_by_id(decision)
    if decision.conflicts:
        raise invalid("P3 conflict actions require the approved reconciliation path")
    holds = list(holds)
    layout = {chunk.chunk_id: chunk for chunk in bh.submitted_layout(plan, revision, pin)}
    prepared: list[dict] = []
    ordinals: set[int] = set()
    for document, candidate in selected:
        item, reason = _prepare(document, candidate, corrections.get(candidate["id"], {}), layout)
        if item is None:
            holds.append((candidate["id"], candidate.get("runId") or "", reason or "Kept item cannot be published"))
            continue
        ordinals.update(part.ordinal for part in item.pop("parts").turns)
        ordinals.add(item["identity_span"].ordinal)
        item["relevance"] = decision.relevance.get(candidate["id"])
        item["flags"] = decision.flags[candidate["id"]].model_dump(exclude_none=True) if candidate["id"] in decision.flags else None
        prepared.append(item)
    receipt = {"decision_id": row["decision_id"], "workflow_id": row["workflow_id"], "package_id": pin.package_id,
               "file_key": pin.file_key, "batch_key": record["batch_key"], "claims": 0, "events": 0, "packets": 0,
               "mapping_version": mapping_version,
               "rejected": len(set(decision.rejected)), "unticked": unticked, "replayed": False}
    if not prepared:
        return {**receipt, **_held(holds)}
    # A prior correction can move the span within its chunk. The candidate's original key remains stable.
    for item in prepared:
        ordinals.update(turn.ordinal for turn in item["chunk"].turns)
    source, facts, gkey, records, handoff, metadata = read_retained(pin, plan, revision, ordinals, env)
    platform = PLATFORMS.get(facts["template"])
    if not platform:
        raise invalid("The verified parser does not identify a supported native AI-chat platform")
    source_meta = source["metadata"]
    checksum, catalog_revision = _source_catalog(pin, source, env)
    materialized = {chunk.chunk_id: chunk for chunk in handoff.chunks}
    turns: dict[int, tuple[Any, str]] = {}
    pieces: dict[int, list[tuple[Any, str]]] = defaultdict(list)
    for chunk in handoff.chunks:
        for turn in chunk.turns:
            if turn.ordinal in ordinals:
                pieces[turn.ordinal].append((turn, chunk.submitted_text[turn.submitted_cp_start:turn.submitted_cp_end]))
    for ordinal, parts in pieces.items():
        parts.sort(key=lambda part: part[0].turn_cp_start)
        turns[ordinal] = (parts[0][0], "".join(value for _, value in parts))
    for item in prepared:
        item["chunk"] = materialized[item["chunk"].chunk_id]
        _verify_brain_document(item["document"]["header"], item["chunk"])
        chosen = item["identity_span"]
        native = metadata[chosen.ordinal]
        native_key = [platform, text(native["fields"].get("account_id")) or text(native["locator"].get("account_id")),
                      item["chunk"].conversation_id, text(native["locator"].get("mapping_key")) or chosen.native_id]
        typed_identity = [native_key, chosen.turn_cp_start, chosen.turn_cp_end,
                          int(digest(item["candidate"]["matchKey"])[:15], 16)]
        item["id"] = record_id(item["kind"], typed_identity)
    if len({str(item["id"]) for item in prepared}) != len(prepared):
        raise invalid("Kept candidates collide on one typed source identity")
    brain_runs = sorted({item["candidate"]["runId"] for item in prepared})
    run_key = digest([RECIPE, gkey, pin.plan_digest, brain_runs, row["decision_id"], row["payload_sha256"]])
    run_id = record_id("processing_run", [run_key])
    snapshot_id = record_id("knowledge_snapshot", [run_id])
    run_ref = ref("analysis/main", str(run_id), run_key)
    snapshot_ref = ref("analysis/main", str(snapshot_id), run_key)
    as_of = datetime_value(plan["created_at"])
    if as_of is None:
        raise invalid("P2 plan does not record its input snapshot time")
    plan_ref = ref(pin.platform_store, pin.plan_ref, f"{revision}:{pin.plan_digest}")
    models = {text(i["candidate"]["payload"].get("model")) for i in prepared}
    model = next(iter(models)) if len(models) == 1 else None
    identity = {"run_id": row["run_id"], "recipe_version": RECIPE, "model_identifier": model,
                "input_snapshot": snapshot_ref, "idempotency_key": run_key}
    recorded_at = datetime_value(datetime.now(UTC))
    consumed = {
        "common": {"matter_ref": pin.matter_id, "container_id": source_meta.get("container_id"), "package_id": pin.package_id,
                   "knowledge_snapshot_ref": snapshot_ref, "knowledge_as_of": as_of, "recorded_at": recorded_at,
                   "author_ref": ref("analysis/main", "person:matt_salem", row["decision_id"]), "run_ref": run_ref,
                   "provenance": {"origin": "ai_proposal", "author": "Brain ai_chat", "run": row["run_id"],
                                  "recipe_version": RECIPE, "model_name": model}},
        "anchor_args": (metadata, turns, records, source, pin, gkey, platform, checksum), "platform_store": pin.platform_store,
        "mapping_version": mapping_version,
    }
    with _analysis_store(env) as db:
        existing_run = _checked_query(db, "SELECT VALUE id FROM ONLY $id;", {"id": run_id})
        if existing_run:
            # This exact decision already published: its items carry this decision's own time, so the ownership
            # checks below would refuse them. The run record is the proof; nothing is written again.
            receipt.update(claims=sum(i["kind"] == "claim" for i in prepared),
                           events=sum(i["kind"] == "event" for i in prepared),
                           packets=len({i["chunk"].conversation_id for i in prepared}), **_held(holds))
            return {**receipt, "replayed": True}
        existing = _checked_query(db, "SELECT id, rev, kept, relevance, provenance_brain FROM $ids;",
                                  {"ids": [item["id"] for item in prepared]})
        old_items = {str(item["id"]): item for item in existing}
        items, by_conversation, by_candidate = [], defaultdict(list), {}
        for item in prepared:
            old = old_items.get(str(item["id"]))
            provenance = (old or {}).get("provenance_brain", {})
            if old:
                if provenance.get("match_key") != item["candidate"]["matchKey"]:
                    raise invalid("Typed source identity already belongs to a different Brain candidate")
                prior_decision_time = parse_time(provenance.get("decided_at"))
                if prior_decision_time and prior_decision_time >= row["decided_at"]:
                    raise invalid("A newer P3 decision already governs this typed item")
            changes = {**provenance.get("corrections", {}), **item["corrections"]}
            try:
                updated = _materialize(item, changes, old, consumed, row)
            except ApplicationError as error:
                if (reason := _hold_reason(error)) is None:
                    raise
                holds.append((item["candidate"]["id"], item["candidate"].get("runId") or "", reason))
                continue
            items.append(updated)
            by_conversation[item["chunk"].conversation_id].append(updated)
            by_candidate[item["candidate"]["id"]] = updated
        receipt.update(claims=sum(i["kind"] == "claim" for i in items), events=sum(i["kind"] == "event" for i in items),
                       packets=len(by_conversation), **_held(holds))
        if not items:
            return receipt
        skipped_refs = [ref("brain/documents", cid, run) for cid, run, _ in holds]
        coverage = {"included_source_refs": [plan_ref], "omitted_source_refs": skipped_refs, "failed_source_refs": [],
                    "search_or_selection_method": "Owner P3 keep on pinned Brain batch",
                    "limitations": ["Coverage is limited to the approved plan and the mapped claim/event derivatives.",
                                    f"Held {unticked}, rejected {receipt['rejected']}, kept but held {len(holds)}.",
                                    *(f"Kept but held {count}: {reason}" for reason, count in receipt["held_reasons"].items()),
                                    f"P2 left behind {record['left_behind_count']}, no source time {record['unsent_no_source_time_count']}."]}
        links = _link_accounts(by_candidate)
        packets = [_packet(conversation, entries, consumed, plan_ref, identity, coverage, gkey, run_key)
                   for conversation, entries in by_conversation.items()]
        parameters = {
            "run": run_id, "snapshot": snapshot_id, "items": items, "packets": packets, "links": links,
            "recorded_at": recorded_at,
            "snapshot_content": {"as_of": as_of, "generations": [gkey], "catalog_revision": catalog_revision,
                                 "included": [pin.plan_ref, *brain_runs], "limitations": coverage["limitations"]},
            "run_content": {"processing_identity": identity, "started_at": datetime_value(row["applied_at"]),
                            "completed_at": recorded_at,
                            "outcome": "partial" if holds else "candidate_output", "coverage": coverage,
                            "skipped_inputs": skipped_refs, "raw_output_pointer": "\n".join(brain_runs)},
        }
        _checked_query(db, PUBLISH, parameters)
        if not _checked_query(db, "SELECT VALUE id FROM ONLY $id;", {"id": run_id}):
            raise RuntimeError("Analysis publication run was not readable after commit")
    return receipt
