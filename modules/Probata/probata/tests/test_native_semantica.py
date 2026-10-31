"""Exercise real native reopening, donor extraction and immutable result bytes in retained VPS fixtures."""

import copy
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest

from server.analysis import native_semantica as producer, retained_result_io as storage
from server.analysis.native_review import inspect_selection
from server.analysis.portable_master.compose import compose
from server.analysis.portable_master.files import publish
from server.analysis.portable_master.native import decode
from server.analysis.semantica_worker import SemanticaPatternWorker
from tests.test_portable_master_consolidation import source, node, raw


@pytest.fixture
def native_result(monkeypatch):
    """Create real synthetic exports; these authority UUIDs are fixtures, with actual SQL issuance tested by Go."""
    configured = os.environ.get("U01_RESULT_TEST_ROOT")
    if not configured:
        pytest.skip("explicit retained VPS fixture root required")
    root = Path(configured) / ("native-semantica-" + uuid4().hex)
    root.mkdir(parents=True)
    # More than 25 repeated accepted entity occurrences; emoji preserves codepoint distinction.
    text = (
        "🌲 Alice Smith founded Acme Corp in 2020. " + "Alice Smith. " * 30 + " Acme Corp acquired Apple Inc. tomorrow."
    )
    exported = raw(
        {
            "id": "11111111-2222-3333-4444-555555555555",
            "mapping": {
                "a": node(text),
                "b": node("Bob Jones works for Acme Corp. Acme Corp acquired Apple Inc. in 2024."),
                "empty": node(""),
                "root": {"parent": None, "children": [], "message": None},
            },
        }
    )
    originals = []
    inputs = []
    for label in ("one", "two"):
        path = root / (label + ".json")
        path.write_bytes(exported)
        originals.append(
            {
                "source_label": "source:" + label,
                "original_ref": path.as_uri(),
                "original_sha256": hashlib.sha256(exported).hexdigest(),
                "original_bytes": len(exported),
                "source_format": "chatgpt",
                "source_version_id": str(uuid4()),
                "registration_receipt_ref": str(uuid4()),
            }
        )
        inputs.extend(decode(source(label), exported))
    draft = compose(inputs, created_at="2026-10-25T08:00:00Z")
    masters = root / "masters"
    published = publish(draft, masters)
    units = []
    selectors = []
    for locator in ("/mapping/a", "/mapping/b", "/mapping/empty", "/mapping/root"):
        mapping = next(m for m in draft.mappings if m["native_locator"] == locator)
        pin = {
            "closure": Path(published["package_path"]).relative_to(masters).as_posix(),
            "master_id": draft.manifest["master_id"],
            "generation": draft.manifest["generation"],
            "manifest_sha256": published["manifest_digest"]["value"],
            "manifest_bytes": published["manifest_digest"]["byte_length"],
            "native_unit_id": mapping["unit_id"],
        }
        observed = inspect_selection({"pin": pin, "originals": originals}, masters, root)
        uid = str(uuid4())
        units.append({"unit_id": uid, "unit_revision": "9007199254740993", "observation": observed})
        selectors.append(
            {"kind": "native_ai", "source_handle": "", "unit_id": uid, "unit_revision": "9007199254740993"}
        )
    authority = {
        "selection": {
            "scope": {
                "operating_mode": "LIVE",
                "actor_subject_uid": "native-owner",
                "matter_id": "01a0f751-e07b-75cc-9ad5-63ad9449a8ba",
                "court_case_id": "01a0f751-e07b-76a1-a738-eb3e3aa3e68c",
            },
            "collection_id": str(uuid4()),
            "collection_revision": "9007199254740993",
            "request_id": "native-result-" + uuid4().hex,
            "selections": selectors,
        },
        "units": units,
    }
    monkeypatch.setenv("AI_CONTENT_ROOT", str(root / "results"))
    return authority, masters, root


