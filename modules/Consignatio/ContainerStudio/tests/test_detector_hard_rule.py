"""HARD RULE (Matt, 2026-11-16 00:22; docs/OWNER-RULES.md): detectors only detect, packages stay whole.

One test per detector: one export (or one SMS backup file) yields exactly one package holding every file whole, and
no record-level field is stored. Each test serializes the whole report (packages, members, identity, stats,
container metadata, findings) and checks that text and names that live only INSIDE the fixture's records never
appear. Real files under pytest's tmp_path; nothing else is touched.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5)_
"""
from __future__ import annotations

import json
import zipfile

import pytest

from propria_containerkit.catalog import CatalogQuery, MemoryIndex
from propria_containerkit.engine import discover, discover_from_catalog
from propria_containerkit.models import InventoryRow
from propria_containerkit.storage import LocalStorage

#: Keys that only a record parse could fill; none may appear anywhere in a package any more.
RECORD_KEYS = ("counterparts", "message_count", "record_count", "participants", "contact_names",
               "counterpart_phones", "archive_members", "first_occurred_at", "last_occurred_at")


def _dump(report) -> str:
    return json.dumps(report.as_dict(), default=str)


def _assert_whole(report, provider):
    """One container of ``provider``, one package, every container file a member, no pointer inside any file."""
    (container,) = [c for c in report.containers if c.provider == provider]
    packages = [p for p in report.packages if p.container_id == container.id]
    assert len(packages) == 1, [p.group_key for p in packages]
    (package,) = packages
    assert sorted(m.path for m in package.members) == sorted(container.members)
    assert all(m.record_pointer is None for m in package.members)
    for key in RECORD_KEYS:
        assert f'"{key}"' not in json.dumps(package.as_dict(), default=str), key
    assert package.identity["fingerprint"]["files"] == len(container.members)
    return package


def test_facebook_one_export_one_package_no_records(facebook_files):
    (facebook_files / "your_facebook_activity" / "messages" / "inbox" / "alice_thread_123" / "message_1.json").write_text(
        json.dumps({"title": "Zebracanary Title", "participants": [{"name": "Quillon Participant"}],
                    "messages": [{"sender_name": "Quillon Participant", "content": "secret body text"}]}))
    report = discover(LocalStorage(facebook_files), provider="facebook")
    _assert_whole(report, "facebook")
    dump = _dump(report)
    for canary in ("Zebracanary", "Quillon", "secret body text"):
        assert canary not in dump, canary


def test_snapchat_one_export_one_package_no_records(snapchat_files):
    report = discover(LocalStorage(snapchat_files), provider="snapchat")
    package = _assert_whole(report, "snapchat")
    dump = _dump(report)
    # alice/bob live only inside chat_history.json, friends.json and subpage file names; "Alice" and "Person A" only
    # inside JSON records. The account username is the one allowed export identity.
    for canary in ('"alice"', '"bob"', "Person A", "hello", '"hi"', "Display Name"):
        assert canary not in dump, canary
    # The missing subpage (subpage_bob.html) is reported as a count; its username-bearing name is not stored.
    assert "subpage_bob" not in dump
    assert package.identity["account_id"] == "account_one"


def test_takeout_one_export_one_package_no_pointers(tmp_path):
    d = tmp_path / "takeout"
    d.mkdir()
    with zipfile.ZipFile(d / "takeout-20250101T000000Z-1-001.zip", "w") as z:
        z.writestr("archive_browser.html", '<a href="Takeout/Drive/a.txt">Drive</a><a href="Takeout/Mail/b.mbox">Mail</a>')
        z.writestr("Takeout/Drive/a.txt", "drive payload canary")
    with zipfile.ZipFile(d / "takeout-20250101T000000Z-1-002.zip", "w") as z:
        z.writestr("Takeout/Mail/b.mbox", "From: mail canary")
        z.writestr("Takeout/Photos/c.jpg", b"jpg")
    report = discover(LocalStorage(d), provider="google_takeout")
    package = _assert_whole(report, "google_takeout")
    assert package.identity["products"] == ["Drive", "Mail", "Photos"]
    assert "zip:/" not in _dump(report) and "canary" not in _dump(report)


