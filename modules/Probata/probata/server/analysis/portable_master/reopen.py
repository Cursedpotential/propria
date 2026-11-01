"""Reopen pinned portable AI masters and compare independent input observations.

Inputs: a materialized portable closure and independently pinned manifest digest.
Outputs: exact retained records/assets or explicit errors, plus bounded reports.
Effects: local reads only. Choose after an existing retained-object reader has
materialized exact versions, never as a parser, writer, custody or quarantine tool.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from .validation import cross_checks, structural

MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_CLOSURE_BYTES = 64 * 1024 * 1024
MAX_RECORDS = 10000
MAX_FILES = 1024
KINDS = {
    "units": "unit",
    "relations": "relation",
    "annotations": "annotation",
    "coverage": "coverage",
    "inventory": "inventory_item",
}


class MasterInvalid(ValueError):
    """Reject an invalid, unavailable or over-budget portable closure.

    Inputs: diagnostic. Outputs: permanent failure. Effects: none. Choose over
    empty successful results when exact retained content cannot be established.
    """


def digest(raw: bytes) -> dict[str, Any]:
    """Describe exact derivative bytes for readback integrity, not custody.

    Inputs: bounded bytes. Outputs: portable digest. Effects: none. Use for
    manifest/member pin comparison, never to assert source authenticity.
    """
    return {"algorithm": "sha256", "value": hashlib.sha256(raw).hexdigest(), "byte_length": len(raw)}


def _unique_pairs(pairs):
    """Reject ambiguous JSON objects; inputs: pairs; outputs: dict; effects: none."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise MasterInvalid("duplicate JSON key: " + key)
        result[key] = value
    return result


def _json(raw):
    """Decode strict JSON; inputs: bytes/text; outputs: value; effects: none."""

    def invalid_constant(value):
        raise MasterInvalid("non-finite JSON number: " + value)

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise MasterInvalid("JSON number exceeds finite range")
        return number

    try:
        return json.loads(
            raw, object_pairs_hook=_unique_pairs, parse_constant=invalid_constant, parse_float=finite_float
        )
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise MasterInvalid("invalid portable JSON: " + str(exc)) from exc


class _Closure:
    """Read a bounded local closure without fetching external source locations.

    Inputs: portable root. Outputs: verified member bytes. Effects: reads only.
    Select for on-demand portable downloads, not arbitrary filesystem browsing.
    """

    def __init__(self, root: Path):
        self.root = root.resolve(strict=True)
        if not self.root.is_dir():
            raise MasterInvalid("portable root is not a directory")
        self.total = 0
        self.files = 0

    def read(self, name: str, expected: dict | None = None) -> bytes:
        """Read one canonical safe member and check its pinned bytes.

        Inputs: relative path/digest. Outputs: exact bytes. Effects: bounded read.
        Reject links and special files rather than follow external dependencies.
        """
        relative = PurePosixPath(name)
        if (
            not name
            or name != relative.as_posix()
            or relative.is_absolute()
            or any(p in (".", "..") or p.endswith((".", " ")) for p in relative.parts)
            or re.search(r"[\\:\x00-\x1f]", name)
        ):
            raise MasterInvalid("unsafe portable member path")
        target = self.root
        for part in relative.parts:
            target = target / part
            if target.is_symlink() or getattr(target, "is_junction", lambda: False)():
                raise MasterInvalid("portable member links are not allowed")
        if not target.resolve(strict=True).is_relative_to(self.root) or not target.is_file():
            raise MasterInvalid("portable member is unavailable or outside closure")
        if target.stat().st_size > MAX_FILE_BYTES:
            raise MasterInvalid("portable member exceeds byte budget")
        self.files += 1
        if self.files > MAX_FILES:
            raise MasterInvalid("portable closure exceeds file budget")
        with target.open("rb") as stream:
            raw = stream.read(min(MAX_FILE_BYTES, MAX_CLOSURE_BYTES - self.total) + 1)
        self.total += len(raw)
        if len(raw) > MAX_FILE_BYTES or self.total > MAX_CLOSURE_BYTES:
            raise MasterInvalid("portable closure exceeds byte budget")
        if expected is not None and digest(raw) != expected:
            raise MasterInvalid("portable member digest/length mismatch: " + name)
        return raw


@dataclass(frozen=True)
class ReopenedMaster:
    """Carry one reopened generation outside workflow history.

    Inputs/outputs: exact manifest, records and asset bytes. Effects: none.
    Use in a bounded reader process; workflow callers receive report references.
    """

    manifest: dict
    records: dict[str, list[dict]]
    asset_bytes: dict[str, bytes]
    manifest_digest: dict