def execute(fixture):
    """Call the real producer and exact opener; inputs fixture, outputs receipt/bundle, retained I/O."""
    authority, masters, root = fixture
    receipt = producer.produce(authority, masters, root)
    data = storage.read_exact(
        receipt["result_ref"], root=root / "results", sha256=receipt["sha256"], byte_length=receipt["bytes"]
    )
    return receipt, storage.parse(data)


def test_actual_lossless_native_result(native_result):
    """Keep every donor family/occurrence/contributor and exact externally reopenable support."""
    receipt, bundle = execute(native_result)
    authority, _, _ = native_result
    assert receipt["profile"] == producer.PROFILE and receipt["result_version"] == receipt["sha256"]
    assert "Alice" not in json.dumps(receipt) and "source_version_id" not in json.dumps(receipt)
    assert bundle["request"]["authority"] == authority
    assert all(len(row["observation"]["contributions"]) == 2 for row in bundle["support"].values())
    assert bundle["coverage"]["counts"] == {
        "selected": 4,
        "attempted": 3,
        "processed": 3,
        "unsupported": 1,
        "failed": 0,
        "rejected": len(bundle["rejections"]),
        "rejected_records": sum(o["rejected"] > 0 for o in bundle["coverage"]["outcomes"]),
    }
    assert bundle["support"][authority["units"][0]["unit_id"]]["native_metadata"]["native_role"] == "user"
    assert len(bundle["entities"]) > 25 and bundle["facts"] and bundle["events"] and bundle["rejections"]
    for entity in bundle["entities"]:
        body = bundle["support"][entity["provenance"]["source_raw_id"]]["text"]
        span = entity["occurrence"]
        assert body[span["start"] : span["end"]] == producer.hydrate(
            entity["provenance"]["evidence_quote"], bundle["support"]
        )
        assert entity["provenance"]["source_raw_table"] == "retained_native_projection"
    assert all(f["endpoints"]["subject"]["occurrence"] for f in bundle["facts"])
    unresolved = [r for r in bundle["rejections"] if r["reason"] == "unresolved_event_time"]
    assert unresolved and unresolved[0]["source_support"]["raw_time"] is None
    assert "tomorrow" in producer.hydrate(
        unresolved[0]["source_support"]["source"]["evidence_quote"], bundle["support"]
    )
    assert bundle["family_coverage"]["statements"] == "unsupported"
    assert execute(native_result) == (receipt, bundle)


def test_actual_worker_output_is_reversibly_preserved(native_result):
    """Compare all actual donor products, including rejections and exact event support, with hydrated external bytes."""
    _, bundle = execute(native_result)
    authority, masters, root = native_result
    support, _, records = producer._open_units(authority, masters, root)
    actual = SemanticaPatternWorker().extract(
        producer.NativeBatch(
            batch_id=authority["selection"]["request_id"],
            matter_id=authority["selection"]["scope"]["matter_id"],
            records=tuple(records),
        )
    )
    for family in producer.FAMILIES:
        recovered = producer.hydrate(bundle[family], support)
        for item in recovered:
            for key in ("support_ref", "occurrence", "endpoints"):
                item.pop(key, None)
            if item.get("source_support"):
                item["source_support"].pop("span_unit", None)
        assert recovered == [row.model_dump(mode="json") for row in getattr(actual, family)]


def test_lost_ack_reopens_identical_bytes_without_recompute(native_result, monkeypatch):
    """Lose return after actual immutable commit; retry reopens exact bytes without invoking donor again."""
    saved = {}
    original = producer._summary

    def lose(ref, bundle):
        saved.update(original(ref, bundle))
        raise ConnectionError("synthetic acknowledgement loss")

    monkeypatch.setattr(producer, "_summary", lose)
    with pytest.raises(ConnectionError):
        execute(native_result)
    monkeypatch.setattr(producer, "_summary", original)

    def forbid(*args, **kwargs):
        raise AssertionError("committed result recomputed")

    monkeypatch.setattr(SemanticaPatternWorker, "extract", forbid)
    receipt, _ = execute(native_result)
    assert receipt == saved


