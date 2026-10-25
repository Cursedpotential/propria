"""Exercise real native reopen/contribution validation on retained synthetic files only."""
import copy
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from native_review_fixture import build
from server.analysis.native_review import inspect_selection, NativeDependency
from urllib.parse import urlsplit


@pytest.fixture
def native():
    """Build a retained fixture under an explicit server root; output metadata, additive file writes."""
    root = os.environ.get("U01_RESULT_TEST_ROOT")
    if not root:
        pytest.skip("explicit retained server root required")
    return build(Path(root) / ("native-review-" + uuid4().hex))


def inspect(value, request=None):
    """Invoke actual pure inspector with configured roots; outputs metadata, bounded file reads."""
    return inspect_selection(request or {"pin": value["pin"], "originals": value["originals"]},
                             Path(value["master_root"]), Path(value["original_root"]))


def test_multi_original_and_many_units(native):
    """Keep both contributing exports and distinct units with no body in output; actual file reads."""
    observed = inspect(native)
    assert len(observed["contributions"]) == 2
    assert {c["source_label"] for c in observed["contributions"]} == {"source:one", "source:two"}
    assert "PRIVATE-NATIVE-REVIEW-FIXTURE" not in json.dumps(observed)
    second = inspect(native, {"pin": native["second_pin"], "originals": native["originals"]})
    assert second["pin"]["native_unit_id"] != observed["pin"]["native_unit_id"]
    later = inspect(native, {"pin": native["later_pin"], "originals": native["originals"]})
    expected = copy.deepcopy(observed["contributions"])
    for contribution in expected:
        contribution["mapping"]["generation"] = 2
    assert later["contributions"] == expected


def test_changed_original_component_is_not_primary_substitution(native):
    """Reject a differently valued original even with internally matching byte pins; retained synthetic write."""
    request = {"pin": native["pin"], "originals": copy.deepcopy(native["originals"])}
    original = request["originals"][1]
    path = Path(urlsplit(original["original_ref"]).path)
    value = json.loads(path.read_bytes())
    value["mapping"]["n1"]["message"]["metadata"]["unknown"][0] = 0
    raw = json.dumps(value).encode()
    changed = path.with_name("changed-original.json")
    changed.write_bytes(raw)
    original.update(original_ref=changed.as_uri(), original_bytes=len(raw), original_sha256=hashlib.sha256(raw).hexdigest())
    with pytest.raises(NativeDependency, match="original_contribution_mismatch"):
        inspect(native, request)


def test_factored_contribution_preserves_exact_v2_mapping(native):
    """Use actual cross-format consolidation and native resolvers; metadata output, retained synthetic files."""
    from test_portable_master_profiles import source, raw, native_chat, markdown
    from server.analysis.portable_master.compose import compose
    from server.analysis.portable_master.crossformat import consolidate
    from server.analysis.portable_master.files import publish
    from server.analysis.portable_master.native import decode
    inputs = [(source("native", "chatgpt-official-json"), raw(native_chat()), "chatgpt"),
              (source("markdown", "role-markdown"), markdown(), "gemini_markdown")]
    draft = compose(decode(*inputs[0][:2]), created_at="2026-10-25T08:00:00Z")
    combined, _, separate = consolidate(draft, [decode(*inputs[1][:2])[0]], created_at="2026-10-25T08:00:00Z")
    assert not separate
    mapping = next(m for m in combined.mappings if m["contract"] == "ai-master-locator/v2")
    target = next(u for u in combined.records["units"] if u["id"] == mapping["unit_id"])
    labels = {r["source_id"] for r in target["source_refs"]}
    originals = []
    for src, data, fmt in inputs:
        path = Path(native["original_root"]) / (src["id"].split(":")[1] + ".original")
        path.write_bytes(data)
        if src["id"] in labels:
            originals.append({"source_label": src["id"], "original_ref": path.as_uri(), "source_format": fmt,
                              "original_bytes": len(data), "original_sha256": hashlib.sha256(data).hexdigest()})
    receipt = publish(combined, Path(native["master_root"]))
    pin = {"closure": Path(receipt["package_path"]).relative_to(native["master_root"]).as_posix(),
           "master_id": combined.manifest["master_id"], "generation": combined.manifest["generation"],
           "manifest_sha256": receipt["manifest_digest"]["value"], "manifest_bytes": receipt["manifest_digest"]["byte_length"],
           "native_unit_id": target["id"]}
    observed = inspect(native, {"pin": pin, "originals": originals})
    assert any(c["mapping"] == mapping for c in observed["contributions"])
    assert len(observed["contributions"]) == len(target["source_refs"])


@pytest.mark.parametrize("change,code", [
    ("missing", "all_contributing_originals_required"),
    ("duplicate", "original_binding_ambiguous"),
    ("wrong_digest", "original_digest_mismatch"),
    ("wrong_format", "original_native_format_unsupported"),
    ("wrong_length", "original_byte_length_mismatch"),
    ("outside", "original_outside_materialization_root"),
])
def test_no_partial_observation(native, change, code):
    """Reject missing/altered contributor authority before returning a usable observation; reads only."""
    request = {"pin": native["pin"], "originals": copy.deepcopy(native["originals"])}
    if change == "missing": request["originals"].pop()
    elif change == "duplicate": request["originals"].append(request["originals"][0])
    elif change == "wrong_digest": request["originals"][1]["original_sha256"] = "0" * 64
    elif change == "wrong_format": request["originals"][1]["source_format"] = "claude"
    elif change == "wrong_length": request["originals"][1]["original_bytes"] -= 1
    elif change == "outside": request["originals"][1]["original_ref"] = "file:///outside/original.json"
    with pytest.raises(NativeDependency, match=code): inspect(native, request)
