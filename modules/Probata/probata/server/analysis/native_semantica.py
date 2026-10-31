"""Produce lossless native Semantica results from privately resolved issued authority.

Inputs: Go-resolved collection/native observations, never public source claims.
Outputs: immutable external bytes and a compact receipt. Effects: bounded local
reads and model-free extraction; no PG, Temporal registration or graph identity.
"""

from __future__ import annotations

import copy
import hashlib
import os
import re
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from server.analysis import retained_result_io as storage
from server.analysis.native_review import inspect_selection
from server.analysis.portable_master.reopen import reopen
from server.analysis.retained_extraction import open_retained_component
from server.analysis.semantica_contracts import ExtractionBatch

PROFILE = "retained-native-semantica/v1"
STAGE = "retained_extraction"
MAX_INPUT = 2 * 1024 * 1024
MAX_TEXT = 2 * 1024 * 1024
FAMILIES = ("entities", "facts", "events", "rejections", "failures")


class NativeRecord(BaseModel):
    """Supply a source-neutral native projection to the unchanged pure worker.

    Inputs: issued unit identity, verified projection and support reference.
    Outputs: worker-local record only. Effects: none; not a normalized row.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)
    source_raw_table: Literal["retained_native_projection"] = "retained_native_projection"
    source_raw_id: str
    content: str
    content_sha256: str
    provenance_ref: str
    occurred_at: None = None

    @model_validator(mode="after")
    def exact_projection(self):
        """Verify projection bytes; input this record, output validated record, no I/O."""
        if hashlib.sha256(self.content.encode()).hexdigest() != self.content_sha256:
            raise ValueError("native projection integrity differs")
        return self


class NativeBatch(BaseModel):
    """Give the real pattern worker its structural input without normalized provenance.

    Inputs: operation, case and native records. Outputs: private batch. Effects: none.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
    batch_id: str
    matter_id: str
    records: tuple[NativeRecord, ...] = Field(min_length=1, max_length=200)


def _uuid(value):
    """Recognize canonical issued IDs; input scalar, output bool, no authority or I/O."""
    try:
        return isinstance(value, str) and str(UUID(value)) == value and UUID(value).int != 0
    except (ValueError, AttributeError):
        return False


def _revision(value):
    """Check lossless positive int64 revision strings; input scalar, output bool, no I/O."""
    return isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,18}", value) and int(value) <= 2**63 - 1