def test_record_atomic_failure_preserves_neighbors_and_safe_coverage(native_result, monkeypatch):
    """Inject after actual entity extraction; keep successful neighbors and drop every failed-record product."""
    original = SemanticaPatternWorker._relations
    failed_id = native_result[0]["units"][0]["unit_id"]

    def broken(self, record, *args):
        if record.source_raw_id == failed_id:
            raise RuntimeError("PRIVATE SOURCE ERROR Alice Smith")
        return original(self, record, *args)

    monkeypatch.setattr(SemanticaPatternWorker, "_relations", broken)
    receipt, bundle = execute(native_result)
    assert bundle["coverage"]["counts"]["failed"] == 1 and bundle["coverage"]["counts"]["processed"] == 2
    assert bundle["failures"][0]["error"] == "semantica_record_extraction_failed"
    assert all(
        p["provenance"]["source_raw_id"] != failed_id for f in ("entities", "facts", "events") for p in bundle[f]
    )
    assert "PRIVATE SOURCE ERROR" not in json.dumps(bundle) and "Alice" not in json.dumps(receipt)
    assert execute(native_result)[0] == receipt


@pytest.mark.parametrize(
    "change",
    [
        "dev",
        "kind",
        "revision",
        "member",
        "duplicate",
        "mixed",
        "omitted",
        "component",
        "locator",
        "original",
        "original_uuid",
    ],
)
def test_authority_refusal_has_no_external_result(native_result, change):
    """Reject changed authority and observations before persistence; actual native opener checks all originals."""
    authority, masters, root = native_result
    bad = copy.deepcopy(authority)
    if change == "dev":
        bad["selection"]["scope"]["operating_mode"] = "DEV"
    elif change == "kind":
        bad["selection"]["selections"][0]["kind"] = "document"
    elif change == "revision":
        bad["selection"]["selections"][0]["unit_revision"] = 9007199254740993
    elif change == "member":
        bad["units"][0]["unit_id"] = str(uuid4())
    elif change == "duplicate":
        bad["units"][1] = bad["units"][0]
        bad["selection"]["selections"][1] = bad["selection"]["selections"][0]
    elif change == "mixed":
        bad["units"][1]["observation"]["pin"]["generation"] += 1
    elif change == "omitted":
        bad["units"][0]["observation"]["contributions"].pop()
    elif change == "component":
        bad["units"][0]["observation"]["contributions"][1]["component_sha256"] = "0" * 64
    elif change == "locator":
        bad["units"][0]["observation"]["contributions"][1]["mapping"]["native_locator"] = "/missing"
    elif change == "original":
        bad["units"][0]["observation"]["originals"][1]["original_sha256"] = "0" * 64
    elif change == "original_uuid":
        bad["units"][0]["observation"]["originals"][1]["source_version_id"] = "opaque-source"
    with pytest.raises(Exception):
        producer.produce(bad, masters, root)
    assert not (root / "results").exists()


def test_scope_checked_before_source_io(native_result, monkeypatch):
    """Reject invalid mode before any opener; metadata validation is not an authority substitute."""
    authority, masters, root = native_result
    authority["selection"]["scope"]["operating_mode"] = "DEV"

    def forbid(*args, **kwargs):
        raise AssertionError("source I/O before scope validation")

    monkeypatch.setattr(producer, "inspect_selection", forbid)
    with pytest.raises(storage.ResultInvalid, match="native_selection_scope"):
        producer.produce(authority, masters, root)


