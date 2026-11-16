"""SMS Backup & Restore detector (sms-*.xml and calls-*.xml), owner request 2026-11-05.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05_

Fixtures follow the real vault-v1/sms layout: several dated backups, calls beside them, and the engine's
``<xml>.derived/`` output next to one backup. Record shapes come from Probata's tests/test_sms_xml.py.
"""
from __future__ import annotations

import json

from propria_containerkit.detectors.sms_backup import conversation_key, normalize_party, normalize_phone_number
from propria_containerkit.engine import discover
from propria_containerkit.grouping import group_containers
from propria_containerkit.storage import LocalStorage

OWNER = "+18102594380"

SMS = f"""<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<smses count="6">
  <sms address="+12152850413" contact_name="Kristen" date="1700000000000" type="1" body="why are you late"/>
  <sms address="(215) 285-0413" contact_name="Kristen" date="1700000100000" type="2" body="I am on my way"/>
  <sms address="129" date="1700000150000" type="1" body="Your voicemail PIN has been reset."/>
  <mms date="1700000200000" msg_box="2" address="+12152850413">
    <parts><part ct="application/smil" text="&lt;smil/&gt;"/><part ct="text/plain" text="see the photo"/>
      <part ct="image/jpeg" cl="a.jpg" data="QUJDREVGRw=="/><part ct="image/heif" cl="gone.jpg"/></parts>
    <addrs><addr address="{OWNER}" type="137"/><addr address="+12152850413" type="151"/></addrs>
  </mms>
  <mms date="1700000300000" msg_box="1" address="+18102753539~+18108695919~{OWNER}">
    <parts><part ct="text/plain" text="group hello"/></parts>
    <addrs><addr address="+18102753539" type="137"/><addr address="+18108695919" type="151"/>
      <addr address="{OWNER}" type="151"/></addrs>
  </mms>
</smses>"""

LATER = """<smses count="2">
  <sms address="+12152850413" contact_name="Kristen" date="1700000000000" type="1" body="why are you late"/>
  <sms address="+12152850413" contact_name="Kristen" date="1700000900000" type="1" body="new one"/>
</smses>"""

CALLS = """<calls count="4">
  <call number="+12152850413" contact_name="Kristen" date="1700000400000" type="3" duration="0"/>
  <call number="2152850413" date="1700000500000" type="5" duration="0"/>
  <call number="+12152850413" date="1700000600000" type="2" duration="0"/>
  <call number="+13135550100" date="1700000700000" type="1" duration="42"/>
</calls>"""


def _vault(tmp_path):
    root = tmp_path / "sms"
    root.mkdir()
    (root / "sms-20260609173028.xml").write_text(SMS, encoding="utf-8")
    (root / "sms-20260709205641.xml").write_text(LATER, encoding="utf-8")
    (root / "calls-20260709205641.xml").write_text(CALLS, encoding="utf-8")
    derived = root / "sms-20260609173028.xml.derived"
    (derived / "threads").mkdir(parents=True)
    (derived / "media").mkdir()
    (derived / "manifest.json").write_text('{"schema": "smsthreads/v2"}', encoding="utf-8")
    (derived / "threads" / "2152850413.0001.ndjson").write_text("{}\n", encoding="utf-8")
    (derived / "threads" / "2152850413_8102594380.0001.ndjson").write_text("{}\n", encoding="utf-8")
    (derived / "media" / "abc.jpeg").write_bytes(b"jpeg")
    (root / "new_calls-20250703043408 (2).html").write_text("<html></html>", encoding="utf-8")
    return root


def test_ported_normalizers_match_the_engine():
    assert normalize_phone_number("(215) 285-0413") == "+12152850413"
    assert normalize_phone_number("129") == "129"
    assert normalize_party("+12152850413") == "2152850413"
    assert normalize_party("self") == ""
    # The engine's group MMS primary address is the joined set; its key keeps the digits (derived file names).
    assert normalize_party("+18102594380,+18102753539,+18108695919") == "181025943801810275353918108695919"
    assert conversation_key(["+12152850413", "+12152850413", "self"]) == ("2152850413", ["2152850413"])


