"""Prepare lossless split and forward undo without publishing or moving sources.

Inputs: retained drafts, exact head pins and explicit inventory partitions.
Outputs: new drafts and generation-qualified transition receipts. Effects: none.
Use inside a bounded worker; U01 must atomically compare heads and publish all
outputs before switching any head. These pins are not original-source gates.
"""

from __future__ import annotations

from typing import Any

import copy
from dataclasses import dataclass

from .compose import MasterDraft, encoded, identity
from .crossformat import _factor
from .native import resolve_locator
from .reopen import MasterInvalid, digest
from .validation import cross_checks, structural


@dataclass
class CompositionChange:
    """Carry prepared drafts and a receipt, without changing durable heads.

    Inputs/outputs: drafts and transition metadata; effects: none. Choose this
    over a single draft when publication must commit multiple heads atomically.
    """

    drafts: list[MasterDraft]
    receipt: dict


def head_pin(draft: MasterDraft) -> dict:
    """Identify exact composition state independently of record shard placement.

    Inputs: draft; outputs: master/generation plus state digest; effects: none.
    Use for preparation preconditions, alongside U01's durable version token.
    """
    manifest = copy.deepcopy(draft.manifest)
    manifest["record_sets"] = []
    manifest["extensions"].pop("propria.locators", None)
    state = [manifest, draft.records, draft.mappings, {k: digest(v) for k, v in sorted(draft.assets.items())}]
    return {
        "master_id": manifest["master_id"],
        "generation": manifest["generation"],
        "state_digest": digest(encoded(state)),
    }


def _ref_key(ref):
    """Return exact source/locator key; inputs: ref; outputs: tuple; effects: none."""
    return ref["source_id"], ref["locator"]


def _mapping_key(mapping):
    """Return locator key; inputs: mapping; outputs: tuple; effects: none."""
    return mapping["source_version_id"], mapping["native_locator"]


def _fresh(manifest, master_id, generation, created_at):
    """Reset derivative attestations; inputs: envelope/version; outputs: copy; effects: none."""
    result = copy.deepcopy(manifest)
    result.update(master_id=master_id, generation=generation, created_at=created_at, state="draft", record_sets=[])
    result["verification"] = {k: {"status": "pending"} for k in manifest["verification"]}
    result["quarantine"] = {
        "policy": "redundant_ai_exports_only",
        "state": "blocked",
        "source_ids": [s["id"] for s in result["sources"]],
    }
    result["extensions"].pop("propria.locators", None)
    return result


def _text_present(value, text):
    """Check source support for display text; inputs: native value/text; output: bool; effects: none."""
    if isinstance(value, str):
        return text in value
    if isinstance(value, dict):
        return any(_text_present(v, text) for v in value.values())
    if isinstance(value, list):
        return any(_text_present(v, text) for v in value)
    return False


def _asset_parent(base, asset, occurrence):
    """Resolve exact attachment parent or reject ambiguous old provenance.

    Inputs: base, descriptor, occurrence; output: source ref; effects: none.
    Legacy fallback is allowed only when exactly one linked source ref exists.
    """
    candidates = [
        r
        for u in base.records["units"]
        if any(b.get("asset_id") == asset["id"] for b in u["content"])
        for r in u["source_refs"]
        if r["source_id"] == occurrence["source_ref"]["source_id"]
    ]
    parent = occurrence.get("parent_ref")
    if parent is not None:
        if parent not in candidates:
            raise MasterInvalid("attachment parent provenance contradicts retained unit")
        return parent
    if len(candidates) != 1:
        raise MasterInvalid("legacy attachment parent is ambiguous; supply a retained provenance revision")
    return candidates[0]


