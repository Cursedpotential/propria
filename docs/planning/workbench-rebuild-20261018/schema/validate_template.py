"""Validate portable-master examples without network, database or corpus writes.

Inputs: one package directory, or --self-test for the bundled synthetic examples.
Outputs: structural/file/reference errors and retirement blockers as JSON.
Side effects: none, except --report writes the explicitly named validation report.
Use this documentation checker for fixtures; it is not a production parser,
semantic completeness verifier, custody tool or quarantine authorization.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "portable-master.schema.json").read_text(encoding="utf-8"))
KINDS = {"units": "unit", "relations": "relation", "annotations": "annotation",
         "coverage": "coverage", "inventory": "inventory_item"}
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
    """Return schema errors for a manifest or local definition, without writes."""
    schema = SCHEMA if definition is None else {
        "$schema": SCHEMA["$schema"], "$defs": SCHEMA["$defs"],
        "$ref": "#/$defs/" + definition}
    validator = Draft202012Validator(schema, format_checker=FORMATS)
    return [f"{list(e.absolute_path)}: {e.message}" for e in validator.iter_errors(value)]


def digest(data):
    """Describe exact bytes for local comparison; does not imply authenticity."""
    return {"algorithm": "sha256", "value": hashlib.sha256(data).hexdigest(),
            "byte_length": len(data)}


def checked_bytes(root, descriptor):
    """Read one safe local member and verify digest/length; never resolve a URL."""
    name = descriptor["path"]
    relative = PurePosixPath(name)
    if (relative.is_absolute() or ".." in relative.parts or "\\" in name
            or ":" in name or not relative.parts):
        raise ValueError("unsafe package path: " + name)
    target = (root / name).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError("member escapes package: " + name)
    data = target.read_bytes()
    if digest(data) != descriptor["digest"]:
        raise ValueError("digest/length mismatch: " + name)
    return data


def inspect(root, override=None):
    """Inspect package files and references; return errors and unresolved checks."""
    root = Path(root)
    manifest = override or json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    errors = structural(manifest)
    blockers = []
    records = {kind: [] for kind in KINDS}
    if errors:
        return {"schema_and_files_valid": False, "errors": errors,
                "retirement_blockers": ["Manifest structure is invalid"],
                "quarantine_authorized": False}
    paths = set()
    for rs in manifest["record_sets"]:
        try:
            if rs["path"] in paths:
                raise ValueError("record file listed twice: " + rs["path"])
            paths.add(rs["path"])
            rows = [json.loads(line) for line in checked_bytes(root, rs).decode("utf-8").splitlines() if line.strip()]
            if len(rows) != rs["record_count"]:
                errors.append("record count mismatch: " + rs["path"])
            for row in rows:
                errors.extend(structural(row, KINDS[rs["kind"]]))
            records[rs["kind"]].extend(rows)
        except (ValueError, OSError, UnicodeError) as exc:
            errors.append(str(exc))
    for asset in manifest["assets"]:
        if asset["status"] == "unresolved":
            blockers.append("unresolved asset: " + asset["id"])
        elif "path" not in asset:
            blockers.append("object needs a separate exact-version retrieval check: " + asset["id"])
        else:
            try:
                checked_bytes(root, asset)
            except (ValueError, OSError) as exc:
                errors.append(str(exc))
    for name, check in manifest["verification"].items():
        if check["status"] != "passed":
            blockers.append(name + " has not passed")
        if "receipt" in check:
            try:
                checked_bytes(root, check["receipt"])
            except (ValueError, OSError) as exc:
                errors.append(str(exc))
    if "previous_generation" in manifest:
        try:
            checked_bytes(root, manifest["previous_generation"])
        except (ValueError, OSError) as exc:
            errors.append(str(exc))
    if "operation_receipt" in manifest["quarantine"]:
        try:
            checked_bytes(root, manifest["quarantine"]["operation_receipt"])
        except (ValueError, OSError) as exc:
            errors.append(str(exc))
    if errors:
        return {"schema_and_files_valid": False, "errors": errors,
                "retirement_blockers": blockers, "quarantine_authorized": False}
    errors.extend(cross_checks(manifest, records))
    if not records["inventory"] or not records["coverage"]:
        blockers.append("independent input inventory and coverage are required")
    if any(row["disposition"] != "represented" for row in records["coverage"]):
        blockers.append("unresolved or opaque coverage requires review")
    if manifest["verification"]["cold_reopen"].get("scope") != "master_and_asset_closure_only":
        blockers.append("cold reopen must exclude original exports and databases")
    if manifest["state"] == "complete" and blockers:
        errors.append("complete state contradicts pending coverage/reopen checks")
    if manifest["quarantine"]["policy"] != "redundant_ai_exports_only":
        blockers.append("AI export retirement is not requested for this package")
    if manifest["quarantine"]["state"] in ("eligible", "quarantined") and blockers:
        errors.append("retirement claim contradicts pending checks")
    # Receipt presence/hash is verified here; the truth of its semantic checks is not.
    blockers.append("Production verifier must establish receipt authority, semantic coverage, whole-input-package coverage and all shared-reference/annotation dependencies")
    return {"schema_and_files_valid": not errors, "errors": errors,
            "retirement_blockers": blockers, "quarantine_authorized": False,
            "scope": "Offline schema, byte and reference checks only; no semantic or live acceptance claim",
            "record_counts": {key: len(rows) for key, rows in records.items()}}


def cross_checks(m, records):
    """Check identities, references, roles, time constraints and AI boundaries."""
    errors = []
    collections = {"source": m["sources"], "actor": m["actors"], "asset": m["assets"],
                   "unit": records["units"], "relation": records["relations"]}
    lookup = {}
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
            for lo, hi in [("offset_min_seconds", "offset_max_seconds"), ("char_start", "char_end"), ("start_seconds", "end_seconds")]:
                if lo in value and hi in value and value[lo] > value[hi]:
                    errors.append("reversed range: " + lo)
            if "earliest" in value and "latest" in value:
                if datetime.fromisoformat(value["earliest"]) > datetime.fromisoformat(value["latest"]):
                    errors.append("reversed time interval")
            if value.get("kind") in ("point", "interval", "relative", "unknown"):
                allowed = {"point": {"instant"}, "interval": {"earliest", "latest"}, "relative": set(), "unknown": set()}[value["kind"]]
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
        if any(lookup["source"].get(r["source_id"], {}).get("classification") == "ai_context" for r in unit["source_refs"]) and unit["classification"] != "ai_context":
            errors.append("AI source has non-AI unit classification: " + unit["id"])
    # Acyclic message containment, revisions and temporal derivation anchors.
    for key in ("parent_id", "revision_of", "anchor_unit_id"):
        links = {}
        for u in records["units"]:
            links[u["id"]] = ([u[key]] if key in u else []) if key != "anchor_unit_id" else [t[key] for t in u.get("times", {}).values() if key in t]
        visiting, finished = set(), set()
        def visit(node):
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
            key = (asset["digest"]["value"], asset["digest"]["byte_length"])
            if key in seen_assets:
                errors.append("duplicate stored asset bytes; reuse one asset id")
            seen_assets.add(key)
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
            ai_supported = any(lookup["source"].get(x["source_id"], {}).get("classification") == "ai_context" for x in refs)
            if m["classification"] == "ai_context" or target.get("classification") == "ai_context" or ai_supported or note["subject"]["type"] == "actor":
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


def self_test():
    """Run bundled positive packages and bounded negative in-memory mutations."""
    Draft202012Validator.check_schema(SCHEMA)
    packages = {p.parent.name: inspect(p.parent) for p in sorted((HERE / "examples").glob("*/manifest.json"))}
    base = json.loads((HERE / "examples/ai-chat/manifest.json").read_text(encoding="utf-8"))
    rows = {kind: [] for kind in KINDS}
    for rs in base["record_sets"]:
        rows[rs["kind"]] += [json.loads(x) for x in checked_bytes(HERE / "examples/ai-chat", rs).decode().splitlines()]
    cases = {}
    def check(name, mutate, structural_only=False):
        m, r = copy.deepcopy(base), copy.deepcopy(rows)
        mutate(m, r)
        issues = structural(m) if structural_only else cross_checks(m, r)
        cases[name] = bool(issues)
    check("unknown core field rejected", lambda m,r: m.update(unexpected=True), True)
    check("duplicate units rejected", lambda m,r: r["units"].append(copy.deepcopy(r["units"][0])))
    check("missing asset reference rejected", lambda m,r: r["units"][0]["content"].append({"type":"asset","asset_id":"missing","role":"attachment"}))
    check("duplicate asset bytes rejected", lambda m,r: m["assets"].append({**copy.deepcopy(m["assets"][0]),"id":"asset:duplicate"}))
    check("AI classification downgrade rejected", lambda m,r: r["units"][0].update(classification="source_context"))
    check("AI evidence mark rejected", lambda m,r: r["annotations"][0]["marks"].update(evidence_candidate=True))
    check("missing time anchor rejected", lambda m,r: r["units"][0].update(times={"event":{"kind":"relative","anchor_unit_id":"absent","relation":"after","original_text":"later"}}))
    check("reversed relative bounds rejected", lambda m,r: r["units"][0].update(times={"event":{"kind":"relative","pointer_text":"later","relation":"after","original_text":"later","offset_min_seconds":20,"offset_max_seconds":10}}))
    check("missing coverage rejected", lambda m,r: r["coverage"].pop())
    check("premature eligible state rejected", lambda m,r: m["quarantine"].update(state="eligible"), True)
    check("human-source retirement rejected", lambda m,r: m["sources"][0].update(classification="source_context",kind="human_export"))
    check("containment cycle rejected", lambda m,r: r["units"][0].update(parent_id=r["units"][0]["id"]))
    check("stale annotation generation rejected", lambda m,r: r["annotations"][0].update(subject_generation=7))
    for label, path, bad_hash in [("path traversal rejected","../outside",False),("missing file rejected","missing.bin",False),("changed file digest rejected",base["assets"][0]["path"],True)]:
        descriptor = copy.deepcopy(base["assets"][0]); descriptor["path"] = path
        if bad_hash: descriptor["digest"]["value"] = "0"*64
        try:
            checked_bytes(HERE / "examples/ai-chat", descriptor)
            cases[label] = False
        except (ValueError, OSError):
            cases[label] = True
    cases["invalid date rejected with explicit format checker"] = bool(structural({"kind":"point","instant":"yesterday","precision":"day","timezone_basis":"unknown"},"time"))
    return {"checked_at": datetime.now(timezone.utc).isoformat(),"overall_passed":all(x["schema_and_files_valid"] for x in packages.values()) and all(cases.values()),"schema_meta_valid":True,"positive_packages":packages,"negative_checks":cases,"application_or_live_tests":False,"corpus_mutations":False}


def main():
    """Print validation results, optionally saving a caller-selected report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package",nargs="?",type=Path)
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--report",type=Path)
    args = parser.parse_args()
    result = self_test() if args.self_test else inspect(args.package or HERE / "examples/ai-chat")
    encoded = json.dumps(result,indent=2,ensure_ascii=True)+"\n"
    if args.report:
        args.report.write_text(encoded,encoding="utf-8")
    print(encoded)
    raise SystemExit(0 if result.get("overall_passed",result.get("schema_and_files_valid",False)) else 1)


if __name__ == "__main__":
    main()
