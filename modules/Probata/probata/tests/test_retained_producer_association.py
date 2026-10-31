"""Exercise actual retained producer bytes while exposing missing document authority.

Inputs: retained synthetic portable master and explicit VPS fixture root. Outputs:
writer/opener/replay assertions. Effects: retained local files only, no DB/model.
These checks do not substitute portable unit identity for registered document units.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from tests.test_portable_master_reopen import fixture, save
from server.analysis import retained_extraction as producer
from server.analysis import retained_result_io as result_io
from server.analysis.portable_master.reopen import MasterInvalid, digest
from server.analysis.retained_extraction_contracts import RetainedPageRequest, RetainedSourceRef
from server.analysis.retained_graph_profile import adapt
from server.tools.extractors.entity_events import semantica_extractor


@pytest.fixture
def actual_producer(monkeypatch):
    """Create a real synthetic portable selection; output refs/root, effects additive file writes."""
    configured = os.environ.get("U01_RESULT_TEST_ROOT")
    if not configured:
        pytest.skip("explicit retained VPS test root required")
    root = Path(configured) / ("producer-association-" + uuid4().hex)
    closure = root / "masters" / "conversation-1"
    manifest, records, _ = fixture(closure)
    records["units"][0]["content"][0]["text"] = "Alice Smith met Bob Jones. SYNTHETIC-PRIVATE-PRODUCER-BODY"
    save(closure, manifest, records)
    pin = digest((closure / "manifest.json").read_bytes())
    request = RetainedPageRequest(
        "producer-association",
        RetainedSourceRef(
            "conversation-1", manifest["master_id"], manifest["generation"], pin["value"], pin["byte_length"]
        ),
        "semantica",
        ["unit:0", "unit:2"],
        "LIVE",
    )
    monkeypatch.setenv("AI_MASTER_ROOT", str(root / "masters"))
    monkeypatch.setenv("AI_CONTENT_ROOT", str(root / "results"))
    return request, root / "results"


def open_receipt(receipt, root):
    """Use the real bounded opener; inputs actual receipt/root, output exact stored bytes, file read only."""
    return result_io.read_exact(
        receipt["result_ref"], root=root, sha256=receipt["result_sha256"], byte_length=receipt["result_bytes"]
    )


def test_actual_producer_receipt_opens_exact_bytes_without_document_authority(actual_producer):
    """Prove actual bytes and domain boundaries; inputs fixture, outputs assertions, retained writer I/O."""
    request, root = actual_producer
    receipt = producer.run_retained_page(request)
    assert receipt["status"] in {"success", "partial"}
    raw = open_receipt(receipt, root)
    bundle = result_io.parse(raw)
    assert hashlib.sha256(raw).hexdigest() == receipt["result_sha256"]
    assert result_io._json(bundle) == raw
    assert bundle["request"]["source"] == receipt["source"]
    assert bundle["request"]["unit_ids"] == request.unit_ids
    assert "SYNTHETIC-PRIVATE-PRODUCER-BODY" not in json.dumps(receipt)
    assert bundle["support"] and bundle["outcomes"]
    missing = {
        "actor_subject_uid",
        "source_version_id",
        "registration_receipt_ref",
        "source_workflow_id",
        "collection_id",
        "collection_revision",
        "unit_revision",
    }
    assert missing.isdisjoint(receipt)
    assert missing.isdisjoint(bundle["request"])
    assert missing.isdisjoint(bundle["request"]["source"])
    assert receipt["source"]["generation"] == request.source.generation
    # Integer portable master generation is preserved; it is not a document GenerationRef.
    assert type(receipt["source"]["generation"]) is int


def test_actual_committed_result_survives_injected_acknowledgement_loss(actual_producer, monkeypatch):
    """Inject failure after actual persistence and recover without re-extraction; retained file I/O only."""
    request, root = actual_producer
    original = producer._summary
    saved = {}

    def lose_ack(ref, bundle):
        """Capture the actual committed receipt then lose its return; inputs persisted bundle, output error."""
        saved.update(original(ref, bundle))
        raise ConnectionError("synthetic acknowledgement loss after actual retained write")

    monkeypatch.setattr(producer, "_summary", lose_ack)
    with pytest.raises(ConnectionError, match="acknowledgement loss"):
        producer.run_retained_page(request)
    raw = open_receipt(saved, root)
    monkeypatch.setattr(producer, "_summary", original)

    def forbid_recompute(*args, **kwargs):
        """Fail if recovery recomputes an already stored operation; no I/O."""
        raise AssertionError("committed operation must reopen")

    monkeypatch.setattr(semantica_extractor, "extract_page", forbid_recompute)
    recovered = producer.run_retained_page(request)
    assert recovered == saved
    assert open_receipt(recovered, root) == raw


def test_actual_result_rejects_changed_selection_and_wrong_byte_pin(actual_producer):
    """Reject substituted source selection and derived digest; retained producer/open reads only."""
    request, root = actual_producer
    receipt = producer.run_retained_page(request)
    with pytest.raises(MasterInvalid, match="different pins"):
        producer.run_retained_page(replace(request, unit_ids=["unit:0"]))
    with pytest.raises(result_io.ResultInvalid):
        result_io.read_exact(receipt["result_ref"], root=root, sha256="0" * 64, byte_length=receipt["result_bytes"])
    assert producer.run_retained_page(request) == receipt


def test_actual_portable_page_cannot_claim_retained_window_graph_profile(actual_producer):
    """Refuse profile relabeling of the real producer envelope; no graph/store effect."""
    request, root = actual_producer
    receipt = producer.run_retained_page(request)
    raw = open_receipt(receipt, root)
    for profile in (producer.VERSION, "retained-window/v2"):
        with pytest.raises(result_io.ResultInvalid):
            adapt(raw, profile=profile, sha256=receipt["result_sha256"], byte_length=len(raw))