def test_phone_one_set_one_package_transcript_never_read(phone_files):
    (phone_files / "+19062044529.txt").write_text("Conversation\nTranscriptcanary words\n[Attachment(s): X.PNG]")
    report = discover(LocalStorage(phone_files), provider="phone")
    _assert_whole(report, "phone")
    assert "Transcriptcanary" not in _dump(report) and "X.PNG" not in _dump(report)


def test_sms_backup_one_file_one_package_header_only(tmp_path):
    root = tmp_path / "sms"
    root.mkdir()
    body = "".join(f'<sms address="+1313555{n:04d}" contact_name="Person {n}" date="17000000{n:05d}" type="1" '
                   f'body="message {n} smscanary"/>' for n in range(300))
    (root / "sms-20250218025955.xml").write_text(f'<smses count="300" backup_set="abc" backup_date="1">{body}</smses>')
    report = discover(LocalStorage(root))
    package = _assert_whole(report, "sms_backup")
    assert package.group_key == "sms-20250218025955.xml"
    dump = _dump(report)
    for canary in ("smscanary", "Person 1", "3135550001", '"count"'):
        assert canary not in dump, canary


def test_sms_detector_reads_only_the_first_bytes(tmp_path):
    """A broken record far past the header changes nothing: the body is never parsed."""
    root = tmp_path / "sms"
    root.mkdir()
    (root / "sms-20250101000000.xml").write_bytes(b'<smses backup_set="x">' + b"<sms " * 10 + b" " * 100_000
                                                  + b"<<< not xml at all &&& </smses>")
    report = discover(LocalStorage(root))
    assert len(report.packages) == 1
    assert not any(u["code"].startswith("sms_backup_") for u in report.unresolved if u["code"] != "sms_backup_unreadable")


def test_ai_chat_export_stays_one_whole_file(tmp_path):
    root = tmp_path / "chats"
    root.mkdir()
    convs = [{"title": f"Chat {n}", "mapping": {"a": {"message": {"author": {"role": "user"},
              "content": {"parts": [f"aichatcanary {n}"]}}}}, "create_time": 1.0} for n in range(5)]
    (root / "conversations.json").write_text(json.dumps(convs))
    report = discover(LocalStorage(root), provider="ai_chat")
    (package,) = report.packages
    assert [m.path for m in package.members] == ["conversations.json"]
    assert all(m.record_pointer is None for m in package.members)
    assert "aichatcanary" not in _dump(report)


@pytest.mark.parametrize("provider,paths,expected", [
    ("facebook", ["messages/inbox/a_1/message_1.json", "messages/inbox/a_1/message_1.html",
                  "messages/inbox/b_2/photos/x.jpg"], 1),
    ("snapchat", ["json/chat_history.json", "html/chat_history.html", "html/snap_history.html"], 1),
    ("phone", ["+12345678901.zip", "+12345678901.txt", "+12345678901.pdf"], 1),
])
def test_catalog_only_discovery_one_package_per_export(provider, paths, expected):
    rows = [InventoryRow(uri="s3://bucket/" + p, path=p, size=1) for p in paths]
    report = discover_from_catalog(MemoryIndex(rows), CatalogQuery(), provider=provider)
    assert len(report.packages) == expected
    assert sorted(m.path for m in report.packages[0].members) == sorted(paths)


def test_catalog_only_sms_one_package_per_backup_file():
    paths = ["sms-20250101000000.xml", "sms-20250101000000.xml.derived/manifest.json", "calls-20250101000000.xml"]
    rows = [InventoryRow(uri="s3://bucket/" + p, path=p, size=1) for p in paths]
    report = discover_from_catalog(MemoryIndex(rows), CatalogQuery(), provider="sms_backup")
    by_key = {p.group_key: sorted(m.path for m in p.members) for p in report.packages}
    assert by_key == {"sms-20250101000000.xml": paths[:2], "calls-20250101000000.xml": [paths[2]]}
