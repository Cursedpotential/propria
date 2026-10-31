"""Validate portable envelopes using the owner-provided v0.1.0 contract.

Inputs: manifests and decoded records. Outputs: structural/reference errors.
Effects: reads the bundled schema only. Use for portable files, not admission.
Adapted from the 2026-10-19 planning schema validator; provenance in U03 handoff.
"""

from __future__ import annotations

from typing import Any

import json
import re
from datetime import datetime
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA = json.loads(Path(__file__).with_name("schema.json").read_text(encoding="utf-8"))
FORMATS = FormatChecker()


@FORMATS.checks("date-time")
def supported_datetime(value):
    """Check offset-bearing ISO timestamps without optional format dependencies.

    Leap-second/unsupported native representations remain original_text until a
    profile handles them; this template never guesses their normalized instant.
    """
    if not isinstance(value, str):
        return True
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})", value):
        return False
    try:
        datetime.fromisoformat(value.upper())
        return True
    except ValueError:
        return False


def structural(value, definition=None):
    """Return schema errors for a manifest or local definition.

    Inputs: decoded value and optional definition name. Outputs: errors.
    Effects: none. Use before cross-reference checks on untrusted records.
    """
    schema = (
        SCHEMA
        if definition is None
        else {"$schema": SCHEMA["$schema"], "$defs": SCHEMA["$defs"], "$ref": "#/$defs/" + definition}
    )
    validator = Draft202012Validator(schema, format_checker=FORMATS)
    return [f"{list(e.absolute_path)}: {e.message}" for e in validator.iter_errors(value)]


