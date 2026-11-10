"""SMS Backup & Restore detector (sms-*.xml and calls-*.xml), owner request 2026-11-05.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05_

Fixtures follow the real vault-v1/sms layout: several dated backups, calls beside them, and the engine's
``<xml>.derived/`` output next to one backup. Record shapes come from Probata's tests/test_sms_xml.py.
"""
from __future__ import annotations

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


def test_one_package_per_backup_file_with_counterpart_rows(tmp_path):
    """One package per backup file (owner 2026-11-09 12:47-12:50); counterparts are stats rows, not packages."""
    report = discover(LocalStorage(_vault(tmp_path)))
    assert [c.provider for c in report.containers] == ["sms_backup"]
    container = report.containers[0]
    # The container's home is set by Container Studio, not the detector.
    assert "home" not in container.metadata
    assert container.metadata["sms_backup"]["owner_numbers"] == [OWNER]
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
    assert first.stats["sms"] == 3 and first.stats["mms"] == 2 and first.stats["derived_files"] == 4
    assert first.stats["counterpart_count"] == 3
    rows = {r["conversation_key"]: r for r in first.stats["counterparts"]}
    assert set(rows) == {"2152850413", "129", "8102753539_8108695919"}
    kristen = rows["2152850413"]
    # SMS thread and the 1:1 MMS (which carries the owner's own number) are one counterpart row.
    assert kristen["label"] == "+12152850413" and kristen["contact_names"] == ["Kristen"]
    assert kristen["engine_thread_keys"] == ["2152850413", "2152850413_8102594380"]
    assert kristen["sms"] == 2 and kristen["mms"] == 1 and kristen["by_type"]["attachments"] == 2
    group = rows["8102753539_8108695919"]
    assert group["mms"] == 1 and group["counterpart_phone"] is None
    assert first.identity["counterpart_phones"] == ["+12152850413", "129"]
    assert any(u["code"] == "attachment_payload_absent" for u in first.unresolved)

    later = by_key["sms-20260709205641.xml"]
    assert later.kind == "human_conversation" and later.stats["sms"] == 2
    assert [r["conversation_key"] for r in later.stats["counterparts"]] == ["2152850413"]

    calls = by_key["calls-20260709205641.xml"]
    assert calls.kind == "call_log" and calls.stats["calls"] == 4
    crows = {r["conversation_key"]: r for r in calls.stats["counterparts"]}
    assert crows["2152850413"]["calls"] == 3 and crows["3135550100"]["calls"] == 1
    assert crows["2152850413"]["blocked_call_flags"] == {"call actively rejected": 1,
                                                         "outgoing call with 0 duration - did not connect": 1}

    assert "candidate_companions" in {u["code"] for u in report.unresolved}


def test_stray_ampersand_in_a_small_backup_is_sanitized(tmp_path):
    root = tmp_path / "sms"
    root.mkdir()
    (root / "sms-20260101000000.xml").write_text(
        '<smses count="1"><sms address="+15551234567" date="1700000000000" type="1" body="Tom & Jerry"/></smses>',
        encoding="utf-8")
    report = discover(LocalStorage(root))
    assert [p.group_key for p in report.packages] == ["sms-20260101000000.xml"]
    assert [r["label"] for r in report.packages[0].stats["counterparts"]] == ["+15551234567"]
    assert any(u["code"] == "sms_backup_sanitized" for u in report.unresolved)


def test_an_xml_that_is_not_a_backup_is_not_forced(tmp_path):
    root = tmp_path / "sms"
    root.mkdir()
    (root / "sms-20260101000000.xml").write_text("<rss><channel/></rss>", encoding="utf-8")
    report = discover(LocalStorage(root))
    assert report.packages == []
    assert {u["code"] for u in report.unresolved} >= {"xml_not_sms_backup", "no_sms_backup_xml"}
