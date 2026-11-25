"""The package tree carries each whole member's role and B2 address (SBV preview of SMS backups, 2026-11-25).

Byline: Claude Code · Opus 5.5 · 2026-11-25. Matt 00:04: "yea use sbv".
"""
from propria_containerkit.preview import unit_tree


def test_whole_member_carries_role_and_source_ref():
    unit = {"payload": {"members": [
        {"path": "calls-20251122002301.xml", "role": "sms_backup_xml", "metadata": {"size": 130149},
         "uri": "b2://salem-data/archive/vault/v1/calls-20251122002301.xml"},
    ]}}
    [row] = unit_tree(unit, {}, {})["entries"]
    assert row["role"] == "sms_backup_xml"
    assert row["source_ref"] == "b2://salem-data/archive/vault/v1/calls-20251122002301.xml"
    assert row["size"] == 130149


def test_member_without_role_or_b2_uri_adds_nothing():
    unit = {"payload": {"members": [{"path": "notes.txt", "metadata": {"size": 3}, "uri": "file:///tmp/notes.txt"}]}}
    [row] = unit_tree(unit, {}, {})["entries"]
    assert "role" not in row and "source_ref" not in row
