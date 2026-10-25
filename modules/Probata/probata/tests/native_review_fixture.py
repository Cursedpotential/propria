"""Build retained native review fixtures with the real portable composer/publisher.

Inputs: explicit isolated directory. Outputs: metadata-only fixture JSON. Effects:
additive synthetic original/master files, no provider calls or deletion.
"""
import copy
import hashlib
import json
import sys
from pathlib import Path

from test_portable_master_consolidation import source, node, raw
from server.analysis.portable_master.native import decode
from server.analysis.portable_master.compose import compose
from server.analysis.portable_master.files import publish


def build(root: Path) -> dict:
    """Publish two source contributions and two native units; inputs root, outputs refs, retained writes."""
    root.mkdir(parents=True, exist_ok=True)
    original = raw({"id": "11111111-2222-3333-4444-555555555555", "mapping": {
        "n1": node("Alice Smith. PRIVATE-NATIVE-REVIEW-FIXTURE"), "n2": node("Bob Jones.")}})
    originals = []
    exports = []
    for label in ("one", "two"):
        path = root / (label + ".json")
        path.write_bytes(original)
        originals.append({"source_label": "source:" + label, "original_ref": path.as_uri(),
                          "original_sha256": hashlib.sha256(original).hexdigest(),
                          "original_bytes": len(original), "source_format": "chatgpt"})
        exports.extend(decode(source(label), original))
    draft = compose(exports, created_at="2026-10-25T08:00:00Z")
    masters = root / "masters"
    published = publish(draft, masters)

    def pin(receipt, locator):
        """Select exact published locator; inputs receipt/locator, output immutable pin, no effects."""
        row = next(m for m in draft.mappings if m["native_locator"] == locator)
        return {"closure": Path(receipt["package_path"]).relative_to(masters).as_posix(),
                "master_id": draft.manifest["master_id"], "generation": draft.manifest["generation"],
                "manifest_sha256": receipt["manifest_digest"]["value"],
                "manifest_bytes": receipt["manifest_digest"]["byte_length"], "native_unit_id": row["unit_id"]}

    first, second = pin(published, "/mapping/n1"), pin(published, "/mapping/n2")
    next_draft = copy.deepcopy(draft)
    next_draft.manifest["generation"] = 2
    for mapping in next_draft.mappings:
        mapping["generation"] = 2
    next_draft.manifest["extensions"]["propria.locators"] = next_draft.mappings
    next_receipt = publish(next_draft, masters)
    later = {**first, "generation": 2, "closure": Path(next_receipt["package_path"]).relative_to(masters).as_posix(),
             "manifest_sha256": next_receipt["manifest_digest"]["value"],
             "manifest_bytes": next_receipt["manifest_digest"]["byte_length"]}
    return {"master_root": str(masters), "original_root": str(root), "pin": first,
            "second_pin": second, "later_pin": later, "originals": originals}


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1]))))