def reopen(root: Path, expected_manifest_digest: dict) -> ReopenedMaster:
    """Open one pinned portable generation using only its local asset closure.

    Inputs: package directory and digest from the trusted retained-object receipt.
    Outputs: exact validated records/assets. Effects: bounded local reads; no
    exports, databases, network, writes, hashing of originals or provider calls.
    Choose for cold readback, separately from completeness comparison below.
    """
    try:
        if structural(expected_manifest_digest, "digest"):
            raise MasterInvalid("an exact manifest digest and byte length are required")
        closure = _Closure(Path(root))
        raw = closure.read("manifest.json", expected_manifest_digest)
        manifest = _json(raw)
        issues = structural(manifest)
        if issues:
            raise MasterInvalid("invalid manifest: " + "; ".join(issues[:5]))
        if manifest["classification"] != "ai_context" or manifest["formal_evidence"] != "not_admitted":
            raise MasterInvalid("this reader requires a context-only AI master")
        records: dict[Any, list[Any]] = {kind: [] for kind in KINDS}
        paths = {"manifest.json"}
        count = 0
        for descriptor in manifest["record_sets"]:
            name = descriptor["path"]
            if name in paths:
                raise MasterInvalid("duplicate record member path")
            paths.add(name)
            rows = []
            for line in closure.read(name, descriptor["digest"]).splitlines():
                if not line.strip():
                    continue
                count += 1
                if count > MAX_RECORDS:
                    raise MasterInvalid("portable closure exceeds record budget")
                row = _json(line)
                issues = structural(row, KINDS[descriptor["kind"]])
                if issues:
                    raise MasterInvalid("invalid record: " + "; ".join(issues[:5]))
                rows.append(row)
            if len(rows) != descriptor["record_count"]:
                raise MasterInvalid("record count mismatch")
            records[descriptor["kind"]].extend(rows)
        assets = {}
        for asset in manifest["assets"]:
            if asset["status"] != "stored" or "path" not in asset:
                raise MasterInvalid("asset closure unresolved: " + asset["id"])
            if asset["path"] in paths:
                raise MasterInvalid("asset aliases another package member")
            paths.add(asset["path"])
            assets[asset["id"]] = closure.read(asset["path"], asset["digest"])
        # Receipt bytes are checked; their claims are never treated as authority.
        descriptors = [c["receipt"] for c in manifest["verification"].values() if "receipt" in c]
        descriptors += [manifest[k] for k in ("previous_generation",) if k in manifest]
        if "operation_receipt" in manifest["quarantine"]:
            descriptors.append(manifest["quarantine"]["operation_receipt"])
        for descriptor in descriptors:
            closure.read(descriptor["path"], descriptor["digest"])
        issues = cross_checks(manifest, records)
        if issues:
            raise MasterInvalid("invalid references: " + "; ".join(issues[:5]))
        # Extension references must close over this generation as well.
        from .native import resolve_locator, source_value

        units = {u["id"]: u for u in records["units"]}
        for unit in units.values():
            for contribution in unit["extensions"].get("propria.contributions", []):
                ref = contribution["source_ref"]
                if ref not in unit["source_refs"]:
                    raise MasterInvalid("contribution lacks a retained source reference")
                source_value(unit, ref, units)
        reopened = ReopenedMaster(manifest, records, assets, digest(raw))
        for mapping in manifest.get("extensions", {}).get("propria.locators", []):
            resolve_locator(reopened, mapping)
        return reopened
    except (OSError, RecursionError, KeyError, TypeError) as exc:
        raise MasterInvalid("portable closure could not be reopened: " + str(exc)) from exc


@dataclass(frozen=True)
class ComponentObservation:
    """Describe one independently observed input component for exact comparison.

    Inputs: inventory identity, exact source locator, target and JSON pointer/value.
    Outputs: immutable comparison request. Effects: none. Use observations from
    the independent native inventory adapter, never the master's own coverage.
    An empty pointer on an asset compares actual bytes rather than its descriptor.
    """

    inventory_id: str
    source_ref: dict
    target: dict
    pointer: str
    expected: Any


