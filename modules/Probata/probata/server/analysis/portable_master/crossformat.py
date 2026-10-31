"""Combine source-grounded native and rendered contributions without full display clones.

Inputs: existing master draft and decoded complementary exports. Outputs: a new
draft, alignment observations and unassociated exports. Effects: none. Use after
separate decoding, before the existing retention writer; never infer identity from
byte hashes, titles, embeddings or OCR similarity.
"""

from __future__ import annotations

from typing import Any

import copy
from collections import Counter
from graphlib import CycleError, TopologicalSorter

from .compose import MasterDraft, compose, encoded
from .native import NativeExport, source_value
from .reopen import MAX_RECORDS, MasterInvalid


def _signature(unit):
    """Return an exact semantic-role/text pair; inputs: unit; outputs: pair/None; effects: none."""
    if unit["kind"] not in ("chat.node", "chat.message"):
        return None
    text = [b["text"] for b in unit["content"] if b.get("type") == "text"]
    role = unit.get("native_role", "unknown").lower()
    role = {"human": "user", "you": "user", "claude": "assistant", "gemini": "assistant", "model": "assistant"}.get(
        role, role
    )
    if len(text) != 1 or not text[0] or role not in ("user", "assistant", "tool", "system"):
        return None
    if unit["extensions"].get("propria.representation") == "ocr_text":
        return None
    return role, text[0]


def _alignment(base, incoming):
    """Find unambiguous exact ordered anchors and identical intervals between them.

    Inputs: existing/incoming ordered units. Outputs: unit mapping and anchor pairs.
    Effects: none. Repeated text matches only inside identical bounded intervals;
    branches/conflicts disable automatic alignment instead of choosing a path.
    """
    left = [u for u in base if _signature(u)]
    right = [
        u
        for u in incoming
        if _signature(u)
        and u["extensions"].get("propria.representation")
        in ("rendered_text", "markdown_text", "pdf_text", "print_text")
    ]
    parent_counts = Counter(u.get("parent_id") for u in base if u.get("parent_id"))
    if any(count > 1 for count in parent_counts.values()) or any(u["extensions"].get("propria.conflict") for u in base):
        return {}, []
    a, b = [_signature(u) for u in left], [_signature(u) for u in right]
    ac, bc = Counter(a), Counter(b)
    anchors = [
        (a.index(signature), index)
        for index, signature in enumerate(b)
        if ac[signature] == bc[signature] == 1 and len(signature[1]) >= 24
    ]
    if len(anchors) < 2 or any(x[0] >= y[0] for x, y in zip(anchors, anchors[1:])):
        return {}, []
    pairs = list(anchors)
    for (al, bl), (ar, br) in zip(anchors, anchors[1:]):
        if a[al + 1 : ar] == b[bl + 1 : br]:
            pairs.extend(zip(range(al + 1, ar), range(bl + 1, br)))
    return {right[bi]["id"]: left[ai]["id"] for ai, bi in pairs}, [
        {
            "existing_unit_id": left[ai]["id"],
            "incoming_unit_id": right[bi]["id"],
            "basis": "unique exact role/text in consistent order",
        }
        for ai, bi in anchors
    ]


def _factor(value, target):
    """Factor repeated text into exact ranges of the canonical display block.

    Inputs: native source value and target unit. Outputs: template plus text slots.
    Effects: none. Reconstructs every source value without keeping a full redundant
    HTML/Markdown/print text clone; native metadata and wrappers remain explicit.
    """
    slots = []
    blocks = [
        (index, block["text"])
        for index, block in enumerate(target["content"])
        if block.get("type") == "text" and block["text"]
    ]

    def visit(item, path):
        if isinstance(item, str):
            for index, text in blocks:
                # Whole turn inside an exported wrapper, or a DOM leaf inside it.
                if text in item:
                    fragments = item.split(text)
                    parts: list[dict[str, Any]] = []
                    for position, fragment in enumerate(fragments):
                        if fragment:
                            parts.append({"literal": fragment})
                        if position < len(fragments) - 1:
                            parts.append(
                                {"unit_id": target["id"], "content_index": index, "start": 0, "end": len(text)}
                            )
                    slots.append({"path": path, "parts": parts})
                    return None
                if len(item) >= 8 and item in text:
                    start = text.index(item)
                    slots.append(
                        {
                            "path": path,
                            "parts": [
                                {
                                    "unit_id": target["id"],
                                    "content_index": index,
                                    "start": start,
                                    "end": start + len(item),
                                }
                            ],
                        }
                    )
                    return None
            return item
        if isinstance(item, dict):
            return {k: visit(v, path + [k]) for k, v in item.items()}
        if isinstance(item, list):
            return [visit(v, path + [index]) for index, v in enumerate(item)]
        return item

    template = visit(value, [])
    return template, slots


