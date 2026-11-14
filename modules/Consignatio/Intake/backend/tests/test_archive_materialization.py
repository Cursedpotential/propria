"""Verify actual ZIP member planning and retained native context envelopes, without I/O doubles."""

import io
import json
import zipfile
from datetime import UTC, datetime

import pytest

from casebible_index.investigation.archive_materialization import check_zip_directory, member_plan
from casebible_index.investigation.duckdb_context import context_record


def native_zip(names):
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, value in names:
            archive.writestr(name, value)
    raw.seek(0)
    return raw


def test_selected_export_keeps_every_member_in_order_without_creating_new_membership():
    raw = native_zip(
        [("folder/", b""), ("folder/conversations.json", b"[]"), ("chat.html", b"Original HTML")]
    )
    check_zip_directory(raw)
    with zipfile.ZipFile(raw) as archive:
        entries = member_plan(archive, "folder/conversations.json", 2)
    assert [(e.filename, e.is_dir(), e.file_size) for e in entries] == [
        ("folder/", True, 0),
        ("folder/conversations.json", False, 2),
        ("chat.html", False, 13),
    ]


@pytest.mark.parametrize(
    "bad", ["../escape", "/absolute", "folder/../escape", "drive\\member", "control\nname"]
)
def test_unsafe_member_fails_before_any_output_write(bad):
    raw = native_zip([("conversations.json", b"[]"), (bad, b"preserve in original")])
    with zipfile.ZipFile(raw) as archive, pytest.raises(ValueError):
        member_plan(archive, "conversations.json", 2)


def test_native_member_must_have_its_detected_size():
    with (
        zipfile.ZipFile(native_zip([("conversations.json", b"[]")])) as archive,
        pytest.raises(ValueError),
    ):
        member_plan(archive, "conversations.json", 9)


def test_native_role_and_epoch_zero_are_retained_without_inventing_message_time():
    def row(time):
        return {
            "native_fields": json.dumps(
                {
                    "record_kind": "message",
                    "body": "literal",
                    "source_role": "assistant",
                    "source_created_at": time,
                }
            ),
            "native_metadata": json.dumps({"source_row": {"parent": "missing", "unknown": True}}),
        }

    complete = {"template_sha256": "a" * 64}
    record = context_record(0, row(0), complete)
    assert record.role == "assistant" and record.occurred_at == datetime(1970, 1, 1, tzinfo=UTC)
    assert record.raw_time == "0"
    assert context_record(1, row(None), complete).occurred_at is None
    assert record.locator["native_metadata"]["source_row"]["unknown"] is True
