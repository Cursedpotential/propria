"""Exercise real native reopen/contribution validation on retained synthetic files only."""

import copy
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from tests.native_review_fixture import build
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
    return inspect_selection(
        request or {"pin": value["pin"], "originals": value["originals"]},
        Path(value["master_root"]),
        Path(value["original_root"]),
    )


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


def test_matching_optional_original_digest_and_absent_pin(native):
    """Match a present original receipt while preserving absent-field support; real closure reads only."""
    absent = inspect(native)
    present = inspect(native, {"pin": native["digest_pins"]["matching"], "originals": native["originals"]})
    assert present["contributions"] == absent["contributions"]


@pytest.mark.parametrize(
    "variant,code",
    [
        ("different_export_same_component", "portable_original_digest_mismatch"),
        ("wrong_length", "portable_original_digest_mismatch"),
        ("unsupported_algorithm", "portable_original_digest_algorithm_unsupported"),
        *[
            (name, "portable_original_digest_invalid")
            for name in (
                "malformed_value",
                "missing_length",
                "null",
                "boolean_length",
                "negative_length",
                "extra_field",
            )
        ],
    ],
)
def test_conflicting_or_malformed_present_original_digest(native, variant, code):
    """Reject conflicting/malformed declared original pins with safe exact codes; actual reopen path only."""
    with pytest.raises(NativeDependency, match="^" + code + "$"):
        inspect(native, {"pin": native["digest_pins"][variant], "originals": native["originals"]})


def test_same_selected_component_cannot_replace_declared_original(native):
    """Keep selected n1 equal but change original n2 and its valid registered byte pins; retained synthetic write."""
    originals = copy.deepcopy(native["originals"])
    original = originals[1]
    path = Path(urlsplit(original["original_ref"]).path)
    before = path.read_bytes()
    changed = before.replace(b"Bob Jones.", b"Rob Jones. With additional source detail.")
    assert json.loads(before)["mapping"]["n1"] == json.loads(changed)["mapping"]["n1"]
    different = path.with_name("different-export-same-component.json")
    different.write_bytes(changed)
    original.update(
        original_ref=different.as_uri(),
        original_bytes=len(changed),
        original_sha256=hashlib.sha256(changed).hexdigest(),
    )
    with pytest.raises(NativeDependency, match="^portable_original_digest_mismatch$"):
        inspect(native, {"pin": native["digest_pins"]["matching"], "originals": originals})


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
    original.update(
        original_ref=changed.as_uri(), original_bytes=len(raw), original_sha256=hashlib.sha256(raw).hexdigest()
    )
    with pytest.raises(NativeDependency, match="original_contribution_mismatch"):
        inspect(native, request)


def test_factored_contribution_preserves_exact_v2_mapping(native):
    """Use actual cross-format consolidation and native resolvers; metadata output, retained synthetic files."""
    from tests.test_portable_master_profiles import source, raw, native_chat, markdown
    from server.analysis.portable_master.compose import compose
    from server.analysis.portable_master.crossformat import consolidate
    from server.analysis.portable_master.files import publish
    from server.analysis.portable_master.native import decode

    inputs = [
        (source("native", "chatgpt-official-json"), raw(native_chat()), "chatgpt"),
        (source("markdown", "role-markdown"), markdown(), "gemini_markdown"),
    ]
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
            originals.append(
                {
                    "source_label": src["id"],
                    "original_ref": path.as_uri(),
                    "source_format": fmt,
                    "original_bytes": len(data),
                    "original_sha256": hashlib.sha256(data).hexdigest(),
                }
            )
    receipt = publish(combined, Path(native["master_root"]))
    pin = {
        "closure": Path(receipt["package_path"]).relative_to(native["master_root"]).as_posix(),
        "master_id": combined.manifest["master_id"],
        "generation": combined.manifest["generation"],
        "manifest_sha256": receipt["manifest_digest"]["value"],
        "manifest_bytes": receipt["manifest_digest"]["byte_length"],
        "native_unit_id": target["id"],
    }
    observed = inspect(native, {"pin": pin, "originals": originals})
    assert any(c["mapping"] == mapping for c in observed["contributions"])
    assert len(observed["contributions"]) == len(target["source_refs"])


@pytest.mark.parametrize(
    "change,code",
    [
        ("missing", "all_contributing_originals_required"),
        ("duplicate", "original_binding_ambiguous"),
        ("wrong_digest", "original_digest_mismatch"),
        ("wrong_format", "original_native_format_unsupported"),
        ("wrong_length", "original_byte_length_mismatch"),
        ("outside", "original_outside_materialization_root"),
    ],
)
def test_no_partial_observation(native, change, code):
    """Reject missing/altered contributor authority before returning a usable observation; reads only."""
    request = {"pin": native["pin"], "originals": copy.deepcopy(native["originals"])}
    if change == "missing":
        request["originals"].pop()
    elif change == "duplicate":
        request["originals"].append(request["originals"][0])
    elif change == "wrong_digest":
        request["originals"][1]["original_sha256"] = "0" * 64
    elif change == "wrong_format":
        request["originals"][1]["source_format"] = "claude"
    elif change == "wrong_length":
        request["originals"][1]["original_bytes"] -= 1
    elif change == "outside":
        request["originals"][1]["original_ref"] = "file:///outside/original.json"
    with pytest.raises(NativeDependency, match=code):
        inspect(native, request)
