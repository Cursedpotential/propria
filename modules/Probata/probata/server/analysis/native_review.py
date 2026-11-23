"""Verify native review enrollment against exact original contributions without storing bodies.

Inputs: server-resolved original metadata and a pinned portable unit. Outputs:
metadata-only contributor observations. Effects: bounded local file reads; no
registration, catalog changes, provider calls or evidence promotion.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

from server.analysis.portable_master.reopen import MasterInvalid, reopen, _Closure, _json
from server.analysis.portable_master.native import inventory_native, resolve_locator, source_value

MAX_ORIGINAL = 16 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
# chat_gemini_md is the registry ID; gemini_markdown is its ID before the 2026-11-22 rename, kept for older sources.
FORMATS = {"chatgpt": {"chatgpt-official-json"}, "claude": {"claude-ai-json"}, "chat_gemini_md": {"role-markdown"},
           "gemini_markdown": {"role-markdown"}}


class NativeDependency(MasterInvalid):
    """Report a precise missing review dependency; input code, output safe exception, no effects."""


def _canonical(value) -> str:
    """Compare native JSON without conflating booleans and numbers; input value, output text, no effects."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _declared_original_digest(source: dict, raw: bytes | None = None) -> None:
    """Validate an optional portable original pin against the same registered original bytes.

    Inputs: existing portable source and optional already verified original bytes.
    Outputs: precise dependency on an invalid/conflicting present receipt. Effects:
    none; absence remains valid and this never changes source identity or admission.
    """
    if "original_digest" not in source:
        return
    declared = source["original_digest"]
    if not isinstance(declared, dict) or set(declared) != {"algorithm", "value", "byte_length"}:
        raise NativeDependency("portable_original_digest_invalid")
    if declared["algorithm"] != "sha256":
        raise NativeDependency("portable_original_digest_algorithm_unsupported")
    if (
        not isinstance(declared["value"], str)
        or not re.fullmatch(r"[a-f0-9]{64}", declared["value"])
        or type(declared["byte_length"]) is not int
        or declared["byte_length"] < 0
    ):
        raise NativeDependency("portable_original_digest_invalid")
    if raw is not None and (
        declared["byte_length"] != len(raw) or declared["value"] != hashlib.sha256(raw).hexdigest()
    ):
        raise NativeDependency("portable_original_digest_mismatch")


def _path(root: Path, ref: str) -> Path:
    """Resolve a local reference under a private worker root; inputs refs, output path, read-only checks."""
    uri = urlsplit(ref)
    if uri.scheme != "file" or uri.netloc or uri.query or uri.fragment:
        raise NativeDependency("original_materialization_required")
    path = Path(url2pathname(uri.path))
    if not root.is_absolute() or not path.is_absolute():
        raise NativeDependency("invalid_materialization_root")
    try:
        relative = path.relative_to(root)
    except ValueError:
        raise NativeDependency("original_outside_materialization_root") from None
    current = root
    for part in ("", *relative.parts):
        current = current / part
        if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
            raise NativeDependency("linked_materialization")
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise NativeDependency("original_materialization_required")
    return path


