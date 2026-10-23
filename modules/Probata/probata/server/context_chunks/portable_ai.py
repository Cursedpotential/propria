"""Map loaded U03 portable AI units to topic projections and exact source openings.

Inputs: portable 0.1.0 manifest/units, explicitly selected Chonkie engine/recipe.
Outputs: reference-bound chunks, deltas and source-open data. Effects: none except
the selected chunker's computation. No source hash, approval, extraction result,
PG body or cold-integrity receipt is required. Pick for loaded portable masters;
legacy export-index ranges remain a different, explicitly less precise contract.
"""

from __future__ import annotations

import copy
import json
import re
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from server.analysis.portable_master.validation import structural

MAX_UNITS = 10000
MAX_CHARS = 2 * 1024 * 1024
MAX_CHUNKS = 256
CONTRACT = "portable-ai-source/v1"


def canonical(value: Any) -> str:
    """Serialize derivative projection metadata; input: JSON value; output: text; no I/O.

    Choose for cache equality, never source authenticity or custody hashing.
    """
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _identity(value: Any) -> str:
    """Name a derived projection object; input: content/config tuple; output: UUID; no I/O.

    This is a retry/cache identity, not a hash requirement on original context.
    """
    return str(uuid5(NAMESPACE_URL, "propria-portable-ai-topic/v1|" + canonical(value)))


def _loaded(manifest: dict, units: list[dict]) -> dict[str, dict]:
    """Check loaded references without demanding source digests or successful extraction.

    Inputs: U03 manifest and units. Output: unit lookup. Effects: none. Validate
    source/branch identity here; whole-package integrity remains U03's separate tool.
    """
    if (
        manifest.get("schema_version") != "0.1.0"
        or manifest.get("classification") != "ai_context"
        or not isinstance(manifest.get("master_id"), str)
        or not manifest["master_id"]
        or type(manifest.get("generation")) is not int
        or manifest["generation"] < 1
    ):
        raise ValueError("an explicit portable AI master ID/generation is required")
    if len(units) > MAX_UNITS:
        raise ValueError("portable projection exceeds unit budget")
    sources = {s["id"] for s in manifest["sources"]}
    by_id = {}
    for unit in units:
        if structural(unit, "unit") or unit["classification"] != "ai_context":
            raise ValueError("invalid AI portable unit")
        if unit["id"] in by_id:
            raise ValueError(
                "duplicate composed unit ID; composition must be resolved by U03"
            )
        if any(ref["source_id"] not in sources for ref in unit["source_refs"]):
            raise ValueError("unit references an unknown source")
        by_id[unit["id"]] = unit
    return by_id


def native_components(manifest: dict, unit: dict) -> list[dict]:
    """Resolve U03 native-component rows separately from retained-text phrase spans.

    Inputs: loaded manifest/unit. Output: exact ai-master-locator/v1 rows, or []
    for older packages without the extension. Effects: none. These coordinates
    never establish phrase offsets in original exports or provider branch IDs.
    """
    rows = manifest.get("extensions", {}).get("propria.locators", [])
    if not isinstance(rows, list):
        raise ValueError("native component mapping is not a row list")  # noqa: TRY004 - mapping validation contract
    selected = [
        row
        for row in rows
        if isinstance(row, dict) and row.get("unit_id") == unit["id"]
    ]
    for row in selected:
        if (
            row.get("contract") not in ("ai-master-locator/v1", "ai-master-locator/v2")
            or row.get("master_id") != manifest["master_id"]
            or row.get("generation") != manifest["generation"]
            or row.get("branch_id") != unit.get("branch_id")
            or row.get("precision") != "native_component"
            or (row.get("contract") == "ai-master-locator/v1" and row.get("native_value_pointer") != "/extensions/propria.native")
            or (row.get("contract") == "ai-master-locator/v2" and (row.get("native_value_pointer") != "/extensions/propria.contributions"
                or row.get("native_resolver") != "source-native-value/v1"))
            or {
                "source_id": row.get("source_version_id"),
                "locator": row.get("native_locator"),
            }
            not in unit["source_refs"]
        ):
            raise ValueError("native component mapping differs from the retained unit")
    return copy.deepcopy(selected)