def test_one_container_with_derived_output_and_companions(tmp_path):
    root = _vault(tmp_path)
    keys = [str(p.relative_to(root)).replace("\\", "/") for p in root.rglob("*") if p.is_file()]
    result = group_containers(keys, provider="auto", source_identity="t", root_name="sms")
    assert [c.provider for c in result.containers] == ["sms_backup"]
    assert len(result.containers[0].members) == len(keys) and not result.unassigned


def test_one_whole_package_per_backup_file_and_no_record_fields(tmp_path):
    """One package per backup file (owner 2026-11-09; HARD RULE 2026-11-16): nothing from the records is stored."""
    report = discover(LocalStorage(_vault(tmp_path)))
    assert [c.provider for c in report.containers] == ["sms_backup"]
    container = report.containers[0]
    # The container's home is set by Container Studio, not the detector.
    assert "home" not in container.metadata
    # The owner is no longer found by streaming sent MMS; it comes from the container (sms_sets.py) or stays empty.
    assert container.metadata["sms_backup"]["owner_numbers"] == []
    by_key = {p.group_key: p for p in report.packages}
    assert set(by_key) == {"sms-20260609173028.xml", "sms-20260709205641.xml", "calls-20260709205641.xml"}

    first = by_key["sms-20260609173028.xml"]
    assert first.kind == "human_conversation" and first.identity["backup_file"] == "sms-20260609173028.xml"
    # The XML and everything under its .derived/ folder are one package.
    assert [(m.role, m.path) for m in first.members] == [
        ("sms_backup_xml", "sms-20260609173028.xml"),
        ("derived_output", "sms-20260609173028.xml.derived/manifest.json"),
        ("derived_output", "sms-20260609173028.xml.derived/media/abc.jpeg"),
        ("derived_output", "sms-20260609173028.xml.derived/threads/2152850413.0001.ndjson"),
        ("derived_output", "sms-20260609173028.xml.derived/threads/2152850413_8102594380.0001.ndjson")]
    # HARD RULE (Matt, 2026-11-16; S5 rewrite by Claude Code · Opus 5.5): header only, no record streaming, so no
    # counts, counterpart rows, contact names or numbers are stored; the root "count" is not kept either.
    assert first.stats == {"files": 5, "bytes": first.stats["bytes"], "backup_files": 1, "derived_files": 4,
                           "attachment_files": 0}
    assert first.identity["root_element"] == "smses" and "count" not in first.identity["header"]
    assert first.identity["fingerprint"]["format"] == "smsbackuprestore_xml"
    assert all(m.record_pointer is None for m in first.members)

    later = by_key["sms-20260709205641.xml"]
    assert later.kind == "human_conversation" and [m.path for m in later.members] == ["sms-20260709205641.xml"]

    calls = by_key["calls-20260709205641.xml"]
    assert calls.kind == "call_log" and calls.identity["fingerprint"]["format"] == "callsbackuprestore_xml"

    dump = json.dumps(report.as_dict(), default=str)
    # (2152850413 is not a canary: the engine's derived file names carry it, and those are whole member paths.)
    for canary in ("Kristen", "why are you late", "PIN has been reset", "3135550100", "8108695919", "group hello"):
        assert canary not in dump, canary
    assert "candidate_companions" in {u["code"] for u in report.unresolved}


