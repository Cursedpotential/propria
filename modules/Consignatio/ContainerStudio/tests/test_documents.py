"""Row <-> document mapping and tag naming (documents.py). Pure functions; the live read-back is the real proof.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (stage and processable cases 16:45)_
"""
from __future__ import annotations

import json

from propria_containerkit import documents as docs
from propria_containerkit.detectors.ai_chat import AiChatDetector
from propria_containerkit.models import Container
from propria_containerkit.reader import SourceReader
from propria_containerkit.storage import LocalStorage


def rid(table, key):
    return f"{table}:{key}"


def as_doc(fields, table, key):
    """What the database hands back: the fields plus the record ID."""
    return {"id": rid(table, key), **json.loads(json.dumps(fields))}


def test_package_round_trip_keeps_the_row_and_lifts_members(tmp_path):
    export = [{"title": "T", "id": "c1", "mapping": {"a": {"message": {"author": {"role": "user"}}}}, "create_time": 1}]
    (tmp_path / "conversations.json").write_text(json.dumps(export))
    container = Container(id="ctr_x", provider="ai_chat", account_id=None, export_key="x", confidence="probable",
                          members=["conversations.json"])
    packages, _ = AiChatDetector().detect(container, SourceReader(LocalStorage(tmp_path)))
    package = packages[0]
    payload = package.as_dict()
    row = {"unit_id": package.id, "container_id": "ctr_x", "group_key": package.group_key, "kind": package.kind,
           "representation": package.representation, "confidence": package.confidence, "selection": "pending",
           "member_count": 1, "message_count": 0, "indexed_at": "2026-11-11T00:00:00+00:00", "payload": payload}
    doc = docs.package_document(row, rid)
    assert doc["container"] == "container:ctr_x" and "members" not in doc["payload"]
    assert doc["members"][0]["record_pointer"] == "json:/[0]"
    back = docs.row_from_package(as_doc(doc, "package", package.id))
    assert {k: v for k, v in back.items() if k not in ("processing", "stage")} == json.loads(json.dumps(row))
    assert doc["stage"] == back["stage"] == "candidate"  # a detector's package is a candidate (owner, 2026-11-11)
    assert back["processing"] == {"extract_scope": None, "brain_processed_at": None, "brain_document_ids": []}
    assert payload["identity"]["context_only"] is True
    assert docs.package_tags(row) == ["ai-chat", "chatgpt", "context"]


def test_processing_fields_are_never_detector_fields():
    assert not set(docs.PROCESSING_FIELDS) & set(docs.PACKAGE_FIELDS)
    assert "brain_processed_at" not in docs.package_document(
        {"unit_id": "p", "container_id": "c", "payload": {"kind": "x"}, "processing": {"brain_processed_at": "t"}},
        rid)


def test_container_round_trip_and_tags():
    row = {"unit_id": "ctr_a", "container_id": "ctr_a", "provider": "ai_chat", "export_key": "k", "account_id": None,
           "confidence": "probable", "member_count": 1, "source_label": "manual_scan", "indexed_at": "t",
           "payload": {"metadata": {"ai_chat_platforms": ["chatgpt", "gemini"], "source_identity": "vault:x"}}}
    doc = docs.container_document(row)
    assert doc["label"] == "k" and doc["where_it_is"]["prefix"] == "vault/propria-containers/ctr_a/"
    assert doc["where_it_is"]["found_at"] == "vault:x" and "account_id" not in doc
    back = docs.row_from_container(as_doc({**doc, "packages": []}, "container", "ctr_a"))
    assert {k: v for k, v in back.items() if k not in ("label", "stage")} == {k: v for k, v in row.items()
                                                                              if v is not None}
    assert doc["stage"] == "candidate"
    assert docs.container_tags(row) == ["ai-chat", "context", "chatgpt", "gemini"]
    assert docs.container_tags({"unit_id": "w", "record_kind": "working", "payload": {}}) == []
    assert docs.slug("google_takeout") == "google-takeout"
    assert docs.record_key("tag:`ai-chat`") == "ai-chat"


def test_stage_candidate_unless_matt_created_or_adopted():
    """Detector output is a candidate; only a container Matt created and a package he adopted are 'created'."""
    detector = {"unit_id": "ctr_d", "provider": "ai_chat", "export_key": "k", "payload": {}}
    created = {"unit_id": "ctr_w", "record_kind": "working", "label": "Mine", "payload": {}}
    assert docs.container_document(detector)["stage"] == "candidate"
    assert docs.container_document(created)["stage"] == "created"
    found = {"unit_id": "pkg_a", "container_id": "ctr_d", "payload": {"kind": "ai_conversation"}}
    adopted = {**found, "owner_container_id": "ctr_w", "accepted_revision_id": "rev_1", "package_revision": 1}
    assert docs.package_document(found, rid)["stage"] == "candidate"
    assert docs.package_document(adopted, rid)["stage"] == "created"
    assert "stage" in docs.CONTAINER_FIELDS and "stage" in docs.PACKAGE_FIELDS  # every SET write carries it
    assert "stage" not in docs.cs_row({"unit_id": "x", "stage": "candidate"})  # cs_* rows stay as they were


def test_processable_needs_created_container_and_adoption():
    """Owner, 2026-11-11 16:36: the container has to be created and the package has to be adopted."""
    base = {"id": "package:p", "container": "container:ctr_d", "stage": "created", "owner": "container:ctr_w",
            "owner_stage": "created", "accepted_revision_id": "rev_1"}
    assert docs.package_summary(base)["processable"] is True
    assert docs.package_summary(base)["adopted"] is True
    for change in ({"stage": "candidate"}, {"owner": None}, {"owner_stage": "candidate"},
                   {"accepted_revision_id": None}):
        assert docs.package_summary({**base, **change})["processable"] is False
    assert docs.package_summary({"id": "package:q", "container": "container:ctr_d"})["stage"] == "candidate"