def inspect_selection(request: dict, master_root: Path, original_root: Path) -> dict:
    """Reopen one native unit and verify all original contributions before returning metadata.

    Inputs: immutable master pin/unit and trusted registered original bindings.
    Outputs: exact mappings and component digests, never content. Effects: local
    reads under private worker-owned roots. Caller supplies authenticated scope
    and independently verifies registration/catalog; this function never mints IDs.
    """
    pin = request["pin"]
    relative = Path(pin["closure"])
    if not master_root.is_absolute() or relative.is_absolute() or ".." in relative.parts:
        raise NativeDependency("invalid_master_locator")
    path = master_root / relative
    current = master_root
    for part in ("", *relative.parts):
        current = current / part
        if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
            raise NativeDependency("linked_master")
    manifest_digest = {"algorithm": "sha256", "value": pin["manifest_sha256"], "byte_length": pin["manifest_bytes"]}
    # Use the existing bounded strict closure reader to classify malformed optional
    # receipts before full reopen rejects the manifest. Both reads use the same pin.
    manifest = _json(_Closure(path).read("manifest.json", manifest_digest))
    if isinstance(manifest, dict) and isinstance(manifest.get("sources"), list):
        for source in manifest["sources"]:
            if isinstance(source, dict):
                _declared_original_digest(source)
    master = reopen(path, manifest_digest)
    if master.manifest["master_id"] != pin["master_id"] or master.manifest["generation"] != pin["generation"]:
        raise NativeDependency("master_pin_mismatch")
    units = {unit["id"]: unit for unit in master.records["units"]}
    unit = units.get(pin["native_unit_id"])
    if not unit or unit.get("classification") != "ai_context":
        raise NativeDependency("native_unit_unavailable")
    refs = unit["source_refs"]
    if not refs or len(refs) > 64 or len({(r["source_id"], r["locator"]) for r in refs}) != len(refs):
        raise NativeDependency("contribution_set_invalid")
    originals = request["originals"]
    if len(originals) > 64 or len({x["source_label"] for x in originals}) != len(originals):
        raise NativeDependency("original_binding_ambiguous")
    by_label = {x["source_label"]: x for x in originals}
    if set(by_label) != {ref["source_id"] for ref in refs}:
        raise NativeDependency("all_contributing_originals_required")
    sources = {x["id"]: x for x in master.manifest["sources"]}
    inventory, total = {}, 0
    for label, original in by_label.items():
        source = sources.get(label)
        if not source or source["format"] not in FORMATS.get(original["source_format"], set()):
            raise NativeDependency("original_native_format_unsupported")
        length = original["original_bytes"]
        if type(length) is not int or not 0 < length <= MAX_ORIGINAL:
            raise NativeDependency("original_byte_limit")
        total += length
        if total > MAX_TOTAL:
            raise NativeDependency("original_aggregate_limit")
        original_path = _path(original_root, original["original_ref"])
        if original_path.stat().st_size != length:
            raise NativeDependency("original_byte_length_mismatch")
        with original_path.open("rb") as stream:
            raw = stream.read(length + 1)
        if len(raw) != length or hashlib.sha256(raw).hexdigest() != original["original_sha256"]:
            raise NativeDependency("original_digest_mismatch")
        _declared_original_digest(source, raw)
        inventory[label] = inventory_native(raw, source["format"])
    mappings = master.manifest.get("extensions", {}).get("propria.locators", [])
    contributions = []
    for ref in sorted(refs, key=lambda r: (r["source_id"], r["locator"])):
        matching = [
            m
            for m in mappings
            if m.get("unit_id") == unit["id"]
            and m.get("source_version_id") == ref["source_id"]
            and m.get("native_locator") == ref["locator"]
        ]
        if len(matching) != 1:
            raise NativeDependency("exact_contribution_mapping_required")
        mapping = matching[0]
        value = resolve_locator(master, mapping)
        # Confirm that a v1 mapping cannot substitute a primary value for a factored contribution.
        exact = source_value(unit, ref, units)
        expected = inventory[ref["source_id"]].get(ref["locator"])
        if (
            ref["locator"] not in inventory[ref["source_id"]]
            or _canonical(value) != _canonical(exact)
            or _canonical(exact) != _canonical(expected)
        ):
            raise NativeDependency("original_contribution_mismatch")
        contribution = {
            "source_label": ref["source_id"],
            "native_locator": ref["locator"],
            "mapping_contract": mapping["contract"],
            "native_value_pointer": mapping["native_value_pointer"],
            "native_resolver": mapping.get("native_resolver", ""),
            "mapping": mapping,
            "component_sha256": hashlib.sha256(_canonical(exact).encode()).hexdigest(),
        }
        contributions.append(contribution)
    return {"pin": pin, "originals": originals, "contributions": contributions}


def main() -> None:
    """Run the worker-only bounded JSON adapter; input stdin refs, output metadata/error code, local reads."""
    raw = sys.stdin.buffer.read(262145)
    try:
        if len(raw) > 262144:
            raise NativeDependency("request_byte_limit")
        result = inspect_selection(
            json.loads(raw),
            Path(os.environ["NATIVE_REVIEW_MASTER_ROOT"]),
            Path(os.environ["NATIVE_REVIEW_ORIGINAL_ROOT"]),
        )
        encoded = json.dumps({"observation": result}, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        if len(encoded.encode()) > 262144:
            raise NativeDependency("observation_byte_limit")
    except NativeDependency as exc:
        encoded = json.dumps({"dependency": str(exc)})
    except Exception:
        encoded = json.dumps({"dependency": "native_materialization_invalid_or_unavailable"})
    sys.stdout.write(encoded)


if __name__ == "__main__":
    main()