def validate_authorized(value):
    """Validate private authority metadata before any filesystem read.

    Inputs: resolved Go payload. Outputs: request mapping. Effects: none; actual
    actor/collection/registration authority is resolved by nativeextraction.Worker.
    """
    if not isinstance(value, dict) or set(value) != {"selection", "units"}:
        raise storage.ResultInvalid("native_authority_shape")
    selection, units = value["selection"], value["units"]
    if not isinstance(selection, dict) or set(selection) != {
        "scope",
        "collection_id",
        "collection_revision",
        "request_id",
        "selections",
    }:
        raise storage.ResultInvalid("native_selection_shape")
    scope = selection["scope"]
    if (
        not isinstance(scope, dict)
        or scope.get("operating_mode") != "LIVE"
        or not isinstance(scope.get("actor_subject_uid"), str)
        or not 0 < len(scope["actor_subject_uid"]) <= 512
        or not _uuid(scope.get("matter_id"))
        or not _uuid(scope.get("court_case_id"))
        or not _uuid(selection["collection_id"])
        or not _revision(selection["collection_revision"])
        or not isinstance(selection["request_id"], str)
        or not re.fullmatch(r"[^\s\x00]{1,200}", selection["request_id"])
    ):
        raise storage.ResultInvalid("native_selection_scope")
    selectors = selection["selections"]
    if not isinstance(units, list) or not isinstance(selectors, list) or not 1 <= len(units) == len(selectors) <= 200:
        raise storage.ResultInvalid("native_selection_count")
    seen, portable, group = set(), set(), None
    for selected, unit in zip(selectors, units):
        if (
            not isinstance(selected, dict)
            or set(selected) != {"kind", "source_handle", "unit_id", "unit_revision"}
            or selected["kind"] != "native_ai"
            or selected["source_handle"] != ""
            or not _uuid(selected["unit_id"])
            or not _revision(selected["unit_revision"])
            or selected["unit_id"] in seen
            or not isinstance(unit, dict)
            or unit.get("unit_id") != selected["unit_id"]
            or unit.get("unit_revision") != selected["unit_revision"]
        ):
            raise storage.ResultInvalid("native_selection_binding")
        seen.add(selected["unit_id"])
        observation = unit.get("observation", {})
        pin = observation.get("pin", {})
        expected = {"closure", "master_id", "generation", "manifest_sha256", "manifest_bytes", "native_unit_id"}
        if (
            set(pin) != expected
            or not isinstance(pin["closure"], str)
            or not re.fullmatch(r"[^\s\\:\x00]{1,1024}", pin["closure"])
            or Path(pin["closure"]).is_absolute()
            or any(p in {".", ".."} for p in pin["closure"].split("/"))
            or not isinstance(pin["master_id"], str)
            or not pin["master_id"]
            or type(pin["generation"]) is not int
            or not 0 < pin["generation"] < 2**63
            or not isinstance(pin["manifest_sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", pin["manifest_sha256"])
            or type(pin["manifest_bytes"]) is not int
            or not 0 < pin["manifest_bytes"] <= 16 * 1024 * 1024
            or not isinstance(pin["native_unit_id"], str)
            or not pin["native_unit_id"]
            or pin["native_unit_id"] in portable
        ):
            raise storage.ResultInvalid("native_portable_pin")
        portable.add(pin["native_unit_id"])
        common = {k: v for k, v in pin.items() if k != "native_unit_id"}
        if group is not None and group != common:
            raise storage.ResultInvalid("native_mixed_master_window")
        group = common
        for family in ("originals", "contributions"):
            if not isinstance(observation.get(family), list) or not 1 <= len(observation[family]) <= 64:
                raise storage.ResultInvalid("native_contributor_count")
        for original in observation["originals"]:
            if not _uuid(original.get("source_version_id")) or not _uuid(original.get("registration_receipt_ref")):
                raise storage.ResultInvalid("native_original_binding")
    return {
        "request_id": selection["request_id"],
        "extractor": "semantica",
        "operating_mode": "LIVE",
        "source": group,
        "unit_ids": [u["observation"]["pin"]["native_unit_id"] for u in units],
        "authority": value,
    }


def application_revision():
    """Pin the exact producer, support, writer and donor implementation files.

    Inputs: installed repository files. Outputs: SHA-256. Effects: bounded code
    reads; dependency versions are additionally persisted with the result.
    """
    server = Path(__file__).resolve().parents[1]
    names = [
        "analysis/native_semantica.py",
        "analysis/semantica_worker.py",
        "analysis/semantica_contracts.py",
        "analysis/native_review.py",
        "analysis/retained_extraction.py",
        "analysis/retained_result_io.py",
        "analysis/portable_master/reopen.py",
        "analysis/portable_master/native.py",
        "analysis/portable_master/schema.json",
        "vendored/semantica/semantica/semantic_extract/methods.py",
        "vendored/semantica/semantica/semantic_extract/event_detector.py",
        "vendored/semantica/semantica/semantic_extract/ner_extractor.py",
    ]
    return storage._key([[name, hashlib.sha256((server / name).read_bytes()).hexdigest()] for name in names])


def _open_units(authority, master_root, original_root):
    """Revalidate every issued observation then open source projections in worker memory.

    Inputs: private resolved observations and roots. Outputs: support and outcomes.
    Effects: exact native/original/portable reads. Projection spans never claim
    offsets into original native components; all contributions remain attached.
    """
    for snapshot in authority["units"]:
        expected = snapshot["observation"]
        actual = inspect_selection(
            {"pin": expected["pin"], "originals": expected["originals"]}, master_root, original_root
        )
        if actual != expected:
            raise storage.ResultInvalid("native_issued_observation_changed")
    pin = authority["units"][0]["observation"]["pin"]
    master = reopen(
        master_root / pin["closure"],
        {"algorithm": "sha256", "value": pin["manifest_sha256"], "byte_length": pin["manifest_bytes"]},
    )
    lookup = {u["id"]: u for u in master.records["units"]}
    support, outcomes, records = {}, [], []
    total = 0
    for snapshot in authority["units"]:
        observation = snapshot["observation"]
        unit = lookup[observation["pin"]["native_unit_id"]]
        for contributor in observation["contributions"]:
            value = open_retained_component(unit, contributor["mapping"], lookup)
            # native_review uses this exact canonical representation for components.
            from server.analysis.native_review import _canonical

            if hashlib.sha256(_canonical(value).encode()).hexdigest() != contributor["component_sha256"]:
                raise storage.ResultInvalid("native_component_changed")
        uid = snapshot["unit_id"]
        row = {
            "unit_id": uid,
            "unit_revision": snapshot["unit_revision"],
            "observation": observation,
            "classification": "ai_context",
            "text_origin": "retained_content_projection",
            "span_unit": "unicode_codepoint",
            "source_refs": unit["source_refs"],
            "native_metadata": {
                k: unit[k]
                for k in (
                    "kind",
                    "branch_id",
                    "parent_id",
                    "time",
                    "times",
                    "order",
                    "actor_id",
                    "recipient_ids",
                    "native_role",
                    "coordinates",
                )
                if k in unit
            },
        }
        blocks = unit["content"]
        available = (
            unit["kind"] in {"chat.node", "chat.message"}
            and len(blocks) == 1
            and blocks[0]["type"] == "text"
            and isinstance(blocks[0].get("text"), str)
        )
        outcome = {
            "unit_id": uid,
            "attempted": False,
            "status": "unsupported",
            "code": "requires_typed_content_adapter",
            "shown_codepoints": 0,
            "total_codepoints": None,
            "rejected": 0,
        }
        if available:
            body = blocks[0]["text"]
            total += len(body.encode())
            if total > MAX_TEXT:
                raise storage.ResultInvalid("native_projection_byte_limit")
            row.update(
                text=body, text_sha256=hashlib.sha256(body.encode()).hexdigest(), content_pointer="/content/0/text"
            )
            outcome.update(
                status="processed", code="", attempted=True, shown_codepoints=len(body), total_codepoints=len(body)
            )
            if body:
                records.append(
                    NativeRecord(source_raw_id=uid, content=body, content_sha256=row["text_sha256"], provenance_ref=uid)
                )
        support[uid] = row
        outcomes.append(outcome)
    return support, outcomes, records


def _external_candidates(batch, support):
    """Preserve every real worker family and exact support without the shared page.

    Inputs: actual CandidateBatch and verified projection support. Outputs: lossless
    native profile families. Effects: memory only; donor keys are candidates, not
    issued graph/assertion identities. Full-source quotes become reversible refs.
    """
    families = {name: copy.deepcopy(getattr(batch, name)) for name in FAMILIES}
    families = {name: [item.model_dump(mode="json") for item in items] for name, items in families.items()}
    entities = {item["key"]: item for item in families["entities"]}
    for family in ("entities", "facts", "events", "rejections", "failures"):
        for candidate in families[family]:
            uid = candidate.get("source_raw_id") or candidate["provenance"]["source_raw_id"]
            body = support[uid]["text"]
            candidate["support_ref"] = "/support/" + uid
            if family == "entities":
                p = candidate["provenance"]
                start, end = p["span_start"], p["span_end"]
                if (
                    type(start) is not int
                    or type(end) is not int
                    or not 0 <= start < end <= len(body)
                    or body[start:end] != p["evidence_quote"]
                ):
                    raise storage.ResultInvalid("native_entity_support_invalid")
                candidate["occurrence"] = {
                    "start": start,
                    "end": end,
                    "span_unit": "unicode_codepoint",
                    "support_ref": "/support/" + uid,
                }
            if family == "facts":
                endpoints = {}
                for role in ("subject", "object"):
                    endpoint = entities.get(candidate[role + "_key"])
                    if endpoint is None or endpoint["provenance"]["source_raw_id"] != uid:
                        raise storage.ResultInvalid("native_fact_endpoint_missing")
                    endpoints[role] = {"candidate_key": endpoint["key"], "occurrence": endpoint["occurrence"]}
                candidate["endpoints"] = endpoints
            if family in {"events", "rejections"} and candidate.get("source_support"):
                literal = candidate["source_support"]
                if (
                    literal["source"]["evidence_quote"] != body
                    or body[literal["trigger_start"] : literal["trigger_end"]] != literal["trigger_text"]
                ):
                    raise storage.ResultInvalid("native_event_support_invalid")
                literal["span_unit"] = "unicode_codepoint"

            # Preserve full-source values reversibly, once per unit, outside history.
            def references(value):
                """Replace repeated full-source string fields by exact support refs; memory-only."""
                if isinstance(value, dict):
                    return {k: references(v) for k, v in value.items()}
                if isinstance(value, list):
                    return [references(v) for v in value]
                if isinstance(value, str) and body and value == body:
                    return {"retained_text_ref": "/support/" + uid + "/text"}
                return value

            candidate_copy = references(candidate)
            candidate.clear()
            candidate.update(candidate_copy)
    return families


def hydrate(value, support):
    """Reopen full-source references losslessly; inputs external section/support, output worker values, no I/O."""
    if isinstance(value, dict):
        if set(value) == {"retained_text_ref"}:
            match = re.fullmatch(r"/support/([0-9a-f-]{36})/text", value["retained_text_ref"])
            if not match or match[1] not in support or "text" not in support[match[1]]:
                raise storage.ResultInvalid("native_support_reference_invalid")
            return support[match[1]]["text"]
        return {k: hydrate(v, support) for k, v in value.items()}
    if isinstance(value, list):
        return [hydrate(v, support) for v in value]
    return value


def validate_bundle(bundle):
    """Check the additive native profile without weakening legacy envelope validation.

    Inputs: external bundle. Outputs: none/error. Effects: pure validation. Keep
    every selected outcome, donor family and exact native support association.
    """
    if bundle.get("profile") != PROFILE or bundle.get("classification") != "ai_context":
        raise storage.ResultInvalid("native_profile_invalid")
    request = bundle["request"]
    if validate_authorized(request["authority"]) != request:
        raise storage.ResultInvalid("native_request_changed")
    units = request["authority"]["units"]
    support = bundle.get("support", {})
    coverage = bundle.get("coverage", {})
    if (
        set(support) != {u["unit_id"] for u in units}
        or not isinstance(coverage.get("outcomes"), list)
        or len(coverage["outcomes"]) != len(units)
    ):
        raise storage.ResultInvalid("native_coverage_incomplete")
    outcomes_by_id = {}
    for unit, outcome in zip(units, coverage["outcomes"]):
        uid = unit["unit_id"]
        row = support[uid]
        if (
            row.get("observation") != unit["observation"]
            or row.get("unit_revision") != unit["unit_revision"]
            or outcome.get("unit_id") != uid
            or outcome.get("status") not in {"processed", "unsupported", "failed"}
            or type(outcome.get("attempted")) is not bool
            or type(outcome.get("rejected")) is not int
            or outcome["rejected"] < 0
            or row.get("classification") != "ai_context"
            or row.get("span_unit") != "unicode_codepoint"
        ):
            raise storage.ResultInvalid("native_support_changed")
        outcomes_by_id[uid] = outcome
        if "text" in row and (
            row["text_sha256"] != hashlib.sha256(row["text"].encode()).hexdigest()
            or outcome["total_codepoints"] != len(row["text"])
        ):
            raise storage.ResultInvalid("native_projection_changed")
        if outcome["status"] == "unsupported":
            if (
                "text" in row
                or outcome["attempted"]
                or outcome["shown_codepoints"] != 0
                or outcome["total_codepoints"] is not None
            ):
                raise storage.ResultInvalid("native_unsupported_coverage_changed")
        elif (
            not outcome["attempted"]
            or "text" not in row
            or type(outcome["shown_codepoints"]) is not int
            or outcome["shown_codepoints"] != len(row["text"])
        ):
            raise storage.ResultInvalid("native_processed_coverage_changed")
    if any(not isinstance(bundle.get(family), list) for family in FAMILIES):
        raise storage.ResultInvalid("native_families_missing")
    counts = {
        "selected": len(units),
        "attempted": sum(o["attempted"] for o in coverage["outcomes"]),
        **{s: sum(o["status"] == s for o in coverage["outcomes"]) for s in ("processed", "unsupported", "failed")},
        "rejected": len(bundle["rejections"]),
        "rejected_records": sum(o["rejected"] > 0 for o in coverage["outcomes"]),
    }
    if coverage.get("counts") != counts or sum(o["rejected"] for o in coverage["outcomes"]) != counts["rejected"]:
        raise storage.ResultInvalid("native_coverage_changed")
    from server.analysis.semantica_contracts import (
        EntityCandidate,
        FactCandidate,
        EventCandidate,
        ExtractionRejection,
        ExtractionFailure,
    )

    models: dict[str, type[BaseModel]] = dict(
        zip(FAMILIES, (EntityCandidate, FactCandidate, EventCandidate, ExtractionRejection, ExtractionFailure))
    )
    entities = {}
    failures = set()
    rejection_counts = {uid: 0 for uid in support}
    for family in FAMILIES:
        for encoded in bundle[family]:
            item = hydrate(encoded, support)
            uid = item.get("source_raw_id") or item.get("provenance", {}).get("source_raw_id")
            if uid not in support or item.get("support_ref") != "/support/" + uid:
                raise storage.ResultInvalid("native_candidate_unit_changed")
            if family == "failures":
                if (
                    uid in failures
                    or item["error"] != "semantica_record_extraction_failed"
                    or outcomes_by_id[uid]["status"] != "failed"
                ):
                    raise storage.ResultInvalid("native_failure_changed")
                failures.add(uid)
            elif outcomes_by_id[uid]["status"] != "processed":
                raise storage.ResultInvalid("native_failed_record_products")
            if family == "rejections":
                rejection_counts[uid] += 1
            if "provenance" in item:
                p = item["provenance"]
                if (
                    p["source_raw_table"] != "retained_native_projection"
                    or p["source_provenance_ref"] != uid
                    or p["source_content_sha256"] != support[uid].get("text_sha256")
                ):
                    raise storage.ResultInvalid("native_candidate_provenance_changed")
            if family == "entities":
                p = item["provenance"]
                span = item.get("occurrence", {})
                if (
                    span
                    != {
                        "start": p["span_start"],
                        "end": p["span_end"],
                        "span_unit": "unicode_codepoint",
                        "support_ref": "/support/" + uid,
                    }
                    or type(span["start"]) is not int
                    or type(span["end"]) is not int
                    or not 0 <= span["start"] < span["end"] <= len(support[uid]["text"])
                    or support[uid]["text"][span["start"] : span["end"]] != p["evidence_quote"]
                ):
                    raise storage.ResultInvalid("native_occurrence_changed")
                entities[item["key"]] = copy.deepcopy(item)
            if family == "facts":
                for role in ("subject", "object"):
                    endpoint = entities.get(item[role + "_key"])
                    if (
                        not endpoint
                        or endpoint["provenance"]["source_raw_id"] != uid
                        or item.get("endpoints", {}).get(role)
                        != {"candidate_key": endpoint["key"], "occurrence": endpoint["occurrence"]}
                    ):
                        raise storage.ResultInvalid("native_fact_endpoint_changed")
            if item.get("source_support"):
                literal = item["source_support"]
                if (
                    literal.get("span_unit") != "unicode_codepoint"
                    or literal["source"]["source_raw_id"] != uid
                    or literal["source"]["evidence_quote"] != support[uid]["text"]
                ):
                    raise storage.ResultInvalid("native_literal_support_changed")
                literal.pop("span_unit")
            for key in ("support_ref", "occurrence", "endpoints"):
                item.pop(key, None)
            models[family].model_validate(item)
    if failures != {uid for uid, o in outcomes_by_id.items() if o["status"] == "failed"} or any(
        o["rejected"] != rejection_counts[uid] for uid, o in outcomes_by_id.items()
    ):
        raise storage.ResultInvalid("native_outcome_products_changed")


def _summary(ref, bundle):
    """Return content-free exact result/version/section references; input committed bundle, no I/O."""
    raw = storage._json(bundle)
    digest = hashlib.sha256(raw).hexdigest()
    return {
        "profile": PROFILE,
        "result_version": digest,
        "result_ref": ref,
        "sha256": digest,
        "bytes": len(raw),
        **{name: {"result_ref": ref, "pointer": "/" + name} for name in ("request", "support", "coverage")},
    }


def produce(authority, master_root: Path, original_root: Path):
    """Run one real Semantica extraction against exact issued native observations.

    Inputs: private authority and deployment roots. Outputs: compact receipt.
    Effects: actual native reads, pure donor execution, immutable external write.
    Replays revalidate source authority then reopen identical bytes without extraction.
    """
    request = validate_authorized(authority)
    if not master_root.is_absolute() or not original_root.is_absolute():
        raise storage.ResultInvalid("native_roots_invalid")
    support, outcomes, records = _open_units(authority, master_root, original_root)
    from importlib.metadata import version
    import platform

    producer = {
        "application_revision": application_revision(),
        "python": platform.python_version(),
        "pydantic": version("pydantic"),
        "profile": PROFILE,
    }
    pin = {"request_id": request["request_id"], "extractor": "semantica"}
    path = storage._root() / STAGE / (storage._key(pin) + ".json")
    if path.exists():
        saved = storage._read(path.as_uri(), pin, STAGE)
        if (
            saved.get("profile") != PROFILE
            or saved["request"] != request
            or saved.get("producer") != producer
            or saved["support"] != support
        ):
            raise storage.ResultInvalid("native_replay_binding_changed")
        validate_bundle(saved)
        return _summary(path.as_uri(), saved)
    from server.analysis.semantica_worker import SemanticaPatternWorker

    worker = SemanticaPatternWorker()
    families: dict[Any, list[Any]] = {name: [] for name in FAMILIES}
    if records:
        # NativeBatch is the worker's structural input without normalized provenance (see its docstring); the
        # worker reads only batch_id, matter_id and the records' fields, so it stands in for ExtractionBatch.
        batch = worker.extract(
            cast(
                "ExtractionBatch",
                NativeBatch(
                    batch_id=request["request_id"],
                    matter_id=authority["selection"]["scope"]["matter_id"],
                    records=tuple(records),
                ),
            )
        )
        families = _external_candidates(batch, support)
    failed = {f["source_raw_id"] for f in families["failures"]}
    for outcome in outcomes:
        uid = outcome["unit_id"]
        if uid in failed:
            outcome.update(status="failed", code="semantica_record_extraction_failed")
        outcome["rejected"] = sum(r["source_raw_id"] == uid for r in families["rejections"])
    counts = {
        "selected": len(outcomes),
        "attempted": sum(o["attempted"] for o in outcomes),
        **{s: sum(o["status"] == s for o in outcomes) for s in ("processed", "unsupported", "failed")},
        "rejected": len(families["rejections"]),
        "rejected_records": sum(o["rejected"] > 0 for o in outcomes),
    }
    data = {
        "profile": PROFILE,
        "classification": "ai_context",
        "request": request,
        "producer": producer,
        "extractor_version": worker.extractor_version,
        "config_sha256": worker.config_sha256,
        "support": support,
        "coverage": {"outcomes": outcomes, "counts": counts},
        **families,
        "family_coverage": {
            "entities": "pattern_identity_labels",
            "facts": "pattern_relations_with_literal_endpoints",
            "events": "supported_calendar_intervals",
            "rejections": "preserved",
            "failures": "record_atomic",
            "statements": "unsupported",
            "graph_endpoint_mapping": "unsupported",
        },
    }
    validate_bundle(data)
    ref = storage._save(path, pin, STAGE, data)
    saved = storage._read(ref, pin, STAGE)
    storage.read_exact(
        ref,
        root=storage._root(),
        sha256=hashlib.sha256(storage._json(saved)).hexdigest(),
        byte_length=len(storage._json(saved)),
    )
    return _summary(ref, saved)


def main():
    """Run the private bounded Go subprocess contract; refs in, receipt/fixed error out, local I/O only."""
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise storage.ResultInvalid("native_input_limit")
        authority = storage.parse(raw)
        # Donor presentation output never becomes protocol or history text.
        with redirect_stdout(StringIO()):
            receipt = produce(
                authority,
                Path(os.environ.get("NATIVE_REVIEW_MASTER_ROOT", "")),
                Path(os.environ.get("NATIVE_REVIEW_ORIGINAL_ROOT", "")),
            )
        response = {"receipt": receipt}
    except Exception:
        response = {"dependency": "native_producer_refused"}
    sys.stdout.buffer.write(storage._json(response))


if __name__ == "__main__":
    main()