def _relationships(units, mappings, master_id):
    """Project retained native parent/variant relationships within a split scope.

    Inputs: new units and exact retained mappings; outputs: none; effects: updates
    those new in-memory units/maps only. Never copy excluded primary projections.
    """
    by_id = {u["id"]: u for u in units}
    by_source_node: dict[Any, Any] = {}
    variants: dict[Any, Any] = {}
    for mapping in mappings:
        node = mapping.get("native_node_id")
        if node is not None:
            by_source_node.setdefault((mapping["source_version_id"], node), set()).add(mapping["unit_id"])
            variants.setdefault((mapping.get("conversation_id"), node), set()).add(mapping["unit_id"])
            branch = identity("branch", master_id, mapping.get("conversation_id"), node)
            by_id[mapping["unit_id"]]["branch_id"] = branch
            mapping["branch_id"] = branch
    for siblings in variants.values():
        if len(siblings) > 1:
            for uid in siblings:
                by_id[uid]["extensions"]["propria.conflict"] = sorted(siblings)
    for unit in units:
        parents = set()
        for contribution in unit["extensions"]["propria.contributions"]:
            # Parent identifiers are untouched by text factoring except pathological
            # IDs equal to display text; those remain native-only, without a guess.
            value = contribution["template"]
            parent = value.get("parent") if isinstance(value, dict) else None
            if isinstance(parent, str):
                parents.update(by_source_node.get((contribution["source_ref"]["source_id"], parent), set()))
        if parents:
            unit["extensions"]["propria.parents"] = sorted(parents)
        if len(parents) == 1 and unit["id"] not in parents:
            unit["parent_id"] = next(iter(parents))
    cyclic = set()
    for unit in units:
        visited: set[Any] = set()
        current = unit
        while current.get("parent_id"):
            if current["id"] in visited:
                cyclic.update(visited)
                break
            visited.add(current["id"])
            current = by_id[current["parent_id"]]
    for uid in cyclic:
        by_id[uid].pop("parent_id", None)