def prepare(
    manifest: dict,
    units: list[dict],
    *,
    engine: Any = None,
    recipe: str | None = None,
    chunker_name: str | None = None,
    neural_reason: str | None = None,
    upstream_stage_refs: dict | None = None,
) -> dict:
    """Chunk loaded, previously split AI content with an explicit Chonkie selection.

    Inputs: U03 portable records and optional recording/test engine with firsts().
    Output: bounded projection with exact unit/block/codepoint mappings. Effects:
    selected server chunker computation only, no storage or embedding. A supplied
    test engine requires its own explicit recipe and never claims model inference.
    Scan/tag and split are separate upstream operations; optional retained receipt
    refs record them, never gate original context storage. No stale Neural default
    is inherited; a task-specific Neural selection requires its reason.
    """
    _loaded(manifest, units)
    if engine is None:
        if not chunker_name:
            raise ValueError(
                "select a registered Chonkie chunker explicitly after scan/tag and split"
            )
        if chunker_name.startswith("neural_") and not (neural_reason or "").strip():
            raise ValueError("Neural chunking requires a task-specific reason")
        from server.context_chunks.chunker import _built, chunker_version

        recipe = chunker_version(chunker_name, 0)
        engine = _built(chunker_name)
    elif not recipe:
        raise ValueError("an injected engine requires an explicit recipe")
    groups: dict[str | None, list[dict]] = {}
    issues, omitted, total = [], [], 0
    ordered = units
    if all(type(u.get("order")) is int for u in units):
        ordered = sorted(units, key=lambda u: u["order"])
    elif units:
        issues.append("Some ordering is unknown; retained file order is used.")
    for unit in ordered:
        try:
            components = native_components(manifest, unit)
        except ValueError as exc:
            components = []
            issues.append(f"{unit['id']}: {exc}; retained text remains searchable.")
        for block_index, block in enumerate(unit["content"]):
            if block["type"] == "asset":
                omitted.append(
                    {
                        "unit_id": unit["id"],
                        "block_index": block_index,
                        "asset_id": block["asset_id"],
                        "reason": "Asset bytes remain in the master asset reader.",
                    }
                )
                continue
            text = (
                block["text"] if block["type"] == "text" else canonical(block["value"])
            )
            total += len(text)
            if total > MAX_CHARS:
                raise ValueError("portable projection exceeds text budget")
            if text:
                groups.setdefault(unit.get("branch_id"), []).append(
                    {
                        "unit_id": unit["id"],
                        "block_index": block_index,
                        "text": text,
                        "representation": "text"
                        if block["type"] == "text"
                        else "structured-json",
                        "source_refs": copy.deepcopy(unit["source_refs"]),
                        "native_components": components,
                    }
                )
    chunks = []
    for branch, blocks in groups.items():
        # Keep full blocks verbatim. The selected engine decides topic boundaries; never
        # index one AI message per object or infer boundaries from export copies.
        firsts = engine.firsts([b["text"] for b in blocks])
        if (
            not isinstance(firsts, list)
            or not firsts
            or firsts[0] != 0
            or any(type(i) is not int or not 0 <= i < len(blocks) for i in firsts)
            or firsts != sorted(set(firsts))
        ):
            raise ValueError("chunker returned invalid block boundaries")
        for start, stop in zip(firsts, [*firsts[1:], len(blocks)]):
            members = blocks[start:stop]
            body = "\n\n".join(b["text"] for b in members)
            spans, offset = [], 0
            for block in members:
                spans.append(
                    {
                        **block,
                        "render_start": offset,
                        "render_end": offset + len(block["text"]),
                    }
                )
                offset += len(block["text"]) + 2
            identity = [
                manifest["master_id"],
                branch,
                recipe,
                [
                    [s["unit_id"], s["block_index"], s["text"], s["representation"]]
                    for s in spans
                ],
            ]
            object_id = _identity(identity)
            refs = {canonical(ref): ref for s in spans for ref in s["source_refs"]}
            native = {
                canonical(row): row for s in spans for row in s["native_components"]
            }
            properties = {
                "text": body,
                "record_kind": "ai_master_topic",
                "master_id": manifest["master_id"],
                "branch_id": branch or "",
                "recipe": recipe,
                "content_key": object_id,
                "source_refs_json": canonical(list(refs.values())),
                "native_components_json": canonical(list(native.values())),
            }
            chunks.append({"id": object_id, "properties": properties, "spans": spans})
            if len(chunks) > MAX_CHUNKS:
                raise ValueError("portable projection exceeds chunk budget")
    return {
        "contract": "portable-ai-projection/v1",
        "master_id": manifest["master_id"],
        "generation": manifest["generation"],
        "recipe": recipe,
        "stage": "chunk",
        "upstream_stage_refs": copy.deepcopy(upstream_stage_refs or {}),
        "neural_reason": neural_reason,
        "chunks": chunks,
        "issues": issues,
        "unindexed_blocks": omitted,
        "origin": "ai",
        "promotion_policy": "forbidden",
    }