def cross_checks(m, records):
    """Check identities, references, roles, time constraints and AI boundaries.

    Inputs: structurally valid manifest and records. Outputs: errors. Effects:
    none. Use after schema checks, separately from independent input comparison.
    """
    errors = []
    collections = {
        "source": m["sources"],
        "actor": m["actors"],
        "asset": m["assets"],
        "unit": records["units"],
        "relation": records["relations"],
    }
    lookup: dict[Any, Any] = {}
    all_ids = set()
    for kind, rows in collections.items():
        lookup[kind] = {}
        for row in rows:
            if row["id"] in all_ids:
                errors.append("duplicate global id: " + row["id"])
            all_ids.add(row["id"])
            lookup[kind][row["id"]] = row

    def endpoint(ep):
        if ep["id"] not in lookup[ep["type"]]:
            errors.append("dangling endpoint: " + ep["id"])

    def walk(value):
        if isinstance(value, dict):
            if "source_id" in value and value["source_id"] not in lookup["source"]:
                errors.append("unknown source: " + value["source_id"])
            for key in ["actor_id", "author_actor_id"]:
                if key in value and value[key] not in lookup["actor"]:
                    errors.append("unknown actor: " + value[key])
            if "asset_id" in value and value["asset_id"] not in lookup["asset"]:
                errors.append("unknown asset: " + value["asset_id"])
            if "anchor_unit_id" in value and value["anchor_unit_id"] not in lookup["unit"]:
                errors.append("unknown time anchor: " + value["anchor_unit_id"])
            if "recipient_ids" in value:
                for actor in value["recipient_ids"]:
                    if actor not in lookup["actor"]:
                        errors.append("unknown recipient: " + actor)
            for lo, hi in [
                ("offset_min_seconds", "offset_max_seconds"),
                ("char_start", "char_end"),
                ("start_seconds", "end_seconds"),
            ]:
                if lo in value and hi in value and value[lo] > value[hi]:
                    errors.append("reversed range: " + lo)
            if (
                "earliest" in value
                and "latest" in value
                and datetime.fromisoformat(value["earliest"]) > datetime.fromisoformat(value["latest"])
            ):
                errors.append("reversed time interval")
            if value.get("kind") in ("point", "interval", "relative", "unknown"):
                allowed = {
                    "point": {"instant"},
                    "interval": {"earliest", "latest"},
                    "relative": set(),
                    "unknown": set(),
                }[value["kind"]]
                if (set(value) & {"instant", "earliest", "latest"}) - allowed:
                    errors.append("time representation contradicts kind")
            # Native extensions and opaque payload values have their own profile schema.
            for key, child in value.items():
                if key not in ("extensions", "value"):
                    walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(m)
    walk(records)
    for unit in records["units"]:
        for key in ("parent_id", "revision_of"):
            if key in unit and unit[key] not in lookup["unit"]:
                errors.append("unknown " + key + ": " + unit[key])
        if (
            any(
                lookup["source"].get(r["source_id"], {}).get("classification") == "ai_context"
                for r in unit["source_refs"]
            )
            and unit["classification"] != "ai_context"
        ):
            errors.append("AI source has non-AI unit classification: " + unit["id"])
    # Acyclic message containment, revisions and temporal derivation anchors.
    for key in ("parent_id", "revision_of", "anchor_unit_id"):
        links = {}
        for u in records["units"]:
            links[u["id"]] = (
                ([u[key]] if key in u else [])
                if key != "anchor_unit_id"
                else [t[key] for t in u.get("times", {}).values() if key in t]
            )
        visiting: set[Any] = set()
        finished: set[Any] = set()

        def visit(node, visiting=visiting, finished=finished, links=links, key=key):
            if node in visiting:
                errors.append("cycle in " + key)
                return
            if node in finished:
                return
            visiting.add(node)
            for nxt in links.get(node, []):
                visit(nxt)
            visiting.remove(node)
            finished.add(node)

        for node in links:
            visit(node)
    seen_assets = set()
    for asset in m["assets"]:
        if asset["status"] == "stored":
            asset_key = (asset["digest"]["value"], asset["digest"]["byte_length"])
            if asset_key in seen_assets:
                errors.append("duplicate stored asset bytes; reuse one asset id")
            seen_assets.add(asset_key)
    for rel in records["relations"]:
        endpoint(rel["from"])
        endpoint(rel["to"])
    seen_annotations = set()
    for note in records["annotations"]:
        endpoint(note["subject"])
        if note["id"] in seen_annotations:
            errors.append("duplicate annotation id")
        seen_annotations.add(note["id"])
        if note["subject_generation"] != m["generation"]:
            errors.append("annotation must target this exact generation or an explicit historical package")
        if note["marks"].get("evidence_candidate"):
            target = lookup[note["subject"]["type"]].get(note["subject"]["id"], {})
            refs = list(target.get("source_refs", []))
            refs += [x["source_ref"] for x in target.get("occurrences", [])]
            ai_supported = any(
                lookup["source"].get(x["source_id"], {}).get("classification") == "ai_context" for x in refs
            )
            if (
                m["classification"] == "ai_context"
                or target.get("classification") == "ai_context"
                or ai_supported
                or note["subject"]["type"] == "actor"
            ):
                errors.append("AI/ambiguous subject cannot be an evidence candidate")
    inventory = [x["id"] for x in records["inventory"]]
    coverage = [x["inventory_id"] for x in records["coverage"]]
    if len(inventory) != len(set(inventory)) or len(coverage) != len(set(coverage)):
        errors.append("duplicate inventory/coverage identity")
    if set(inventory) != set(coverage):
        errors.append("inventory and coverage membership differ")
    for row in records["coverage"]:
        for target in row["targets"]:
            endpoint(target)
    q = m["quarantine"]
    for source_id in q["source_ids"]:
        source = lookup["source"].get(source_id)
        if source is None or source["classification"] != "ai_context" or source["kind"] != "ai_export":
            errors.append("only redundant AI export sources qualify for this retirement policy")
        elif q["state"] in ("eligible", "quarantined") and "original_digest" not in source:
            errors.append("retirement source needs original digest and byte length")
    if q["policy"] == "none" and q["source_ids"]:
        errors.append("source retirement selected without policy")
    if q["state"] == "quarantined" and "operation_receipt" not in q:
        errors.append("quarantined state requires operation receipt")
    return errors