def test_header_attributes_are_kept_and_a_broken_body_is_never_read(tmp_path):
    """The header gives backup_set/backup_date; a stray ampersand later in the file no longer matters (never parsed)."""
    root = tmp_path / "sms"
    root.mkdir()
    (root / "sms-20260101000000.xml").write_text(
        '<smses count="1" backup_set="6ab6da0e" backup_date="1739847595000" type="full">'
        '<sms address="+15551234567" date="1700000000000" type="1" body="Tom & Jerry"/></smses>',
        encoding="utf-8")
    report = discover(LocalStorage(root))
    assert [p.group_key for p in report.packages] == ["sms-20260101000000.xml"]
    assert report.packages[0].identity["header"] == {"backup_set": "6ab6da0e", "backup_date": "1739847595000",
                                                     "type": "full"}
    assert "Tom" not in json.dumps(report.as_dict(), default=str)
    assert "5551234567" not in json.dumps(report.as_dict(), default=str)


def test_an_xml_that_is_not_a_backup_is_not_forced(tmp_path):
    root = tmp_path / "sms"
    root.mkdir()
    (root / "sms-20260101000000.xml").write_text("<rss><channel/></rss>", encoding="utf-8")
    report = discover(LocalStorage(root))
    assert report.packages == []
    assert {u["code"] for u in report.unresolved} >= {"xml_not_sms_backup", "no_sms_backup_xml"}


def test_viewer_files_are_resources_and_a_drive_comments_export_is_its_own_candidate(tmp_path):
    """Matt 2026-11-16 11:20-11:22: sms.js, *.css, *.xsl beside an SMS Backup & Restore XML are resources (the parse
    and extract key), never package members, with no home decided; ``<file>-drive-comments.html`` is its own
    candidate. Nothing moves. Claude Code · Opus 5.5 · 2026-11-16 (task studio)."""
    from propria_containerkit.membership import dependency_groups

    root = _vault(tmp_path)
    for name in ("sms.js", "sms_bc.css", "sms_bubble.css", "sms_themes.xsl"):
        (root / name).write_text("/* viewer */", encoding="utf-8")
    (root / "sms-20260609173028.xml-drive-comments.html").write_text("<html></html>", encoding="utf-8")
    before = sorted(p.name for p in root.rglob("*"))
    report = discover(LocalStorage(root))
    members = {m.path for p in report.packages for m in p.members}
    assert not members & {"sms.js", "sms_bc.css", "sms_bubble.css", "sms_themes.xsl"}
    comments = [p for p in report.packages if p.group_key == "sms-20260609173028.xml-drive-comments.html"]
    assert len(comments) == 1 and [m.path for m in comments[0].members] == ["sms-20260609173028.xml-drive-comments.html"]
    assert comments[0].identity["comments_on"] == "sms-20260609173028.xml"
    xml_package = next(p for p in report.packages if "sms-20260609173028.xml" in {m.path for m in p.members})
    assert "sms-20260609173028.xml-drive-comments.html" not in {m.path for m in xml_package.members}
    found = [u for u in report.unresolved if u.get("code") == "resource_files"]
    assert len(found) == 1 and found[0]["home"] is None
    assert {r["path"]: r["kind"] for r in found[0]["resources"]} == {
        "sms.js": "viewer_script", "sms_bc.css": "stylesheet", "sms_bubble.css": "stylesheet",
        "sms_themes.xsl": "xslt_transform"}
    assert all(r["keys"] == ["parse", "extract"] for r in found[0]["resources"])
    companions = [u for u in report.unresolved if u.get("code") == "candidate_companions"]
    assert all(not {"sms.js", "sms_themes.xsl"} & set(c["paths"]) for c in companions)
    assert sorted(p.name for p in root.rglob("*")) == before  # nothing moved, nothing written
    # After processing writes attachments/ beside the XML (S1b), the viewer files and the comments export stay unbound.
    groups = dependency_groups(["sms-1.xml", "attachments/p.jpg", "sms.js", "sms_bc.css",
                                "sms-1.xml-drive-comments.html", "sms-1.xml.derived/m.json"])
    assert [sorted(g) for g in groups] == [["attachments/p.jpg", "sms-1.xml", "sms-1.xml.derived/m.json"]]