def from_segment_chunks(
    manifest: dict,
    units: list[dict],
    records: list[dict],
    chunks: list[dict],
    construction: dict,
    *,
    upstream_stage_refs: dict | None = None,
) -> dict:
    """Map the existing scan/tag/split/sentence-chunk output to exact portable units.

    Inputs: U03 records, U18 segment_chunks input/output, recorded recipe and stage
    references. Outputs: publication plan with native pins and segment metadata.
    Effects: none; never runs a model or combines separate Activities. Select for
    the existing ai_context_segments pipeline, not the fixture firsts() adapter.
    Each input record explicitly carries unit_id/block_index; correspondence is
    verified against full native blocks, never inferred from text or ordinals.
    """
    by_id = _loaded(manifest, units)
    if not construction or len(chunks) > MAX_CHUNKS or len(records) > MAX_UNITS:
        raise ValueError(
            "bounded chunks and an explicit upstream construction are required"
        )
    grouped, record_map = {}, {}
    for record in records:
        key = record["record_id"]
        if key in record_map:
            raise ValueError("duplicate upstream record identity")
        unit = by_id.get(record.get("unit_id"))
        index = record.get("block_index")
        if (
            unit is None
            or type(index) is not int
            or not 0 <= index < len(unit["content"])
        ):
            raise ValueError("upstream record lacks an exact unit/block reference")
        block = unit["content"][index]
        body = (
            block.get("text")
            if block["type"] == "text"
            else canonical(block.get("value"))
        )
        if block["type"] == "asset" or record["body"] != body:
            raise ValueError("upstream record differs from the complete retained block")
        ci = record["conversation_index"]
        grouped.setdefault(ci, []).append(record)
        record_map[key] = (record, unit, block)
    joined, offsets = {}, {}
    for ci, members in grouped.items():
        cursor = 0
        for record in members:
            offsets[record["record_id"]] = cursor
            cursor += len(record["body"]) + 2
        joined[ci] = "\n\n".join(record["body"] for record in members)
    if sum(map(len, joined.values())) > MAX_CHARS:
        raise ValueError("upstream content exceeds projection text budget")
    result, issues = [], []
    covered = {key: [] for key in record_map}
    recipe_text = canonical(construction)
    for chunk in chunks:
        full = joined[chunk["conversation_index"]]
        start, end, context_start = (
            chunk["text_start"],
            chunk["text_end"],
            chunk["context_start"],
        )
        if (
            any(type(i) is not int for i in (context_start, start, end))
            or not 0 <= context_start <= start < end <= len(full)
            or chunk["text"] != full[start:end]
            or chunk["context"] != full[context_start:start]
            or end - context_start > 7500
        ):
            raise ValueError(
                "upstream text/context coordinates differ or exceed embedding bound"
            )
        expected, spans, branches = [], [], set()
        for record in grouped[chunk["conversation_index"]]:
            left = max(start, offsets[record["record_id"]])
            right = min(end, offsets[record["record_id"]] + len(record["body"]))
            if left < right:
                expected.append(
                    (
                        record["record_id"],
                        left - offsets[record["record_id"]],
                        right - offsets[record["record_id"]],
                    )
                )
        actual = [
            (p["record_id"], p["body_start"], p["body_end"]) for p in chunk["segments"]
        ]
        if actual != expected:
            raise ValueError("upstream chunk contribution membership differs")
        for piece in chunk["segments"]:
            record, unit, block = record_map[piece["record_id"]]
            a, b = piece["body_start"], piece["body_end"]
            covered[piece["record_id"]].append((a, b))
            if piece["text"] != record["body"][a:b]:
                raise ValueError("upstream piece does not match its native block")
            branches.add(record.get("projection_branch_id", unit.get("branch_id")))
            try:
                native = native_components(manifest, unit)
            except ValueError as exc:
                native = []
                issues.append(f"{unit['id']}: {exc}; retained text remains searchable.")
            spans.append(
                {
                    "unit_id": unit["id"],
                    "branch_id": unit.get("branch_id"),
                    "block_index": record["block_index"],
                    "block_start": a,
                    "text": piece["text"],
                    "representation": "text"
                    if block["type"] == "text"
                    else "structured-json",
                    "source_refs": copy.deepcopy(unit["source_refs"]),
                    "native_components": native,
                    "render_start": offsets[record["record_id"]] + a - start,
                    "render_end": offsets[record["record_id"]] + b - start,
                }
            )
        if len(branches) != 1:
            raise ValueError(
                "upstream chunk mixes distinct or missing branch identities"
            )
        branch = branches.pop()
        segment = {
            key: chunk.get(key)
            for key in (
                "segment_id",
                "segment_index",
                "segment_chunk_index",
                "segment_chunk_count",
                "domain",
                "secondary_domain",
                "topic",
                "segment_status",
            )
        }
        object_id = _identity(
            [
                manifest["master_id"],
                branch,
                recipe_text,
                chunk["text"],
                chunk["context"],
                [[s["unit_id"], s["block_index"], s["block_start"]] for s in spans],
            ]
        )
        refs = {canonical(ref): ref for span in spans for ref in span["source_refs"]}
        native_rows = {
            canonical(row): row for span in spans for row in span["native_components"]
        }
        properties = {
            "text": chunk["text"],
            "record_kind": "ai_master_topic",
            "master_id": manifest["master_id"],
            "branch_id": branch or "",
            "recipe": recipe_text,
            "content_key": object_id,
            "source_refs_json": canonical(list(refs.values())),
            "native_components_json": canonical(list(native_rows.values())),
            "segment_json": canonical(segment),
            "prefix_context": chunk["context"],
        }
        result.append(
            {
                "id": object_id,
                "properties": properties,
                "spans": spans,
                "embedding_input": chunk["context"] + chunk["text"],
                "segment": segment,
            }
        )
    for key, intervals in covered.items():
        cursor = 0
        for a, b in sorted(intervals):
            if a != cursor:
                raise ValueError(
                    "upstream chunk coverage has a gap or duplicate content"
                )
            cursor = b
        if cursor != len(record_map[key][0]["body"]):
            raise ValueError("upstream chunks omit selected source text")
    return {
        "contract": "portable-ai-projection/v1",
        "master_id": manifest["master_id"],
        "generation": manifest["generation"],
        "recipe": recipe_text,
        "stage": "projection_mapping",
        "upstream_stage_refs": copy.deepcopy(upstream_stage_refs or {}),
        "chunks": result,
        "issues": issues,
        "unindexed_blocks": [
            {
                "unit_id": u["id"],
                "block_index": i,
                "asset_id": b["asset_id"],
                "reason": "Asset bytes remain in the master asset reader.",
            }
            for u in units
            for i, b in enumerate(u["content"])
            if b["type"] == "asset"
        ],
        "origin": "ai",
        "promotion_policy": "forbidden",
    }