def _pointer(value: Any, pointer: str) -> Any:
    """Resolve a strict JSON pointer; inputs: value/path; outputs: value; effects: none."""
    if pointer == "":
        return value
    if not pointer.startswith("/") or re.search(r"~(?![01])", pointer):
        raise MasterInvalid("invalid component JSON pointer")
    for token in pointer[1:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", token):
                raise MasterInvalid("invalid component array index")
            value = value[int(token)]
        elif isinstance(value, dict):
            value = value[token]
        else:
            raise MasterInvalid("component pointer traverses a scalar")
    return value


def compare_components(master: ReopenedMaster, observations: list[ComponentObservation]) -> dict:
    """Compare every supplied independent observation with retained component values.

    Inputs: reopened master and bounded external inventory observations. Outputs:
    exact membership/value failures and a scoped comparison result. Effects: none.
    Use after cold reopen; this does not certify the inventory's independence,
    native-parser coverage, identity matching or whole-source semantic completeness.
    """
    if not observations or len(observations) > MAX_RECORDS:
        raise MasterInvalid("independent observations are empty or over budget")
    inventory = {r["id"]: r for r in master.records["inventory"]}
    coverage = {r["inventory_id"]: r for r in master.records["coverage"]}
    targets = {
        "source": master.manifest["sources"],
        "actor": master.manifest["actors"],
        "asset": master.manifest["assets"],
        "unit": master.records["units"],
        "relation": master.records["relations"],
    }
    lookup = {(kind, row["id"]): row for kind, rows in targets.items() for row in rows}
    observed_ids = [o.inventory_id for o in observations]
    errors = []
    if len(observed_ids) != len(set(observed_ids)):
        errors.append("duplicate independent observation identity")
    if set(observed_ids) != set(inventory):
        errors.append("independent inventory membership differs from master")
    for observation in observations:
        label = observation.inventory_id
        try:
            item, decision = inventory[label], coverage[label]
            if item["source_ref"] != observation.source_ref:
                raise MasterInvalid("source occurrence/locator differs")
            if decision["disposition"] != "represented" or observation.target not in decision["targets"]:
                raise MasterInvalid("coverage is unresolved, opaque or points elsewhere")
            key = (observation.target["type"], observation.target["id"])
            target = lookup[key]
            refs = target.get("source_refs", []) + [o["source_ref"] for o in target.get("occurrences", [])]
            if key[0] == "source":
                if key[1] != observation.source_ref["source_id"]:
                    raise MasterInvalid("source target differs")
            elif observation.source_ref not in refs:
                raise MasterInvalid("target does not retain component contribution link")
            actual = (
                master.asset_bytes[key[1]]
                if key[0] == "asset" and observation.pointer == ""
                else _pointer(target, observation.pointer)
            )
            # JSON's bool/int equivalence in Python must not hide a type change.
            if isinstance(observation.expected, bytes):
                equal = isinstance(actual, bytes) and actual == observation.expected
            else:
                equal = json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(
                    observation.expected, sort_keys=True, allow_nan=False
                )
            if not equal:
                raise MasterInvalid("retained component value differs from independent input")
        except (KeyError, IndexError, TypeError, ValueError, RecursionError) as exc:
            errors.append(label + ": " + str(exc))
    return {
        "manifest_digest": master.manifest_digest,
        "master_id": master.manifest["master_id"],
        "generation": master.manifest["generation"],
        "observations_compared": len(observations),
        "passed": not errors,
        "errors": errors,
        "scope": "Exact supplied observations only; not inventory authority or source completeness",
    }


def quarantine_plan(master: ReopenedMaster, comparison: dict) -> dict:
    """Return explicit unsatisfied retirement dependencies without mutating sources.

    Inputs: reopened master and comparison report. Outputs: blocked source plan.
    Effects: none. Use for dependency handoff; never interprets caller-supplied
    passed flags as authorization or marks a whole ZIP eligible from one chat.
    """
    blockers = [
        "Independent native inventory authority and whole-container membership require verification",
        "Cross-conversation, shared-reference and annotation dependencies require verification",
        "Production retained-object and receipt authority integration is pending",
    ]
    if comparison.get("manifest_digest") != master.manifest_digest or not comparison.get("passed"):
        blockers.insert(0, "Exact-generation independent component comparison has not passed")
    if any(c["disposition"] != "represented" for c in master.records["coverage"]):
        blockers.insert(0, "Unresolved or opaque components remain")
    return {
        "master_id": master.manifest["master_id"],
        "generation": master.manifest["generation"],
        "manifest_digest": master.manifest_digest,
        "source_ids": master.manifest["quarantine"]["source_ids"],
        "state": "blocked",
        "blockers": blockers,
        "quarantine_authorized": False,
        "source_mutations": False,
    }
