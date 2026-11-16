"""HARD RULES (Matt, 2026-11-16 02:05; docs/OWNER-RULES.md): never split a file; dependent files stay with their file.

Each detector's candidate packages are checked as a partition of its candidate container: every file is a whole
member of exactly one package (or is named in a finding), no member points inside a file, and dependents sit with the
file they depend on. Each test also serializes the whole report and checks that text and names that live only INSIDE
the fixture's records never appear (detectors read names and headers only). Real files under pytest's tmp_path;
nothing else is touched.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (S5: record canaries; S5b: the two hard rules as a partition check)_
"""
from __future__ import annotations

import json
import zipfile

import pytest

from propria_containerkit.catalog import CatalogQuery, MemoryIndex
from propria_containerkit.engine import discover, discover_from_catalog
from propria_containerkit.models import InventoryRow
from propria_containerkit.storage import LocalStorage

#: Keys that only a record parse could fill; none may appear anywhere in a package.
RECORD_KEYS = ("counterparts", "message_count", "record_count", "participants", "contact_names",
               "counterpart_phones", "archive_members", "first_occurred_at", "last_occurred_at")


def _dump(report) -> str:
    return json.dumps(report.as_dict(), default=str)


def _partition(report, provider, *, left_out=()):
    """Rule 1 and the partition: every container file is a whole member of exactly one package (or in ``left_out``)."""
    (container,) = [c for c in report.containers if c.provider == provider]
    packages = [p for p in report.packages if p.container_id == container.id]
    seen = [m.path for p in packages for m in p.members]
    assert len(seen) == len(set(seen)), "a file sits in two packages"
    assert sorted(seen + list(left_out)) == sorted(container.members)
    assert all(m.record_pointer is None for p in packages for m in p.members), "a member points inside a file"
    for p in packages:
        for key in RECORD_KEYS:
            assert f'"{key}"' not in json.dumps(p.as_dict(), default=str), key
        assert p.identity["fingerprint"]["files"] == len(p.members)
    return {p.group_key: sorted(m.path for m in p.members) for p in packages}


def test_facebook_thread_folder_with_its_media_is_one_package(facebook_files):
    (facebook_files / "your_facebook_activity" / "messages" / "inbox" / "alice_thread_123" / "message_1.json").write_text(
        json.dumps({"title": "Zebracanary Title", "participants": [{"name": "Quillon Participant"}],
                    "messages": [{"sender_name": "Quillon Participant", "content": "secret body text"}]}))
    posts = facebook_files / "your_facebook_activity" / "posts"
    (posts / "media" / "album").mkdir(parents=True)
    (posts / "your_posts_1.json").write_text("{}")
    (posts / "media" / "album" / "p.jpg").write_bytes(b"p")
    (facebook_files / "start_here.html").write_text("<html></html>")
    report = discover(LocalStorage(facebook_files), provider="facebook")
    by_key = _partition(report, "facebook")
    thread = by_key["alice_thread_123"]
    # Rule 2: the JSON, the HTML and every media folder of the thread stay together.
    assert len([p for p in thread if p.endswith(".json")]) == 9 and len([p for p in thread if p.endswith(".html")]) == 5
    assert {p.split("/")[-2] for p in thread if p.endswith("media.bin")} == {"photos", "videos", "audio", "gifs", "files"}
    assert by_key["orphan_456"] == ["your_facebook_activity/messages/archived_threads/orphan_456/gifs/orphan.gif"]
    # An activity folder keeps its media subfolder; a wrapper holding only folders is looked through.
    assert by_key["your_facebook_activity/posts"] == ["your_facebook_activity/posts/media/album/p.jpg",
                                                      "your_facebook_activity/posts/your_posts_1.json"]
    assert by_key["start_here.html"] == ["start_here.html"]
    assert any(x["code"] == "media_only_fragment" and x["thread_folder"] == "orphan_456" for x in report.unresolved)
    dump = _dump(report)
    for canary in ("Zebracanary", "Quillon", "secret body text"):
        assert canary not in dump, canary


def test_facebook_zip_export_stays_one_package(tmp_path):
    d = tmp_path / "fb"
    d.mkdir()
    with zipfile.ZipFile(d / "facebook-someone-2025.zip", "w") as z:
        z.writestr("messages/inbox/a_1/message_1.json", "{}")
        z.writestr("messages/inbox/b_2/message_1.json", "{}")
    report = discover(LocalStorage(d), provider="facebook")
    assert _partition(report, "facebook") == {"facebook-someone-2025.zip": ["facebook-someone-2025.zip"]}