def delta(previous: dict, current: dict) -> dict:
    """Compare projection membership without deleting previous-generation objects.

    Inputs: two plans for the same master. Output: new/metadata/reused/inactive IDs.
    Effects: none. Inactive means excluded from this generation's search, never
    evidence retirement, deletion, quarantine or permission to mutate originals.
    """
    if previous["master_id"] != current["master_id"]:
        raise ValueError("cannot compare different masters")
    old = {c["id"]: c for c in previous["chunks"]}
    new = {c["id"]: c for c in current["chunks"]}
    return {
        "new": sorted(new.keys() - old.keys()),
        "inactive": sorted(old.keys() - new.keys()),
        "metadata": sorted(
            k
            for k in new.keys() & old.keys()
            if new[k]["properties"] != old[k]["properties"]
        ),
        "reused": sorted(
            k
            for k in new.keys() & old.keys()
            if new[k]["properties"] == old[k]["properties"]
        ),
    }


def matches(plan: dict, query: str, *, branch_id: str | None = None) -> list[dict]:
    """Find exact phrase occurrences inside topic chunks with native unit/source pins.

    Inputs: explicit generation plan, phrase and optional observed branch. Outputs:
    one result per matching topic with all distinct occurrence locators. Effects:
    none. This controlled lexical mapper is not a replacement semantic retriever.
    Text offsets are Unicode codepoints within the retained content block; structured
    values open their complete JSON-pointer block without guessed character offsets.
    """
    if not query.strip() or len(query) > 200:
        raise ValueError("phrase must contain 1–200 characters")
    results = []
    for chunk in plan["chunks"]:
        branch = chunk["properties"]["branch_id"] or None
        if branch_id is not None and branch != branch_id:
            continue
        found = []
        for span in chunk["spans"]:
            occurrences = list(
                re.finditer(re.escape(query), span["text"], re.IGNORECASE)
            )
            if span["representation"] != "text":
                occurrences = occurrences[
                    :1
                ]  # one exact structured block, no invented character occurrences
            for match in occurrences:
                exact_text = span["representation"] == "text"
                found.append(
                    {
                        "contract": CONTRACT,
                        "master_id": plan["master_id"],
                        "generation": plan["generation"],
                        "unit_id": span["unit_id"],
                        "branch_id": span.get("branch_id", branch),
                        "block_index": span["block_index"],
                        "coordinate_system": "unicode_codepoints"
                        if exact_text
                        else "json_pointer",
                        "char_start": span.get("block_start", 0) + match.start()
                        if exact_text
                        else None,
                        "char_end": span.get("block_start", 0) + match.end()
                        if exact_text
                        else None,
                        "quote": match.group() if exact_text else None,
                        "source_refs": copy.deepcopy(span["source_refs"]),
                        "native_components": copy.deepcopy(
                            span.get("native_components", [])
                        ),
                        "origin": "ai",
                        "promotion_policy": "forbidden",
                    }
                )
        if found:
            results.append(
                {
                    "object_id": chunk["id"],
                    "body": chunk["properties"]["text"],
                    "matches": found,
                }
            )
    return results


