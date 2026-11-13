"""Row <-> document mapping, candidate shapes and tag naming (documents.py). Pure functions.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (created/adopted only; candidates never written, 22:56); export
> member first, 2026-11-13_
"""

from __future__ import annotations

import json

import pytest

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


def detector_row(tmp_path):
    export = [
        {
            "title": "T",
            "id": "c1",
            "mapping": {"a": {"message": {"author": {"role": "user"}}}},
            "create_time": 1,
        }
    ]
    (tmp_path / "conversations.json").write_text(json.dumps(export))
    container = Container(
        id="ctr_x",
        provider="ai_chat",
        account_id=None,
        export_key="x",
        confidence="probable",
        members=["conversations.json"],
    )
    packages, _ = AiChatDetector().detect(container, SourceReader(LocalStorage(tmp_path)))
    package = packages[0]
    return package, {
        "unit_id": package.id,
        "container_id": "ctr_x",
        "group_key": package.group_key,
        "kind": package.kind,
        "representation": package.representation,
        "confidence": package.confidence,
        "selection": "pending",
        "member_count": 1,
        "message_count": 0,
        "indexed_at": "2026-11-11T00:00:00+00:00",
        "payload": package.as_dict(),
    }


def test_a_candidate_package_is_never_built_as_a_package(tmp_path):
    _, row = detector_row(tmp_path)
    with pytest.raises(docs.NotCreated):
        docs.package_document(row, rid)
    with pytest.raises(docs.NotCreated):  # owner without a committed adoption is not enough
        docs.package_document(row | {"owner_container_id": "ctr_w"}, rid)


def test_adopted_package_round_trip_links_matts_container_and_keeps_where_it_was_found(tmp_path):
    package, row = detector_row(tmp_path)
    adopted = row | {
        "owner_container_id": "ctr_w",
        "accepted_revision_id": "rev_1",
        "package_revision": 1,
    }
    doc = docs.package_document(adopted, rid)
    assert (
        doc["container"] == doc["owner"] == "container:ctr_w"
        and doc["candidate_container_id"] == "ctr_x"
    )
    assert doc["stage"] == "created" and "members" not in doc["payload"]
    # One shared export is one package: the export file, then one member per conversation (owner, 2026-11-13).
    assert [m["record_pointer"] for m in doc["members"]] == [None, "json:/[0]"]
    back = docs.row_from_package(as_doc(doc, "package", package.id))
    assert back["container_id"] == "ctr_x" and back["owner_container_id"] == "ctr_w"
    assert {
        k: v
        for k, v in back.items()
        if k not in ("processing", "owner_container_id", "accepted_revision_id", "package_revision")
    } == json.loads(json.dumps(row))
    assert back["processing"] == {
        "extract_scope": None,
        "brain_processed_at": None,
        "brain_document_ids": [],
    }
    assert docs.package_tags(row) == ["ai-chat", "chatgpt", "context"]
    assert {"approved_by", "proposal_id", "candidate_container_id"} <= set(docs.PACKAGE_FIELDS)


def test_processing_fields_are_never_detector_fields():
    assert not set(docs.PROCESSING_FIELDS) & set(docs.PACKAGE_FIELDS)
    assert "brain_processed_at" not in docs.package_document(
        {
            "unit_id": "p",
            "container_id": "c",
            "owner_container_id": "w",
            "accepted_revision_id": "r",
            "payload": {"kind": "x"},
            "processing": {"brain_processed_at": "t"},
        },
        rid,
    )


def test_only_a_container_matt_created_is_built_as_a_container():
    detector = {
        "unit_id": "ctr_a",
        "container_id": "ctr_a",
        "provider": "ai_chat",
        "export_key": "k",
        "payload": {
            "metadata": {"ai_chat_platforms": ["chatgpt", "gemini"], "source_identity": "vault:x"}
        },
    }
    with pytest.raises(docs.NotCreated):
        docs.container_document(detector)
    created = {
        "unit_id": "ctr_w",
        "container_id": "ctr_w",
        "record_kind": "working",
        "label": "Mine",
        "membership_revision": 1,
        "payload": {},
    }
    doc = docs.container_document(created)
    assert doc["label"] == "Mine" and doc["stage"] == "created"
    assert doc["where_it_is"]["prefix"] == "vault/propria-containers/ctr_w/"
    back = docs.row_from_container(as_doc({**doc, "packages": []}, "container", "ctr_w"))
    assert back["record_kind"] == "working" and back["unit_id"] == "ctr_w"
    assert docs.container_tags(detector) == ["ai-chat", "context", "chatgpt", "gemini"]
    assert docs.container_tags(created) == []
    assert docs.slug("google_takeout") == "google-takeout"
    assert docs.record_key("tag:`ai-chat`") == "ai-chat"


def test_processable_needs_matts_container_and_his_adoption():
    """Owner, 2026-11-11 16:36: the container has to be created and the package has to be adopted."""
    base = {
        "id": "package:p",
        "container": "container:ctr_w",
        "owner": "container:ctr_w",
        "owner_kind": "working",
        "accepted_revision_id": "rev_1",
        "candidate_container_id": "ctr_d",
    }
    summary = docs.package_summary(base)
    assert (
        summary["processable"] is summary["adopted"] is True
        and summary["candidate_container_id"] == "ctr_d"
    )
    for change in (
        {"owner": None},
        {"owner_kind": None},
        {"accepted_revision_id": None},
        {"owner": "container:ctr_other"},
    ):
        assert docs.package_summary({**base, **change})["processable"] is False
    assert "stage" not in summary
    assert docs.PROCESSABLE == docs.ADOPTED and "record_kind = 'working'" in docs.ADOPTED


def test_candidate_shapes_are_named_candidates():
    container = docs.candidate_container_summary(
        {
            "unit_id": "ctr_d",
            "provider": "ai_chat",
            "member_count": 2,
            "metadata": {"source_identity": "vault:v1/x", "ai_chat_platforms": ["chatgpt"]},
            "candidate_package_count": 3,
        }
    )
    assert container["candidate_container_id"] == "ctr_d" and container["found_at"] == "vault:v1/x"
    assert container["candidate_package_count"] == 3 and "container_id" not in container
    assert container["tags"] == ["ai-chat", "context", "chatgpt"]
    package = docs.candidate_package_summary(
        {
            "unit_id": "pkg_a",
            "container_id": "ctr_d",
            "kind": None,
            "payload_kind": "ai_conversation",
            "members_total": 1,
            "identity": {"platform": "claude", "context_only": True},
            "first_members": [{"uri": "b2://x", "record_pointer": "json:/[0]"}],
            "owner_container_id": "ctr_w",
        }
    )
    assert (
        package["candidate_package_id"] == "pkg_a" and package["candidate_container_id"] == "ctr_d"
    )
    assert package["kind"] == "ai_conversation" and package["adopted_into"] == "ctr_w"
    assert package["tags"] == ["ai-chat", "claude", "context"] and "package_id" not in package