def test_snapchat_files_and_folders_with_their_dependents(snapchat_files):
    report = discover(LocalStorage(snapchat_files), provider="snapchat")
    by_key = _partition(report, "snapchat")
    # Rule 1: chat_history.json is one package, one member, never per-counterpart ranges.
    assert by_key["json/chat_history.json"] == ["json/chat_history.json"]
    # Rule 2: an HTML page with its folder of subpages; Memories with its media.
    assert by_key["html/chat_history.html"] == ["html/chat_history.html", "html/chat_history/subpage_alice.html"]
    assert by_key["html/snap_history.html"] == ["html/snap_history.html", "html/snap_history/subpage_alice.html"]
    assert by_key["memories"] == ["memories/2024-01-01_A-main.jpg", "memories/memories.html"]
    assert set(by_key) == {"index.html", "json/account.json", "json/friends.json", "json/chat_history.json",
                           "json/snap_history.json", "html/chat_history.html", "html/snap_history.html", "memories"}
    kinds = {p.group_key: p.kind for p in report.packages}
    assert kinds["json/chat_history.json"] == kinds["html/chat_history.html"] == "human_conversation"
    assert kinds["memories"] == "media_collection" and kinds["json/snap_history.json"] == "snap_activity"
    dump = _dump(report)
    # alice/bob live only inside chat_history.json, friends.json and subpage file names; "Alice" and "Person A" only
    # inside JSON records. The account username is the one allowed export identity.
    for canary in ('"alice"', '"bob"', "Person A", "hello", '"hi"', "Display Name"):
        assert canary not in dump, canary
    # The missing subpage (subpage_bob.html) is reported as a count; its username-bearing name is not stored.
    assert "subpage_bob" not in dump
    assert all(p.identity["account_id"] == "account_one" for p in report.packages)


def _takeout_parts(d):
    with zipfile.ZipFile(d / "takeout-20250101T000000Z-1-001.zip", "w") as z:
        z.writestr("archive_browser.html", '<a href="Takeout/Drive/a.txt">Drive</a><a href="Takeout/Mail/b.mbox">Mail</a>')
        z.writestr("Takeout/Drive/a.txt", "drive payload canary")
    with zipfile.ZipFile(d / "takeout-20250101T000000Z-1-002.zip", "w") as z:
        z.writestr("Takeout/Mail/b.mbox", "From: mail canary")
        z.writestr("Takeout/Photos/c.jpg", b"jpg")


def test_takeout_parts_stitched_in_one_container_each_zip_one_package(tmp_path):
    d = tmp_path / "takeout"
    d.mkdir()
    _takeout_parts(d)
    report = discover(LocalStorage(d), provider="google_takeout")
    by_key = _partition(report, "google_takeout")
    # Rule 1: a ZIP part is a file, so it is one whole package, never cut, extracted or pointed into.
    assert by_key == {"takeout-20250101T000000Z-1-001.zip": ["takeout-20250101T000000Z-1-001.zip"],
                      "takeout-20250101T000000Z-1-002.zip": ["takeout-20250101T000000Z-1-002.zip"]}
    products = {p.group_key: p.identity["products"] for p in report.packages}
    assert products == {"takeout-20250101T000000Z-1-001.zip": ["Drive"],
                        "takeout-20250101T000000Z-1-002.zip": ["Mail", "Photos"]}
    assert report.containers[0].metadata["takeout_products"] == ["Drive", "Mail", "Photos"]
    assert "zip:/" not in _dump(report) and "canary" not in _dump(report)


def test_takeout_extracted_tree_one_package_per_product_folder(tmp_path):
    d = tmp_path / "tx"
    for rel in ("Takeout/archive_browser.html", "Takeout/Drive/a.txt", "Takeout/Drive/sub/b.txt",
                "Takeout/Mail/All.mbox", "Takeout/Photos/2020/c.jpg"):
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text("x")
    report = discover(LocalStorage(d), provider="google_takeout")
    assert _partition(report, "google_takeout") == {
        "Drive": ["Takeout/Drive/a.txt", "Takeout/Drive/sub/b.txt"], "Mail": ["Takeout/Mail/All.mbox"],
        "Photos": ["Takeout/Photos/2020/c.jpg"], "Takeout/archive_browser.html": ["Takeout/archive_browser.html"]}