def test_changed_request_and_tool_revision_do_not_overwrite(native_result, monkeypatch):
    """Refuse changed collection selection or installed producer after commit, retain original exact bytes."""
    receipt, bundle = execute(native_result)
    authority, masters, root = native_result
    changed = copy.deepcopy(authority)
    changed["selection"]["collection_revision"] = "2"
    with pytest.raises(storage.ResultInvalid, match="replay"):
        producer.produce(changed, masters, root)
    monkeypatch.setattr(producer, "application_revision", lambda: "0" * 64)
    with pytest.raises(storage.ResultInvalid, match="replay"):
        execute(native_result)
    assert (
        storage.parse(
            storage.read_exact(
                receipt["result_ref"], root=root / "results", sha256=receipt["sha256"], byte_length=receipt["bytes"]
            )
        )
        == bundle
    )


def test_external_ceiling_fails_without_truncation(native_result, monkeypatch):
    """Exercise actual writer bound after real extraction; no partial result survives a byte-limit refusal."""
    monkeypatch.setattr(storage, "MAX_BUNDLE_BYTES", 128)
    with pytest.raises(storage.ResultInvalid, match="bounded representation"):
        execute(native_result)
    assert not (native_result[2] / "results").exists()


def test_native_profile_is_not_graph_window(native_result):
    """Keep the existing 4MiB graph/profile gate separate from 32MiB native storage."""
    from server.analysis.retained_graph_profile import adapt

    receipt, bundle = execute(native_result)
    with pytest.raises(storage.ResultInvalid):
        adapt(storage._json(bundle), profile=producer.PROFILE, sha256=receipt["sha256"], byte_length=receipt["bytes"])


@pytest.mark.parametrize("change", ["occurrence", "endpoint", "coverage", "family", "raw_time", "native_ref"])
def test_native_profile_rejects_corrupt_support(native_result, change):
    """Refuse reserialized semantic corruption even before byte-pin checking; actual result supplies the baseline."""
    _, bundle = execute(native_result)
    if change == "occurrence":
        bundle["entities"][0]["occurrence"]["start"] += 1
    elif change == "endpoint":
        bundle["facts"][0]["endpoints"]["subject"]["candidate_key"] = "invented"
    elif change == "coverage":
        bundle["coverage"]["outcomes"][0]["shown_codepoints"] -= 1
    elif change == "family":
        bundle.pop("rejections")
    elif change == "raw_time":
        bundle["events"][0]["source_support"]["raw_time"] = "invented time"
    elif change == "native_ref":
        next(iter(bundle["support"].values()))["observation"]["contributions"].pop()
    with pytest.raises(Exception):
        producer.validate_bundle(bundle)


def test_projection_budget_refuses_without_partial_result(native_result, monkeypatch):
    """Refuse the complete operation when actual projection input exceeds its bound; no clipping or persistence."""
    monkeypatch.setattr(producer, "MAX_TEXT", 8)
    with pytest.raises(storage.ResultInvalid, match="projection_byte_limit"):
        execute(native_result)
    assert not (native_result[2] / "results").exists()


def test_legacy_writer_bytes_match_pinned_prior_code(native_result, monkeypatch):
    """Run the exact pre-change legacy writer against the same payload; compare bytes and replay, not mirrored code."""
    import importlib.util

    path = os.environ.get("U01_LEGACY_RESULT_IO")
    if not path:
        pytest.skip("pinned prior writer required")
    spec = importlib.util.spec_from_file_location("u01_legacy_result_io", path)
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    pin = {"request_id": "legacy-operation", "extractor": "semantica"}
    data = {
        "request": {**pin, "operating_mode": "LIVE", "source": {"master_id": "unchanged"}, "unit_ids": ["opaque-unit"]},
        "classification": "ai_context",
        "page": {"text": "Unicode 🌲 unchanged"},
    }
    actual = []
    for label, writer in (("before", prior), ("after", storage)):
        root = native_result[2] / label
        monkeypatch.setenv("AI_CONTENT_ROOT", str(root))
        destination = root / "retained_extraction" / (writer._key(pin) + ".json")
        ref = writer._save(destination, pin, "retained_extraction", data)
        assert writer._save(destination, pin, "retained_extraction", data) == ref
        actual.append(destination.read_bytes())
    assert actual[0] == actual[1]