def _partition(base, selected, master_id, generation, created_at):
    """Rebuild selected contributions without copying excluded native metadata.

    Inputs: base and inventory selection/version; output: draft; effects: none.
    Select only through split_master, which validates the complete partition.
    """
    inventory = [copy.deepcopy(r) for r in base.records["inventory"] if r["id"] in selected]
    refs = {_ref_key(r["source_ref"]) for r in inventory}
    mappings = {_mapping_key(m): m for m in base.mappings}
    if len(mappings) != len(base.mappings):
        raise MasterInvalid("duplicate source locator mapping")
    units: list[Any] = []
    output_maps: list[Any] = []
    replacements: dict[Any, Any] = {}
    for old in base.records["units"]:
        retained = [r for r in old["source_refs"] if _ref_key(r) in refs]
        if not retained:
            continue
        values = []
        for ref in retained:
            mapping = mappings.get(_ref_key(ref))
            if mapping is None or mapping["unit_id"] != old["id"]:
                raise MasterInvalid("missing or contradictory strict source mapping")
            values.append(resolve_locator(base, mapping))
        uid = identity("unit", master_id, old["id"], retained)
        replacements[old["id"]] = uid
        content = [
            copy.deepcopy(b)
            for b in old["content"]
            if b["type"] == "text" and all(_text_present(v, b["text"]) for v in values)
        ]
        if not content:
            content = [{"type": "structured", "value": copy.deepcopy(values[0]), "media_type": "application/json"}]
        unit = {
            "id": uid,
            "kind": old["kind"],
            "classification": "ai_context",
            "content": content,
            "source_refs": copy.deepcopy(retained),
            "order": len(units),
            "extensions": {"propria.contributions": []},
        }
        if "native_role" in old and mappings[_ref_key(retained[0])]["contract"] == "ai-master-locator/v1":
            unit["native_role"] = old["native_role"]
        elif isinstance(values[0], dict) and "data-message-author-role" in values[0].get("attrs", {}):
            unit["native_role"] = values[0]["attrs"]["data-message-author-role"]
        for ref, value in zip(retained, values):
            template, slots = _factor(value, unit)
            original: dict[str, Any] = next(
                (c for c in old["extensions"].get("propria.contributions", []) if c["source_ref"] == ref), {}
            )
            unit["extensions"]["propria.contributions"].append(
                {
                    "source_ref": copy.deepcopy(ref),
                    "template": template,
                    "text_slots": slots,
                    "representation": original.get(
                        "representation", old["extensions"].get("propria.representation", "native_text")
                    ),
                }
            )
            mapping = copy.deepcopy(mappings[_ref_key(ref)])
            mapping.update(
                master_id=master_id,
                generation=generation,
                unit_id=uid,
                branch_id=None,
                contract="ai-master-locator/v2",
                native_value_pointer="/extensions/propria.contributions",
                native_resolver="source-native-value/v1",
            )
            output_maps.append(mapping)
        # Coordinates are taken only from a retained source mapping.
        coordinate = mappings[_ref_key(retained[0])]
        unit["extensions"]["propria.coordinate"] = {
            "native_node_id": coordinate.get("native_node_id"),
            "conversation_id": coordinate.get("conversation_id"),
        }
        units.append(unit)
    _relationships(units, output_maps, master_id)
    descriptors, asset_bytes = [], {}
    by_ref = {_ref_key(r): u for u in units for r in u["source_refs"]}
    for asset in base.manifest["assets"]:
        occurrences = [copy.deepcopy(o) for o in asset["occurrences"] if _ref_key(o["source_ref"]) in refs]
        if not occurrences:
            continue
        # Descriptor media type must come from retained occurrences, not an excluded primary.
        descriptor = {
            k: copy.deepcopy(asset[k]) for k in ("id", "status", "path", "digest", "unresolved_reason") if k in asset
        }
        descriptor.update(
            occurrences=occurrences, media_type=occurrences[0].get("native_media_type", "application/octet-stream")
        )
        for occurrence in occurrences:
            parent = _asset_parent(base, asset, occurrence)
            if _ref_key(parent) not in by_ref:
                raise MasterInvalid("attachment and exact parent must remain in the same partition")
            occurrence["parent_ref"] = copy.deepcopy(parent)
            block = {"type": "asset", "asset_id": asset["id"], "role": occurrence["role"]}
            target = by_ref[_ref_key(parent)]
            if block not in target["content"]:
                target["content"].append(block)
        descriptors.append(descriptor)
        if asset["status"] == "stored":
            if asset["id"] not in base.assets or digest(base.assets[asset["id"]]) != asset["digest"]:
                raise MasterInvalid("retained attachment bytes are unavailable or changed")
            asset_bytes[asset["id"]] = base.assets[asset["id"]]
    coverage = [copy.deepcopy(c) for c in base.records["coverage"] if c["inventory_id"] in selected]
    for row in coverage:
        for target in row["targets"]:
            if target["type"] == "unit":
                target["id"] = replacements[target["id"]]
    manifest = _fresh(base.manifest, master_id, generation, created_at)
    source_ids = {r[0] for r in refs}
    manifest.update(
        title="AI conversation",
        actors=[],
        assets=descriptors,
        sources=[copy.deepcopy(s) for s in base.manifest["sources"] if s["id"] in source_ids],
    )
    manifest["quarantine"]["source_ids"] = [s["id"] for s in manifest["sources"]]
    # Do not copy associations, primary title or derived analysis into a reduced scope.
    manifest["extensions"] = {
        "propria.composition": {
            "identity": ["unresolved", master_id, ""],
            "version": "0.1",
            "issues": [
                "Split scope: only retained native parent/variant links are projected; other derived analysis requires recomputation."
            ],
        }
    }
    records = {"units": units, "inventory": inventory, "coverage": coverage}
    errors = cross_checks(manifest, {**records, "annotations": [], "relations": []})
    for kind, definition in (("units", "unit"), ("inventory", "inventory_item"), ("coverage", "coverage")):
        for row in records[kind]:
            errors.extend(structural(row, definition))
    if errors:
        raise MasterInvalid("invalid split closure: " + "; ".join(errors[:3]))
    return MasterDraft(manifest, records, asset_bytes, output_maps, [u["id"] for u in units], True)