def open_source(manifest: dict, units: list[dict], locator: dict) -> dict:
    """Resolve an exact retained unit/block and verify a text quote before opening.

    Inputs: actual U03 loaded records and portable-ai-source/v1 locator. Outputs:
    U04-compatible unit pin, full native unit/content block and exact quote. Effects:
    none. Reject stale generations/branches/spans; do not substitute current text.
    """
    by_id = _loaded(manifest, units)
    if (
        locator.get("contract") != CONTRACT
        or locator.get("master_id") != manifest["master_id"]
        or locator.get("generation") != manifest["generation"]
        or locator.get("origin") != "ai"
        or locator.get("promotion_policy") != "forbidden"
    ):
        raise ValueError("source locator is stale or outside this AI master")
    unit = by_id.get(locator.get("unit_id"))
    if (
        unit is None
        or unit.get("branch_id") != locator.get("branch_id")
        or unit["source_refs"] != locator.get("source_refs")
    ):
        raise ValueError("source unit/branch/contribution mapping differs")
    if native_components(manifest, unit) != locator.get("native_components", []):
        raise ValueError("native component source-version mapping differs")
    index = locator.get("block_index")
    if type(index) is not int or not 0 <= index < len(unit["content"]):
        raise ValueError("source block does not exist")
    block = unit["content"][index]
    if (
        locator.get("coordinate_system") == "unicode_codepoints"
        and block["type"] == "text"
    ):
        start, end = locator.get("char_start"), locator.get("char_end")
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(block["text"])
            or block["text"][start:end] != locator.get("quote")
        ):
            raise ValueError("exact retained quote differs")
    elif not (
        locator.get("coordinate_system") == "json_pointer"
        and block["type"] == "structured"
        and all(locator.get(k) is None for k in ("quote", "char_start", "char_end"))
    ):
        raise ValueError("unsupported source coordinate mapping")
    pin = {
        "master_id": manifest["master_id"],
        "generation": manifest["generation"],
        "unit_id": unit["id"],
    }
    if "branch_id" in unit:
        pin["branch_id"] = unit["branch_id"]
    resolved = []
    if any(row["contract"] == "ai-master-locator/v2" for row in native_components(manifest, unit)):
        from types import SimpleNamespace

        from server.analysis.portable_master.native import resolve_locator
        # This is loaded context, not a fabricated strict-integrity/cold-reopen receipt.
        context = SimpleNamespace(manifest=manifest, records={"units": units})
        for row in native_components(manifest, unit):
            if row["contract"] == "ai-master-locator/v2":
                resolved.append({"source_ref": {"source_id": row["source_version_id"], "locator": row["native_locator"]},
                                 "value": resolve_locator(context, row)})
    return {
        "pin": pin,
        "unit": copy.deepcopy(unit),
        "content_block": copy.deepcopy(block),
        "quote": locator.get("quote"),
        "source_refs": copy.deepcopy(unit["source_refs"]),
        "native_components": native_components(manifest, unit),
        **({"resolved_native_sources": resolved} if resolved else {}),
    }
