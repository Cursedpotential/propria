"""Exact AI package selection keeps original pins and every retained native row."""

import io
import json
from types import SimpleNamespace

import pytest
from casebible_index.investigation.container_models import configured_roots
from casebible_index.investigation.duckdb_context import (
    context_record,
    conversation_index,
    digest_spool,
    iter_rows,
    select_conversation,
)
from casebible_index.investigation.package_process import member_source_ref
from temporalio.exceptions import ApplicationError

ROOTS = configured_roots('[{"id":"vault","label":"Originals","url":"b2://salem-data/transcript/"}]')


def source(pointer=None, kind="ai_conversation"):
    """Represent the trusted selector metadata without network or database fixtures."""
    return SimpleNamespace(source_kind=kind, metadata={"record_pointer": pointer})


def line(index, fields, **native):
    """Build one retained ELT row with complete opaque native values."""
    row = {
        "native_metadata": json.dumps({"conversation_index": index, **native}),
        "native_fields": json.dumps(fields),
        "source_locator": "b2://salem-data/transcript/export/conversations.json",
    }
    return json.dumps({"record": row}).encode() + b"\n"


def test_accept_pin_uses_original_uri_not_export_relative_display_path():
    row = {
        "root": "container-studio",
        "path": "conversations.json",
        "source_ref": "b2://salem-data/transcript/export/conversations.json",
    }
    assert member_source_ref(row, ROOTS) == row["source_ref"]
    assert member_source_ref({"root": "vault", "path": "export/chat.json"}, ROOTS) == (
        "b2://salem-data/transcript/export/chat.json"
    )


@pytest.mark.parametrize(
    "ref",
    [
        "b2://other/transcript/a.json",
        "b2://salem-data/transcript-other/a.json",
        "b2://salem-data/transcript/../a.json",
        "b2://salem-data/transcript/%2e%2e/a.json",
        "b2://salem-data/transcript//a.json",
        "b2://salem-data/transcript/a.json#json:/[0]",
        "b2://salem-data/transcript/a.json?versionId=other",
        "https://salem-data/transcript/a.json",
        "b2://user@salem-data/transcript/a.json",
        "b2://salem-data/transcript/a\\b.json",
        "b2://salem-data/transcript/",
        42,
    ],
)
def test_pinned_uri_cannot_escape_configured_original_roots(ref):
    with pytest.raises(ApplicationError) as caught:
        member_source_ref({"root": "container-studio", "source_ref": ref}, ROOTS)
    assert caught.value.non_retryable


def test_unknown_legacy_root_does_not_fall_back_to_a_guessed_bucket():
    with pytest.raises(ApplicationError):
        member_source_ref({"root": "container-studio", "path": "chat.json"}, ROOTS)


@pytest.mark.parametrize("template", ["chatgpt_json_array", "claude_ai_export_json"])
def test_exact_catalog_selector_is_zero_based(template):
    assert conversation_index(source("json:/[0]"), template) == 0
    assert conversation_index(source("json:/[23]"), template) == 23
    assert conversation_index(source(), template) is None
    assert conversation_index(source(""), template) is None


@pytest.mark.parametrize(
    "pointer",
    [
        "json:/[-1]",
        "json:/[01]",
        "json:/[1]/mapping",
        "json:/[1] ",
        "zip:/conversations.json#json:/[1]",
        "json:/[*]",
        True,
        1,
        [],
        {},
    ],
)
def test_unsupported_pointer_fails_closed(pointer):
    with pytest.raises(ApplicationError) as caught:
        conversation_index(source(pointer), "chatgpt_json_array")
    assert caught.value.non_retryable


@pytest.mark.parametrize(
    "template,kind",
    [
        ("chatgpt_json_array_legacy", "ai_conversation"),
        ("json", "ai_conversation"),
        ("chatgpt_json_array", "document"),
    ],
)
def test_selector_requires_complete_native_ai_template(template, kind):
    with pytest.raises(ApplicationError):
        conversation_index(source("json:/[0]", kind), template)


def test_selection_keeps_envelope_all_branches_tools_empty_and_attachment_metadata():
    first = line(0, {"record_kind": "conversation", "id": "other"})
    selected = [
        line(1, {"record_kind": "conversation", "id": "selected", "unknown": {"keep": 1}}),
        line(1, {"record_kind": "mapping_node", "message": None}, mapping_key="root"),
        line(
            1,
            {"record_kind": "mapping_node", "message": {"role": "user", "text": ""}},
            mapping_key="empty",
        ),
        line(
            1,
            {"record_kind": "mapping_node", "children": ["a", "b"]},
            mapping_key="branch",
        ),
        line(
            1,
            {
                "record_kind": "mapping_node",
                "role": "tool",
                "attachments": [{"id": "missing-file"}],
            },
            mapping_key="tool",
        ),
        line(
            1,
            {"record_kind": "mapping_node", "parent": "absent", "timestamp": 123.45},
            mapping_key="orphan",
        ),
    ]
    last = line(2, {"record_kind": "conversation", "id": "last"})
    original = io.BytesIO(first + b"".join(selected) + last)
    output = io.BytesIO()
    assert select_conversation(original, output, 1) == len(selected)
    assert output.getvalue() == b"".join(selected)
    assert original.getvalue() == first + b"".join(selected) + last
    complete = {"template_sha256": "retained-template-hash"}
    digest, count = digest_spool(output, complete)
    assert count == len(selected) and len(digest) == 64
    rows = [row for row, _ in iter_rows(output)]
    for ordinal, row in enumerate(rows):
        record = context_record(ordinal, row, complete)
        assert record.native["elt_row"] == row
        assert record.locator["native_metadata"]["conversation_index"] == 1


def test_empty_conversation_envelope_is_a_valid_selection():
    rows = io.BytesIO(line(0, {"record_kind": "conversation", "mapping": {}}))
    selected = io.BytesIO()
    assert select_conversation(rows, selected, 0) == 1
    assert selected.getvalue() == rows.getvalue()


@pytest.mark.parametrize(
    "metadata",
    [
        {},
        {"conversation_index": "1"},
        {"conversation_index": True},
        {"conversation_index": -1},
        None,
    ],
)
def test_missing_or_malformed_native_index_fails_before_publication(metadata):
    rows = io.BytesIO(
        json.dumps({"record": {"native_metadata": json.dumps(metadata)}}).encode() + b"\n"
    )
    with pytest.raises(ApplicationError) as caught:
        select_conversation(rows, io.BytesIO(), 0)
    assert caught.value.non_retryable


def test_absent_conversation_does_not_fall_back_to_the_entire_export():
    with pytest.raises(ApplicationError):
        select_conversation(io.BytesIO(line(0, {"id": "zero"})), io.BytesIO(), 1)


# The two Accept round-trip tests that stood here seeded their catalog rows through the legacy
# Container Studio Accept (container_accept.accept_container_rows), which is removed: its move
# deleted the source versions. They are removed with it (Claude Code · Fable 5.2 · 2026-11-19).