def _transitions(before, after):
    """Map exact contribution endpoints across versions; inputs: drafts; output: rows; effects: none."""
    targets = {_mapping_key(m): m for draft in after for m in draft.mappings}
    return [
        {
            "source_ref": {"source_id": m["source_version_id"], "locator": m["native_locator"]},
            "from": copy.deepcopy(m),
            "to": copy.deepcopy(targets[_mapping_key(m)]),
            "annotation_action": "explicit_migration_required",
        }
        for draft in before
        for m in draft.mappings
    ]


def _asset_transitions(before, after):
    """Map attachment occurrences without widening marks to shared asset bytes.

    Inputs: old/new drafts; outputs: exact generation and occurrence endpoints.
    Effects: none. Use with unit transitions for explicit downstream migrations.
    """

    def endpoints(drafts):
        """Build occurrence endpoints; inputs: drafts; output: keyed refs; effects: none."""
        result = {}
        for draft in drafts:
            for asset in draft.manifest["assets"]:
                for occurrence in asset["occurrences"]:
                    key = _ref_key(occurrence["source_ref"])
                    if key in result:
                        raise MasterInvalid("duplicate attachment occurrence")
                    result[key] = {
                        "master_id": draft.manifest["master_id"],
                        "generation": draft.manifest["generation"],
                        "asset_id": asset["id"],
                        "source_ref": copy.deepcopy(occurrence["source_ref"]),
                        "parent_ref": copy.deepcopy(_asset_parent(draft, asset, occurrence)),
                    }
        return result

    old, new = endpoints(before), endpoints(after)
    if set(old) != set(new):
        raise MasterInvalid("attachment occurrence membership changed during correction")
    return [
        {"from": endpoint, "to": new[key], "annotation_action": "explicit_migration_required"}
        for key, endpoint in old.items()
    ]


def _check_membership(base):
    """Reject incomplete mutation input while leaving ordinary context reading available.

    Inputs: draft; outputs: none or error; effects: none. Mutation preparation
    needs exact inventory/coverage/locator membership, unlike normal context access.
    """
    native = [_ref_key(r["source_ref"]) for r in base.records["inventory"] if r["component_kind"] != "attachment"]
    refs = [_ref_key(r) for u in base.records["units"] for r in u["source_refs"]]
    maps = [_mapping_key(m) for m in base.mappings]
    assets = [_ref_key(o["source_ref"]) for a in base.manifest["assets"] for o in a["occurrences"]]
    expected_assets = [
        _ref_key(r["source_ref"]) for r in base.records["inventory"] if r["component_kind"] == "attachment"
    ]
    if (
        len(refs) != len(set(refs))
        or len(maps) != len(set(maps))
        or len(native) != len(set(native))
        or set(refs) != set(native)
        or set(maps) != set(refs)
        or len(assets) != len(set(assets))
        or len(expected_assets) != len(set(expected_assets))
        or set(assets) != set(expected_assets)
    ):
        raise MasterInvalid("inventory, source locators and occurrence membership disagree")
    errors = cross_checks(base.manifest, {**base.records, "annotations": [], "relations": []})
    if errors:
        raise MasterInvalid("incomplete correction input: " + "; ".join(errors[:3]))


