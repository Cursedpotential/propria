"""Run the existing AI detector against this kit's synthetic fixture only.

Inputs: fixed checked-in fixture path; no CLI source selection or credentials.
Outputs: JSON with real detector package/pointer findings and explicit scope limits.
Effects: read-only local source inspection; no database, job, deployment, or file move.
Choose to verify reuse of existing detector code, never as an ingest acceptance test.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
KIT = Path(__file__).resolve().parents[2]
REPO = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(REPO / "modules/Consignatio/ContainerStudio/src"))

from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage


def snapshot(root: Path) -> dict[str, str]:
    """Read hashes of this small synthetic fixture to check source immutability."""
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def main() -> None:
    """Call the actual detector and report only observed synthetic-preview results."""
    root = KIT / "examples/native-export"
    before = snapshot(root)
    report = discover(LocalStorage(root), provider="ai_chat", source_id="synthetic-preview")
    packages = [item for item in report.packages if item.kind == "ai_conversation"]
    if len(packages) != 2:
        raise AssertionError(f"Expected 2 synthetic conversation packages, got {len(packages)}")
    if not all(item.identity.get("context_only") is True for item in packages):
        raise AssertionError("Detector did not preserve context-only identity")
    pointers = [member.record_pointer for item in packages for member in item.members]
    if not all(pointer for pointer in pointers):
        raise AssertionError("A conversation package is missing its source record pointer")
    if snapshot(root) != before:
        raise AssertionError("Synthetic source files changed during discovery")
    print(json.dumps({
        "scope": "synthetic_detector_preview_only",
        "detector_module": "propria_containerkit.detectors.ai_chat",
        "source_files": len(before),
        "conversation_packages": len(packages),
        "record_pointers": pointers,
        "context_only": True,
        "sources_unchanged": True,
        "finding_codes": sorted({item.get("code", "unknown") for item in report.unresolved}),
        "not_exercised": ["Unity", "DuckDB publication", "Temporal", "Surreal", "attachment resolution", "physical placement"],
    }, indent=2))


if __name__ == "__main__":
    main()