def consolidate(
    base: MasterDraft, exports: list[NativeExport], *, created_at: str, attachments: list[dict] | None = None
) -> tuple[MasterDraft, list[dict], list[NativeExport]]:
    """Add conservatively associated complementary representations to one master.

    Inputs: prior draft, decoded exports, generation time and separately discovered
    attachments. Outputs: retained draft, observations and unresolved exports for
    separate context storage. Effects: none. Two unique ordered exact anchors can
    associate an ID-less export within the same provider/account; OCR, conflicting
    IDs, branches or insufficient anchors cannot silently join. No source is gated.
    """
    draft = copy.deepcopy(base)
    units = {u["id"]: u for u in draft.records["units"]}
    original_units = copy.deepcopy(units)
    original_manifest = copy.deepcopy(draft.manifest)
    identity = draft.manifest["extensions"]["propria.composition"]["identity"]
    associations, unresolved, sequences = [], [], []
    known = {s["id"]: s for s in draft.manifest["sources"]}
    for export in exports:
        sid = export.source["id"]
        if sid in known:
            if known[sid] != export.source:
                raise MasterInvalid("source-version receipt changed during cross-format replay")
            existing = {
                ref["locator"]: source_value(unit, ref, units)
                for unit in units.values()
                for ref in unit["source_refs"]
                if ref["source_id"] == sid
            }
            expected = {c["locator"]: c["value"] for c in export.components}
            if encoded(existing) != encoded(expected):
                raise MasterInvalid("source-version contributions changed during cross-format replay")
            for attachment in attachments or []:
                if attachment["source_ref"]["source_id"] != sid:
                    continue
                stored = [
                    asset
                    for asset in draft.manifest["assets"]
                    if any(o["source_ref"] == attachment["source_ref"] for o in asset["occurrences"])
                ]
                if len(stored) != 1 or draft.assets.get(stored[0]["id"]) != attachment.get("data"):
                    raise MasterInvalid("changed attachment requires a separate retained asset-resolution operation")
            associations.append({"source_version_id": sid, "status": "unchanged"})
            continue
        scoped = (
            len(identity) == 3
            and identity[0] != "unresolved"
            and export.source["platform"] == identity[0]
            and export.source.get("native_ids", {}).get("account") == identity[1]
        )
        if not scoped or (export.conversation_id and export.conversation_id != identity[2]):
            unresolved.append(export)
            associations.append(
                {"source_version_id": sid, "status": "separate", "reason": "scope or native identity differs"}
            )
            continue
        selected_attachments = [a for a in attachments or [] if a["source_ref"]["source_id"] == sid]
        if export.source["format"] in ("chatgpt-official-json", "claude-ai-json", "gemini-json", "claude-code-jsonl"):
            if export.conversation_id is None:
                unresolved.append(export)
                associations.append(
                    {"source_version_id": sid, "status": "separate", "reason": "native identity is uncertain"}
                )
                continue
            # Native identity/conflict handling belongs to the existing composer.
            draft.records["units"] = list(units.values())
            draft = compose([export], created_at=created_at, previous=draft, attachments=selected_attachments)
            units = {u["id"]: u for u in draft.records["units"]}
            known[sid] = export.source
            association = {"source_version_id": sid, "status": "associated", "basis": "scoped native conversation ID"}
            associations.append(association)
            draft.manifest["extensions"].setdefault("propria.associations", []).append(association)
            continue
        part = compose([export], created_at=created_at, attachments=selected_attachments)
        matching, anchors = _alignment(list(units.values()), part.records["units"])
        if export.conversation_id is None and not anchors:
            unresolved.append(export)
            associations.append(
                {
                    "source_version_id": sid,
                    "status": "separate",
                    "reason": "ordered context is insufficient or ambiguous",
                }
            )
            continue
        association = {
            "source_version_id": sid,
            "status": "associated",
            "anchors": anchors,
            "basis": "scoped native conversation ID" if export.conversation_id else "ordered exact context",
            "matched_units": len(matching),
            "unmatched_units": len(part.records["units"]) - len(matching),
        }
        associations.append(association)
        draft.manifest["extensions"].setdefault("propria.associations", []).append(association)
        for incoming in part.records["units"]:
            target_id = matching.get(incoming["id"], incoming["id"])
            if target_id not in units:
                units[target_id] = copy.deepcopy(incoming)
                # Preserve native fields once, using source-specific factored values.
                units[target_id]["extensions"].pop("propria.native", None)
            target = units[target_id]
            for block in incoming["content"]:
                if block.get("type") == "asset" and block not in target["content"]:
                    target["content"].append(copy.deepcopy(block))
            for ref in incoming["source_refs"]:
                if ref not in target["source_refs"]:
                    target["source_refs"].append(copy.deepcopy(ref))
                template, slots = _factor(incoming["extensions"]["propria.native"], target)
                target["extensions"].setdefault("propria.contributions", []).append(
                    {
                        "source_ref": copy.deepcopy(ref),
                        "template": template,
                        "text_slots": slots,
                        "representation": incoming["extensions"].get("propria.representation", "native_text"),
                    }
                )
        sequences.append([matching.get(u["id"], u["id"]) for u in part.records["units"] if _signature(u)])
        draft.records["inventory"].extend(part.records["inventory"])
        for coverage in part.records["coverage"]:
            for target in coverage["targets"]:
                if target["type"] == "unit":
                    target["id"] = matching.get(target["id"], target["id"])
            draft.records["coverage"].append(coverage)
        assets = {a["id"]: a for a in draft.manifest["assets"]}
        for asset in part.manifest["assets"]:
            if asset["id"] not in assets:
                assets[asset["id"]] = asset
            else:
                for occurrence in asset["occurrences"]:
                    if occurrence not in assets[asset["id"]]["occurrences"]:
                        assets[asset["id"]]["occurrences"].append(occurrence)
        for aid, raw in part.assets.items():
            if aid in draft.assets and draft.assets[aid] != raw:
                raise MasterInvalid("shared attachment byte identity collision")
            draft.assets[aid] = raw
        draft.manifest["assets"] = list(assets.values())
        draft.manifest["sources"].append(export.source)
        known[sid] = export.source
        for incoming in part.records["units"]:
            if incoming["id"] in original_units or incoming["id"] in matching:
                continue
            current = units[incoming["id"]]
            if current.get("parent_id") in matching:
                current["parent_id"] = matching[current["parent_id"]]
        for mapping in part.mappings:
            mapping.update(
                contract="ai-master-locator/v2",
                master_id=draft.manifest["master_id"],
                unit_id=matching.get(mapping["unit_id"], mapping["unit_id"]),
                native_value_pointer="/extensions/propria.contributions",
                native_resolver="source-native-value/v1",
            )
            mapping["branch_id"] = units[mapping["unit_id"]].get("branch_id")
            draft.mappings.append(mapping)
        issues = draft.manifest["extensions"]["propria.composition"]["issues"]
        issues.extend(issue for issue in export.issues if issue not in issues)
        # Make earlier complements available in source order for the next input.
        graph: dict[Any, set[Any]] = {uid: set() for uid in units}
        for sequence in [list(original_units), *sequences]:
            for previous, following in zip(sequence, sequence[1:]):
                if previous != following:
                    graph[following].add(previous)
        try:
            units = {uid: units[uid] for uid in TopologicalSorter(graph).static_order()}
        except CycleError:
            pass  # The final order pass records the explicit conflict.
    if len(units) > MAX_RECORDS:
        raise MasterInvalid("cross-format composition exceeds record budget")
    graph = {uid: set() for uid in units}
    prior_order = list(original_units)
    for sequence in [prior_order, *sequences]:
        for previous, following in zip(sequence, sequence[1:]):
            if previous != following:
                graph[following].add(previous)
    for uid, unit in units.items():
        if unit.get("parent_id") in graph:
            graph[uid].add(unit["parent_id"])
    try:
        ordered = list(TopologicalSorter(graph).static_order())
    except CycleError:
        ordered = list(units)
        draft.manifest["extensions"]["propria.composition"]["issues"].append(
            "cross-format order conflict; source sequences retained"
        )
    if sequences:
        draft.manifest["extensions"].setdefault("propria.source_sequences", []).extend(sequences)
    for index, uid in enumerate(ordered):
        units[uid]["order"] = index
    draft.records["units"] = [units[uid] for uid in ordered]
    draft.changed_unit_ids = [uid for uid in ordered if units[uid] != original_units.get(uid)]
    draft.changed = bool(draft.changed_unit_ids or draft.manifest != original_manifest)
    if draft.changed:
        if "propria.cross-format:0.1" not in draft.manifest["profiles"]:
            draft.manifest["profiles"].append("propria.cross-format:0.1")
        draft.manifest["generation"] = original_manifest["generation"] + 1
        draft.manifest["created_at"] = created_at
        draft.manifest["record_sets"] = []
        draft.manifest["verification"] = {k: {"status": "pending"} for k in draft.manifest["verification"]}
        draft.manifest["quarantine"]["source_ids"] = list(known)
        for mapping in draft.mappings:
            mapping["generation"] = draft.manifest["generation"]
    return draft, associations, unresolved
