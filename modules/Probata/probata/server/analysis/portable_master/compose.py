"""Compose scoped native AI components into the existing portable master envelope.

Inputs: decoded exports, optional prior draft and independently supplied assets.
Outputs: deterministic draft, source mapping and changed-unit IDs. Effects: none.
Use within one bounded worker; publication and completeness verification are separate.
"""

from __future__ import annotations

from typing import Any

import copy
import json
from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

from .native import NativeExport
from .reopen import MAX_CLOSURE_BYTES, MAX_RECORDS, MasterInvalid, digest


def encoded(value) -> bytes:
    """Encode derivative JSON; inputs: value; outputs: stable bytes; effects: none."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def identity(kind, *parts) -> str:
    """Name a derived component deterministically; inputs: coordinates; outputs: ID; effects: none."""
    return kind + ":" + uuid5(NAMESPACE_URL, encoded(parts).decode("utf-8")).hex


def conversation_key(export: NativeExport) -> tuple:
    """Scope reliable native IDs to provider/account; isolate uncertain identities.

    Inputs: decoded export. Outputs: merge key. Effects: none. Never match title,
    body, embeddings or missing account scope to infer conversation identity.
    """
    account = export.source.get("native_ids", {}).get("account")
    if account and export.conversation_id:
        return (export.source["platform"], account, export.conversation_id)
    return ("unresolved", export.source["id"], export.conversation_locator)


@dataclass
class MasterDraft:
    """Hold portable generation data within a worker, outside workflow history.

    Inputs/outputs: existing manifest/records, asset bytes, source maps and delta.
    Effects: none. Pass retained references at the Activity boundary instead.
    """

    manifest: dict
    records: dict
    assets: dict[str, bytes]
    mappings: list[dict]
    changed_unit_ids: list[str]
    changed: bool


def compose(
    exports: list[NativeExport],
    *,
    created_at: str,
    previous: MasterDraft | None = None,
    attachments: list[dict] | None = None,
) -> MasterDraft:
    """Union one reliably identified conversation while retaining all native variants.

    Inputs: scoped decoded exports, explicit generation time, prior draft, asset
    occurrences (source_ref/node_locator/name/media_type/data or missing reason).
    Outputs: portable draft with exact source/branch/turn mappings and delta IDs.
    Effects: none. No source hash or admission gate; derivative fingerprints name
    immutable variants/assets. Different native values remain distinct variants.
    """
    if not exports or sum(len(e.components) for e in exports) > MAX_RECORDS:
        raise MasterInvalid("empty or over-budget composition")
    key = conversation_key(exports[0])
    if any(conversation_key(e) != key for e in exports):
        raise MasterInvalid("uncertain or different conversation identities must remain separate")
    master_id = identity("master", key)
    if previous and previous.manifest["master_id"] != master_id:
        raise MasterInvalid("prior master belongs to a different scoped conversation")
    manifest: dict[str, Any] = (
        copy.deepcopy(previous.manifest)
        if previous
        else {
            "schema_version": "0.1.0",
            "master_id": master_id,
            "generation": 1,
            "title": "AI conversation",
            "created_at": created_at,
            "state": "draft",
            "profiles": ["propria." + exports[0].source["platform"] + "-native:0.1"],
            "classification": "ai_context",
            "formal_evidence": "not_admitted",
            "sources": [],
            "actors": [],
            "assets": [],
            "record_sets": [],
            "verification": {k: {"status": "pending"} for k in ("input_inventory", "content_coverage", "cold_reopen")},
            "quarantine": {"policy": "redundant_ai_exports_only", "state": "blocked", "source_ids": []},
            "extensions": {"propria.composition": {"identity": list(key), "issues": [], "version": "0.1"}},
        }
    )
    records = copy.deepcopy(previous.records) if previous else {k: [] for k in ("units", "inventory", "coverage")}
    asset_bytes = dict(previous.assets) if previous else {}
    sources = {s["id"]: s for s in manifest["sources"]}
    units = {u["id"]: u for u in records["units"]}
    inventory = {r["id"]: r for r in records["inventory"]}
    coverage = {r["inventory_id"]: r for r in records["coverage"]}
    issues = manifest["extensions"]["propria.composition"]["issues"]
    for export in exports:
        sid = export.source["id"]
        if sid in sources and sources[sid] != export.source:
            raise MasterInvalid("source-version receipt changed; supply a new source version")
        if previous and sid in sources:
            old_locators = {
                r["source_ref"]["locator"]
                for r in previous.records["inventory"]
                if r["source_ref"]["source_id"] == sid and r["component_kind"] != "attachment"
            }
            if old_locators != {c["locator"] for c in export.components}:
                raise MasterInvalid("source-version membership changed; supply a new source version")
        sources[sid] = copy.deepcopy(export.source)
        issues.extend(x for x in export.issues if x not in issues)
        for component in export.components:
            ref = {"source_id": sid, "locator": component["locator"]}
            # A reused native node ID is a join only inside an established account/chat.
            logical = (
                component["native_id"]
                if component["native_id"] and key[0] != "unresolved"
                else [sid, component["locator"]]
            )
            uid = identity("unit", master_id, logical, component["value"])
            iid = identity("inventory", sid, component["locator"])
            if iid in coverage and coverage[iid]["targets"] != [{"type": "unit", "id": uid}]:
                raise MasterInvalid("source-version content changed at an existing locator")
            if uid not in units:
                blocks = []
                if component["text"] is not None:
                    blocks.append({"type": "text", "text": component["text"], "media_type": "text/plain"})
                else:
                    blocks.append({"type": "structured", "value": component["value"], "media_type": "application/json"})
                units[uid] = {
                    "id": uid,
                    "kind": component["kind"],
                    "classification": "ai_context",
                    "content": blocks,
                    "source_refs": [],
                    "order": len(units),
                    "extensions": {
                        "propria.native": copy.deepcopy(component["value"]),
                        "propria.coordinate": {
                            "native_node_id": component["native_id"],
                            "conversation_id": export.conversation_id,
                        },
                    },
                }
                if component.get("role"):
                    units[uid]["native_role"] = component["role"]
                if component.get("representation"):
                    units[uid]["extensions"]["propria.representation"] = component["representation"]
            if ref not in units[uid]["source_refs"]:
                units[uid]["source_refs"].append(ref)
            inventory[iid] = {
                "id": iid,
                "source_ref": ref,
                "component_kind": component["kind"],
                "expectation": "Exact native component, including unknown fields",
            }
            coverage[iid] = {
                "inventory_id": iid,
                "disposition": "represented",
                "targets": [{"type": "unit", "id": uid}],
                "explanation": "Exact native component retained under propria.native; independent check pending",
            }
    # Parent references are projected only when the native target is unambiguous.
    by_node: dict[Any, Any] = {}
    for unit in units.values():
        node_id = unit["extensions"]["propria.coordinate"]["native_node_id"]
        if node_id is not None:
            by_node.setdefault(node_id, []).append(unit["id"])
    for node_id, variants in by_node.items():
        for uid in variants:
            unit = units[uid]
            unit.pop("parent_id", None)
            unit["branch_id"] = identity("branch", master_id, node_id)
            native = unit["extensions"]["propria.native"]
            parent = native.get("parent") if isinstance(native, dict) else None
            candidates = by_node.get(parent, []) if isinstance(parent, str) else []
            unit["extensions"]["propria.parents"] = candidates
            if len(candidates) == 1 and candidates[0] != uid:
                unit["parent_id"] = candidates[0]
            if len(variants) > 1:
                unit["extensions"]["propria.conflict"] = variants
    # Preserve cyclic native structure but do not invent an acyclic parent claim.
    for unit in units.values():
        seen, current = set(), unit
        while current.get("parent_id"):
            if current["id"] in seen:
                unit.pop("parent_id", None)
                issues.append("native parent cycle retained without projected parent: " + unit["id"])
                break
            seen.add(current["id"])
            current = units[current["parent_id"]]
    assets = {a["id"]: a for a in manifest["assets"]}
    for attachment in attachments or []:
        ref = attachment["source_ref"]
        if ref["source_id"] not in sources:
            raise MasterInvalid("attachment belongs to an unknown source version")
        node_ref = {"source_id": ref["source_id"], "locator": attachment["node_locator"]}
        if not any(node_ref in u["source_refs"] for u in units.values()):
            raise MasterInvalid("attachment occurrence has no retained native parent")
        data = attachment.get("data")
        aid = "asset:" + digest(data)["value"] if data is not None else identity("asset", ref)
        occurrence = {
            "source_ref": ref,
            "original_name": attachment["name"],
            "role": attachment.get("role", "attachment"),
            "native_media_type": attachment["media_type"],
            "parent_ref": node_ref,
        }
        descriptor = assets.setdefault(
            aid,
            {
                "id": aid,
                "status": "stored" if data is not None else "unresolved",
                "media_type": attachment["media_type"],
                "occurrences": [],
            },
        )
        for existing in descriptor["occurrences"]:
            if existing["source_ref"] == ref:
                if (
                    any(existing.get(k) != occurrence[k] for k in occurrence if k != "parent_ref")
                    or existing.get("parent_ref", node_ref) != node_ref
                ):
                    raise MasterInvalid("attachment occurrence metadata changed within the same source version")
                existing.setdefault("parent_ref", copy.deepcopy(node_ref))
        if occurrence not in descriptor["occurrences"]:
            descriptor["occurrences"].append(copy.deepcopy(occurrence))
        if data is not None:
            descriptor.update(digest=digest(data), path="assets/" + aid.split(":", 1)[1])
            if aid in asset_bytes and asset_bytes[aid] != data:
                raise MasterInvalid("attachment byte identity collision")
            asset_bytes[aid] = data
        else:
            descriptor["unresolved_reason"] = attachment.get("reason", "bytes unavailable")
        iid = identity("inventory", ref["source_id"], ref["locator"])
        decision = {
            "inventory_id": iid,
            "disposition": "represented" if data is not None else "unresolved",
            "targets": [{"type": "asset", "id": aid}],
            "explanation": "Attachment occurrence with independent byte check pending",
        }
        if iid in coverage and coverage[iid] != decision:
            old = coverage[iid]
            if old["disposition"] != "unresolved" or data is None:
                raise MasterInvalid("attachment occurrence changed within the same source version")
            old_id = old["targets"][0]["id"]
            # Resolve a previously unavailable occurrence in this NEW generation;
            # historical manifests and their unresolved state remain untouched.
            assets.pop(old_id)
            for unit in units.values():
                for block in unit["content"]:
                    if block.get("asset_id") == old_id:
                        block["asset_id"] = aid
        inventory[iid] = {
            "id": iid,
            "source_ref": ref,
            "component_kind": "attachment",
            "expectation": "Exact bytes and native occurrence",
        }
        coverage[iid] = decision
        for unit in units.values():
            node_ref = {"source_id": ref["source_id"], "locator": attachment["node_locator"]}
            if node_ref in unit["source_refs"]:
                block = {"type": "asset", "asset_id": aid, "role": occurrence["role"]}
                if block not in unit["content"]:
                    unit["content"].append(block)
    if sum(map(len, asset_bytes.values())) > MAX_CLOSURE_BYTES:
        raise MasterInvalid("shared attachment bytes exceed bounded composition budget")
    # Mapping-object insertion order is not conversation order. Project parents
    # before their descendants while retaining encounter order for unrelated nodes.
    ordered: dict[Any, Any] = {}
    visited: set[Any] = set()
    for uid in units:
        stack = [(uid, False)]
        while stack:
            current_id, ready = stack.pop()
            if current_id in visited:
                continue
            unit = units[current_id]
            parent = unit.get("parent_id")
            if not ready and parent and parent not in visited:
                stack.extend([(current_id, True), (parent, False)])
            else:
                unit["order"] = len(ordered)
                ordered[current_id] = unit
                visited.add(current_id)
    units = ordered
    manifest["sources"], manifest["assets"] = list(sources.values()), list(assets.values())
    manifest["quarantine"]["source_ids"] = list(sources)
    records = {
        "units": list(units.values()),
        "inventory": list(inventory.values()),
        "coverage": list(coverage.values()),
    }
    old_units = {u["id"]: u for u in previous.records["units"]} if previous else {}
    changed_ids = [uid for uid, unit in units.items() if old_units.get(uid) != unit]
    changed = not previous or records != previous.records or manifest != previous.manifest
    if previous and changed:
        manifest["generation"] += 1
        manifest["created_at"] = created_at
        manifest["record_sets"] = []
        manifest["verification"] = {k: {"status": "pending"} for k in manifest["verification"]}
    mappings = [
        {
            "contract": "ai-master-locator/v1",
            "source_version_id": ref["source_id"],
            "native_locator": ref["locator"],
            "master_id": master_id,
            "generation": manifest["generation"],
            "unit_id": unit["id"],
            "branch_id": unit.get("branch_id"),
            "native_node_id": unit["extensions"]["propria.coordinate"]["native_node_id"],
            "conversation_id": unit["extensions"]["propria.coordinate"]["conversation_id"],
            "native_value_pointer": "/extensions/propria.native",
            "precision": "native_component",
        }
        for unit in units.values()
        for ref in unit["source_refs"]
    ]
    previous_mappings = (
        {(m["source_version_id"], m["native_locator"]): m for m in previous.mappings} if previous else {}
    )
    for mapping in mappings:
        unit = units[mapping["unit_id"]]
        ref = {"source_id": mapping["source_version_id"], "locator": mapping["native_locator"]}
        if any(c["source_ref"] == ref for c in unit["extensions"].get("propria.contributions", [])):
            prior = previous_mappings.get((ref["source_id"], ref["locator"]), {})
            mapping.update(
                contract="ai-master-locator/v2",
                native_value_pointer="/extensions/propria.contributions",
                native_resolver="source-native-value/v1",
                native_node_id=prior.get("native_node_id"),
                conversation_id=prior.get("conversation_id"),
            )
    return MasterDraft(manifest, records, asset_bytes, mappings, changed_ids, changed)
