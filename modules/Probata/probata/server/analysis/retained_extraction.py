"""Bridge a pinned portable AI selection to one retained Semantica result.

Inputs: exact master reference, unit IDs and operation identity. Outputs: only
references, attribution and counters. Effects: bounded closure reads and immutable
derived writes through the existing AI content writer; no PG, network or model.
Choose for portable AI units, never the normalized human-message page route.
These integrity checks bind optional extraction to an already retained master;
they are not prerequisites for context ingestion, storage or search.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import asdict
from pathlib import Path, PurePosixPath
from typing import Any

from server.analysis import retained_result_io as retained
from server.analysis.portable_master.reopen import MasterInvalid, reopen
from server.analysis.retained_extraction_contracts import RetainedPageRequest, RetainedSourceRef
from server.tools.extractors.entity_events.pages import Message

VERSION = "retained-page-v3"
STAGE = "retained_extraction"
MAX_UNITS = 200
MAX_TEXT_BYTES = 2 * 1024 * 1024


def _identity(value: Any) -> bool:
    """Check bounded reference strings; input: scalar; output: bool; no effects."""
    return isinstance(value, str) and 0 < len(value) <= 300 and not re.search(r"[\x00-\x20]", value)


def _source_path(request: RetainedPageRequest) -> Path:
    """Validate reference-only input and confine reads to the configured master root.

    Inputs: typed request. Outputs: materialized closure path. Effects: path checks
    only; choose before opening any source or returning a prior receipt.
    """
    source = request.source
    if request.operating_mode != "LIVE":
        raise MasterInvalid("explicit LIVE mode is required; isolated DEV result storage is not implemented")
    if not _identity(request.request_id) or request.extractor != "semantica":
        raise MasterInvalid("invalid operation identity or unsupported retained extractor")
    if not isinstance(source, RetainedSourceRef) or not _identity(source.master_id):
        raise MasterInvalid("an exact retained master identity is required")
    if type(source.generation) is not int or source.generation < 1:
        raise MasterInvalid("an exact positive master generation is required")
    if (
        not isinstance(source.manifest_sha256, str)
        or not re.fullmatch(r"[0-9a-f]{64}", source.manifest_sha256)
        or type(source.manifest_bytes) is not int
        or not 0 < source.manifest_bytes <= 16 * 1024 * 1024
    ):
        raise MasterInvalid("an exact manifest digest and byte length are required")
    if (
        not isinstance(request.unit_ids, list)
        or not 1 <= len(request.unit_ids) <= MAX_UNITS
        or any(not _identity(unit) for unit in request.unit_ids)
        or len(set(request.unit_ids)) != len(request.unit_ids)
    ):
        raise MasterInvalid("select between 1 and 200 distinct bounded unit identities")
    if not isinstance(source.closure, str) or not 0 < len(source.closure) <= 1024:
        raise MasterInvalid("a bounded materialized closure locator is required")
    relative = PurePosixPath(source.closure)
    if (
        relative.is_absolute()
        or source.closure != relative.as_posix()
        or any(p in (".", "..") or p.endswith((".", " ")) for p in relative.parts)
        or re.search(r"[\\:\x00-\x20]", source.closure)
    ):
        raise MasterInvalid("invalid materialized closure locator")
    root_text = os.environ.get("AI_MASTER_ROOT", "")
    if not root_text or not Path(root_text).is_absolute():
        raise MasterInvalid("AI_MASTER_ROOT must be an explicit absolute materialization root")
    path = Path(root_text)
    for part in ("", *relative.parts):
        path = path / part
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise MasterInvalid("materialized closure links are not allowed")
    if not path.resolve().is_relative_to(Path(root_text).resolve()):
        raise MasterInvalid("materialized closure escaped its configured root")
    return path


def _tool_revision() -> str:
    """Fingerprint the existing pattern adapter and implementations for retry binding.

    Inputs: installed source files. Outputs: application revision. Effects: small
    code reads only. Choose over reusing old results after a tool code change.
    """
    server = Path(__file__).resolve().parents[1]
    names = [
        "analysis/semantica_worker.py",
        "analysis/semantica_contracts.py",
        "tools/extractors/entity_events/semantica_extractor.py",
        "tools/extractors/entity_events/pages.py",
        "vendored/semantica/semantica/semantic_extract/methods.py",
        "vendored/semantica/semantica/semantic_extract/event_detector.py",
        "vendored/semantica/semantica/semantic_extract/ner_extractor.py",
    ]
    return retained._key([[name, hashlib.sha256((server / name).read_bytes()).hexdigest()] for name in names])


def _read_result(ref: str, pin: dict) -> dict:
    """Reopen an existing immutable result with the original writer's validation.

    Inputs: file URI and operation pins. Outputs: verified stored bundle. Effects:
    bounded file read. The portable reader accepts canonical file URIs on either OS.
    """
    return retained._read(ref, pin, STAGE)


def _summary(ref: str, bundle: dict) -> dict:
    """Return only persisted counters and references to orchestration callers.

    Inputs: committed result. Outputs: bounded receipt without quotes or errors.
    Effects: none. Choose over returning the extractor's inline page to history.
    """
    return {
        "request_id": bundle["request"]["request_id"],
        "source": bundle["request"]["source"],
        "operating_mode": bundle["request"]["operating_mode"],
        "extractor": bundle["request"]["extractor"],
        "extractor_version": bundle["extractor_version"],
        "tool_revision": bundle["tool_revision"],
        "status": bundle["status"],
        "result_ref": ref,
        "receipt_ref": ref,
        "result_sha256": hashlib.sha256(retained._json(bundle)).hexdigest(),
        "result_bytes": len(retained._json(bundle)),
        **bundle["counts"],
    }


def _ground_page(page: dict, window: list[Message], support: dict) -> None:
    """Bind returned mentions to exact retained text spans without guessing offsets.

    Inputs: tool page, selected text and source support. Outputs: enriched page.
    Effects: in-memory only. Preserve repeated literal occurrences separately;
    reject unsupported record IDs or nonliteral mentions instead of fabricating links.
    """
    bodies = {message.record_id: message.body for message in window}
    if page.get("extractor") != "semantica" or page.get("messages") != len(window):
        raise MasterInvalid("extractor attribution or window coverage differs")
    for kind in ("people", "places", "organizations"):
        for entity in page[kind]:
            for mention in entity["mentions"]:
                unit_id, text = mention["record_id"], mention["text"]
                if unit_id not in bodies or not isinstance(text, str) or not text:
                    raise MasterInvalid("extractor mention has no selected source support")
                starts = [match.start() for match in re.finditer("(?=" + re.escape(text) + ")", bodies[unit_id])]
                if not starts:
                    raise MasterInvalid("extractor mention cannot be grounded literally")
                mention["source_spans"] = [
                    {**support[unit_id], "start": start, "end": start + len(text)} for start in starts
                ]
    for event in page["events"]:
        if event["record_id"] not in support:
            raise MasterInvalid("extractor event has no selected source support")
        event["source_support"] = support[event["record_id"]]


def open_retained_component(unit: dict, mapping: dict, units: dict) -> Any:
    """Resolve one exact native contribution without substituting the unit's primary value.

    Inputs: pinned locator row, its unit and available unit lookup. Output: the
    original source-specific value in worker memory. Effects: none; choose for
    v1/v2 native component openings, never an inferred phrase-level original span.
    Missing or ambiguous v2 contributions cannot fall back to propria.native.
    """
    from server.analysis.portable_master.native import source_value

    ref = {"source_id": mapping.get("source_version_id"), "locator": mapping.get("native_locator")}
    if (
        mapping.get("unit_id") != unit["id"]
        or mapping.get("branch_id") != unit.get("branch_id")
        or mapping.get("precision") != "native_component"
        or ref not in unit["source_refs"]
    ):
        raise MasterInvalid("native component binding differs")
    extensions = unit.get("extensions", {})
    if mapping.get("contract") == "ai-master-locator/v1":
        if (
            mapping.get("native_value_pointer") != "/extensions/propria.native"
            or "propria.native" not in extensions
            or any(c.get("source_ref") == ref for c in extensions.get("propria.contributions", []))
        ):
            raise MasterInvalid("v1 mapping cannot select a factored contribution")
    elif mapping.get("contract") == "ai-master-locator/v2":
        if (
            mapping.get("native_value_pointer") != "/extensions/propria.contributions"
            or mapping.get("native_resolver") != "source-native-value/v1"
        ):
            raise MasterInvalid("unsupported native contribution resolver")
        contributions = extensions.get("propria.contributions", [])
        if (
            not isinstance(contributions, list)
            or len([c for c in contributions if isinstance(c, dict) and c.get("source_ref") == ref]) != 1
        ):
            raise MasterInvalid("exact native contribution is missing or ambiguous")
    else:
        raise MasterInvalid("unsupported native locator contract")
    return source_value(unit, ref, units)


def run_retained_page(request: RetainedPageRequest) -> dict:
    """Invoke Semantica once for a bounded portable selection and reopen its result.

    Inputs: exact references and selected unit IDs. Outputs: attributed receipt
    and counts; complete page/support/outcomes stay in the retained result file.
    Effects: closure reads, one model-free tool call, immutable derived write.
    A repeat after commit reopens the receipt; changed pins fail. Concurrent
    pre-commit calls may compute twice, but conflicting results never overwrite.
    Choose for AI sources without PG admission, extraction staging or promotion.
    """
    path = _source_path(request)
    if not os.environ.get("AI_CONTENT_ROOT"):
        raise MasterInvalid("AI_CONTENT_ROOT must explicitly name retained result storage")
    revision = _tool_revision()
    binding = {"request": asdict(request), "bridge_version": VERSION, "tool_revision": revision}
    pin = {"request_id": request.request_id, "extractor": request.extractor}
    result_path = retained._root() / STAGE / (retained._key(pin) + ".json")
    if result_path.exists():
        bundle = _read_result(result_path.as_uri(), pin)
        if any(bundle.get(key) != value for key, value in binding.items()):
            raise MasterInvalid("operation identity already belongs to different pins, selection or tool revision")
        return _summary(result_path.as_uri(), bundle)

    source = request.source
    master = reopen(
        path, {"algorithm": "sha256", "value": source.manifest_sha256, "byte_length": source.manifest_bytes}
    )
    if master.manifest["master_id"] != source.master_id or master.manifest["generation"] != source.generation:
        raise MasterInvalid("master identity/generation differs from requested source")
    by_id = {unit["id"]: unit for unit in master.records["units"]}
    if any(unit_id not in by_id for unit_id in request.unit_ids):
        raise MasterInvalid("a selected unit is absent from this exact master")
    window: list[Any] = []
    support: dict[Any, Any] = {}
    outcomes: list[Any] = []
    text_bytes = 0
    for unit_id in request.unit_ids:
        unit = by_id[unit_id]
        blocks = unit["content"]
        native_mappings = []
        mapping_invalid = False
        if unit["kind"] in {"chat.node", "chat.message"} and set(master.manifest.get("profiles", [])) & {
            "propria.chatgpt-native:0.1",
            "propria.claude-native:0.1",
            "propria.gemini-native:0.1",
        }:
            for row in master.manifest.get("extensions", {}).get("propria.locators", []):
                if not isinstance(row, dict) or row.get("unit_id") != unit_id:
                    continue
                try:
                    if row.get("master_id") != source.master_id or row.get("generation") != source.generation:
                        raise MasterInvalid("native mapping generation differs")
                    open_retained_component(unit, row, by_id)
                    native_mappings.append(row)
                except (MasterInvalid, TypeError, KeyError, AttributeError):
                    mapping_invalid = True
        if mapping_invalid:
            outcomes.append({"unit_id": unit_id, "status": "unsupported", "code": "invalid_native_mapping"})
            continue
        # This bounded adapter deliberately does not flatten mixed blocks or tool
        # payloads into fabricated message text. Those units remain explicit gaps.
        supported = (
            (unit["kind"] == "chat.message" or bool(native_mappings))
            and len(blocks) == 1
            and blocks[0]["type"] == "text"
            and isinstance(blocks[0].get("text"), str)
        )
        if not supported:
            outcomes.append({"unit_id": unit_id, "status": "unsupported", "code": "requires_typed_content_adapter"})
            continue
        body = blocks[0]["text"]
        text_bytes += len(body.encode("utf-8"))
        if text_bytes > MAX_TEXT_BYTES:
            raise MasterInvalid("selected text exceeds the explicit tool byte budget")
        # ordinal is selection-window position, never an invented source clock/order.
        window.append(Message(unit_id, len(window), None, body))
        support[unit_id] = {
            "master_id": source.master_id,
            "generation": source.generation,
            "unit_id": unit_id,
            "source_refs": unit["source_refs"],
            "content_pointer": "/content/0/text",
            "text_length": len(body),
            **{k: unit[k] for k in ("branch_id", "time", "order") if k in unit},
        }
        if native_mappings:
            support[unit_id].update(
                native_component_locators=native_mappings, text_origin="retained_content_projection"
            )
        outcomes.append({"unit_id": unit_id, "status": "processed"})

    from server.tools.extractors.entity_events import semantica_extractor

    page: dict = {}
    status = "partial" if len(window) != len(request.unit_ids) else "success"
    if not window:
        status = "unsupported"
    else:
        try:
            page = semantica_extractor.extract_page(window, -1)
            _ground_page(page, window, support)
        except Exception:  # noqa: BLE001 - tool boundary must not leak provider/source exceptions
            # Arbitrary extractor errors may contain source text. Keep transport
            # failure reporting content-free and preserve each selected outcome.
            status = "failed"
            page = {}
            for outcome in outcomes:
                if outcome["status"] == "processed":
                    outcome.update(status="failed", code="extractor_failed")
    counts = {
        "selected": len(request.unit_ids),
        "processed": len(window) if page else 0,
        "unsupported": len(request.unit_ids) - len(window),
        "failed": len(window) if status == "failed" else 0,
        "entities": sum(len(page.get(kind, [])) for kind in ("people", "places", "organizations")),
        "events": len(page.get("events", [])),
    }
    ref = retained._save(
        result_path,
        pin,
        STAGE,
        {
            **binding,
            "classification": "ai_context",
            "status": status,
            "extractor_version": page.get("extractor_version", ""),
            "page": page,
            "support": support,
            "outcomes": outcomes,
            "counts": counts,
        },
    )
    return _summary(ref, _read_result(ref, pin))