def split_master(
    base: MasterDraft, partitions: dict[str, list[str]], *, expected_head: dict, operation_id: str, created_at: str
) -> CompositionChange:
    """Partition every inventory occurrence exactly once into new immutable drafts.

    Inputs: base, named inventory-ID groups, exact pin, caller operation ID/time.
    Outputs: drafts plus old-to-new mappings and invalidation/precondition receipt.
    Effects: none. First named group advances the original master; siblings get
    deterministic identities. Replay identical inputs is deterministic, not a
    durable idempotency claim. U01 owns CAS, operation-key reuse and atomic publication.
    """
    if not operation_id or head_pin(base) != expected_head:
        raise MasterInvalid("missing operation identity or stale composition head")
    _check_membership(base)
    if len(partitions) < 2 or any(not name or not ids for name, ids in partitions.items()):
        raise MasterInvalid("split requires at least two named nonempty partitions")
    all_ids = [i for group in partitions.values() for i in group]
    expected_ids = [r["id"] for r in base.records["inventory"]]
    if (
        len(expected_ids) != len(set(expected_ids))
        or len(all_ids) != len(set(all_ids))
        or set(all_ids) != set(expected_ids)
    ):
        raise MasterInvalid("partitions must cover every inventory occurrence exactly once")
    if any(rows for kind, rows in base.records.items() if kind not in ("units", "inventory", "coverage")):
        raise MasterInvalid("external relations/marks need an explicit migration contract")
    drafts = []
    for index, (name, ids) in enumerate(partitions.items()):
        mid = base.manifest["master_id"] if index == 0 else identity("master", expected_head, operation_id, name)
        generation = base.manifest["generation"] + 1 if index == 0 else 1
        drafts.append(_partition(base, set(ids), mid, generation, created_at))
    receipt = {
        "contract": "ai-master-recomposition/v1",
        "kind": "split",
        "operation_id": operation_id,
        "created_at": created_at,
        "before": [head_pin(base)],
        "after": [head_pin(d) for d in drafts],
        "partitions": copy.deepcopy(partitions),
        "transitions": _transitions([base], drafts),
        "asset_transitions": _asset_transitions([base], drafts),
        "invalidate": [copy.deepcopy(m) for m in base.mappings],
        "publication": "prepared_only",
        "history_policy": "retain_all_generations",
        "atomic_head_change_required": True,
    }
    return CompositionChange(drafts, receipt)


def undo_split(
    original: MasterDraft,
    current: list[MasterDraft],
    split_receipt: dict,
    *,
    expected_heads: list[dict],
    operation_id: str,
    created_at: str,
) -> CompositionChange:
    """Restore a pre-split arrangement as a forward version, preserving split history.

    Inputs: original, exact split outputs/receipt, expected pins and new operation.
    Outputs: restored draft and transition receipt; effects: none. Reject changed
    descendants instead of silently discarding later contributions. U01 retains
    sibling generations and atomically switches heads; this does not delete them.
    """
    pins = [head_pin(d) for d in current]
    if (
        not operation_id
        or operation_id == split_receipt.get("operation_id")
        or split_receipt.get("contract") != "ai-master-recomposition/v1"
        or split_receipt.get("kind") != "split"
        or pins != expected_heads
        or pins != split_receipt.get("after")
        or [head_pin(original)] != split_receipt.get("before")
    ):
        raise MasterInvalid("undo requires the exact original and unchanged split heads")
    # Recompute the split to authenticate receipt content against retained drafts.
    verified = split_master(
        original,
        split_receipt["partitions"],
        expected_head=head_pin(original),
        operation_id=split_receipt["operation_id"],
        created_at=split_receipt["created_at"],
    )
    if verified.receipt != split_receipt:
        raise MasterInvalid("split receipt differs from retained composition")
    draft = copy.deepcopy(original)
    generation = max([original.manifest["generation"], *[d.manifest["generation"] for d in current]]) + 1
    draft.manifest = _fresh(original.manifest, original.manifest["master_id"], generation, created_at)
    for mapping in draft.mappings:
        mapping["generation"] = generation
    draft.changed = True
    draft.changed_unit_ids = [u["id"] for u in draft.records["units"]]
    receipt = {
        "contract": "ai-master-recomposition/v1",
        "kind": "undo_split",
        "operation_id": operation_id,
        "undoes": split_receipt["operation_id"],
        "before": pins,
        "after": [head_pin(draft)],
        "restores": head_pin(original),
        "transitions": _transitions(current, [draft]),
        "asset_transitions": _asset_transitions(current, [draft]),
        "invalidate": [copy.deepcopy(m) for d in current for m in d.mappings],
        "history_policy": "retain_all_generations",
        "publication": "prepared_only",
        "atomic_head_change_required": True,
    }
    return CompositionChange([draft], receipt)