def test_phone_one_set_one_package_transcript_never_read(phone_files):
    (phone_files / "+19062044529.txt").write_text("Conversation\nTranscriptcanary words\n[Attachment(s): X.PNG]")
    report = discover(LocalStorage(phone_files), provider="phone")
    assert len(_partition(report, "phone")) == 1
    assert "Transcriptcanary" not in _dump(report) and "X.PNG" not in _dump(report)


def test_sms_backup_one_xml_one_package_with_attachments_and_derived(tmp_path):
    root = tmp_path / "sms"
    root.mkdir()
    body = "".join(f'<sms address="+1313555{n:04d}" contact_name="Person {n}" date="17000000{n:05d}" type="1" '
                   f'body="message {n} smscanary"/>' for n in range(300))
    xml = "sms-20250218025955.xml"
    (root / xml).write_text(f'<smses count="300" backup_set="abc" backup_date="1">{body}</smses>')
    (root / (xml + ".derived")).mkdir()
    (root / (xml + ".derived") / "manifest.json").write_text("{}")
    (root / "attachments").mkdir()
    (root / "attachments" / "photo.jpg").write_bytes(b"jpg")
    report = discover(LocalStorage(root))
    by_key = _partition(report, "sms_backup")
    # Rule 1: one XML is one package, not 300. Rule 2: its .derived/ and the beside attachments/ go with it.
    assert by_key == {xml: ["attachments/photo.jpg", xml, xml + ".derived/manifest.json"]}
    roles = {m.path: m.role for m in report.packages[0].members}
    assert roles["attachments/photo.jpg"] == "attachment" and roles[xml + ".derived/manifest.json"] == "derived_output"
    dump = _dump(report)
    for canary in ("smscanary", "Person 1", "3135550001", '"count"'):
        assert canary not in dump, canary


def test_sms_shared_attachments_folder_joins_no_backup_on_a_guess(tmp_path):
    root = tmp_path / "sms"
    root.mkdir()
    for name in ("sms-20250101000000.xml", "sms-20250201000000.xml"):
        (root / name).write_text('<smses backup_set="x"></smses>')
    (root / "attachments").mkdir()
    (root / "attachments" / "a.jpg").write_bytes(b"a")
    report = discover(LocalStorage(root))
    by_key = _partition(report, "sms_backup", left_out=["attachments/a.jpg"])
    assert by_key == {"sms-20250101000000.xml": ["sms-20250101000000.xml"],
                      "sms-20250201000000.xml": ["sms-20250201000000.xml"]}
    shared = next(x for x in report.unresolved if x["code"] == "shared_attachments_folder")
    assert shared["backups"] == ["sms-20250101000000.xml", "sms-20250201000000.xml"] and shared["files"] == 1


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
                  "messages/inbox/b_2/photos/x.jpg"],
     {"messages/inbox/a_1/": ["messages/inbox/a_1/message_1.html", "messages/inbox/a_1/message_1.json"],
      "messages/inbox/b_2/": ["messages/inbox/b_2/photos/x.jpg"]}),
    ("snapchat", ["json/chat_history.json", "html/chat_history.html", "html/chat_history/subpage_a.html",
                  "html/snap_history.html"],
     {"json/chat_history.json": ["json/chat_history.json"],
      "html/chat_history.html": ["html/chat_history.html", "html/chat_history/subpage_a.html"],
      "html/snap_history.html": ["html/snap_history.html"]}),
    ("phone", ["+12345678901.zip", "+12345678901.txt", "+12345678901.pdf"],
     {"+12345678901": ["+12345678901.pdf", "+12345678901.txt", "+12345678901.zip"]}),
])
def test_catalog_only_discovery_uses_the_same_boundaries(provider, paths, expected):
    rows = [InventoryRow(uri="s3://bucket/" + p, path=p, size=1) for p in paths]
    report = discover_from_catalog(MemoryIndex(rows), CatalogQuery(), provider=provider)
    assert {p.group_key: sorted(m.path for m in p.members) for p in report.packages} == expected


def test_catalog_only_sms_one_package_per_backup_file_with_dependents():
    paths = ["attachments/a.jpg", "sms-20250101000000.xml", "sms-20250101000000.xml.derived/manifest.json",
             "calls-20250101000000.xml"]
    rows = [InventoryRow(uri="s3://bucket/" + p, path=p, size=1) for p in paths]
    report = discover_from_catalog(MemoryIndex(rows), CatalogQuery(), provider="sms_backup")
    by_key = {p.group_key: sorted(m.path for m in p.members) for p in report.packages}
    assert by_key == {"sms-20250101000000.xml": sorted(paths[:3]), "calls-20250101000000.xml": [paths[3]]}
