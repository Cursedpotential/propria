"""SMS Backup & Restore sets: one container per person across folders (owner 2026-11-05 22:21 EST).

> _Byline: Claude Code · Opus 5.5 · 2026-11-05_

Fixtures follow the vault: Matt Salem's backups from two of his numbers in two folders, a calls log matched by stamp and
one by shared records, Katrina Kinzel's phone backup, and a phone whose number is not in the people map.
"""
from __future__ import annotations

from propria_containerkit.sms_sets import census, propose_person

PEOPLE = {"Matt Salem": ["+18102594380", "+18103535467"], "Katrina Kinzel": ["+18102689630"]}
PREFIX = "archive/vault/v1/"


def _sms(owner, other, body, date):
    return f"""<smses count="2">
  <sms address="{other}" contact_name="Katrina" date="{date}" type="1" body="{body}"/>
  <mms date="{date + 1000}" msg_box="2" address="{other}">
    <parts><part ct="text/plain" text="photo"/></parts>
    <addrs><addr address="{owner}" type="137"/><addr address="{other}" type="151"/></addrs>
  </mms>
</smses>"""


CALLS_A = """<calls count="2"><call number="+18103533592" date="1700000400000" type="1" duration="5"/>
<call number="+18108695919" date="1700000500000" type="2" duration="9"/></calls>"""
CALLS_B = """<calls count="3"><call number="+18103533592" date="1700000400000" type="1" duration="5"/>
<call number="+18108695919" date="1700000500000" type="2" duration="9"/>
<call number="+18108695919" date="1700000600000" type="1" duration="2"/></calls>"""

FILES = {
    "sms/sms-20260609173028.xml": _sms("+18102594380", "+18103533592", "new phone", 1780000000000),
    "sms/calls-20260609173028.xml": CALLS_A,
    "Court & Legal Project/Archive/sms-20251102230302.xml": _sms("+18103535467", "+18103533592", "old phone", 1760000000000),
    "moved/Evidence/calls-20251105000000.xml": CALLS_B,
    "Evidence/Call data/SMS Backup & Restore Data/sms-20250218025955.xml": _sms("+18102689630", "+18102959302", "hi", 1739000000000),
    "other/sms-20240101000000.xml": _sms("+13135550100", "+18108695919", "who", 1704000000000),
    "a/calls-20250625003455.xml": '<calls count="1"><call number="+15550001111" date="1" type="1" duration="1"/></calls>',
    "b/calls-20250703043408.xml": '<calls count="1"><call number="+15550002222" date="2" type="1" duration="1"/></calls>',
    "sms/attachments/1/IMG.jpg": "jpg",
}


def _vault(tmp_path):
    rows = []
    for rel, text in FILES.items():
        path = tmp_path.joinpath(*rel.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        rows.append({"key": PREFIX + rel, "size": len(text.encode()), "sha1": None, "object_version_id": None})

    def opener(rel):
        return open(tmp_path.joinpath(*rel.split("/")), "rb")
    return sorted(rows, key=lambda r: r["key"]), opener


def test_census_groups_by_person_across_numbers_and_folders(tmp_path):
    rows, opener = _vault(tmp_path)
    result = census(rows, key_prefix=PREFIX, opener=opener, people=PEOPLE)
    people = result["people"]
    assert set(people) == {"Matt Salem", "Katrina Kinzel", "Owner +13135550100", "Owner not determined"}
    assert people["Owner not determined"]["files"] == 2 and len(people["Owner not determined"]["folders"]) == 2
    matt = people["Matt Salem"]
    assert matt["numbers"] == ["+18102594380", "+18103535467"] and matt["files"] == 4
    assert len(matt["folders"]) == 3
    how = {f["path"]: f["how"] for f in result["files"]}
    assert how["sms/calls-20260609173028.xml"] == "same stamp as an sms backup of that phone"
    assert how["moved/Evidence/calls-20251105000000.xml"].startswith("call records shared with")
    assert people["Owner +13135550100"]["in_people_map"] is False
    assert not any("attachments/" in f["path"] for f in result["files"])


def test_person_container_keeps_own_numbers_out_of_counterparts(tmp_path):
    rows, opener = _vault(tmp_path)
    result = census(rows, key_prefix=PREFIX, opener=opener, people=PEOPLE)
    report, stats = propose_person(rows, result, person="Matt Salem", key_prefix=PREFIX, bucket="salem-data",
                                   opener=opener, identity="vault:vault-v1#sms-sets", people=PEOPLE)
    (container,) = report.containers
    assert container.provider == "sms_backup" and container.export_key == "Matt Salem"
    assert container.metadata["sms_owner_numbers"] == ["+18102594380", "+18103535467"]
    # One package per backup file (owner 2026-11-09); Matt's own numbers never appear as counterparts.
    keys = {p.group_key for p in report.packages}
    # The two backups beside sms/attachments/ share that folder, so they and it are one package.
    assert keys == {"sms-20251102230302.xml", "calls-20260609173028 to sms-20260609173028",
                    "calls-20251105000000.xml"}
    # HARD RULE (2026-11-16, S5): the detector stores no counterpart rows; the owner numbers ride on each package.
    assert all("counterparts" not in p.stats for p in report.packages)
    assert all(p.identity["owner_numbers"] == ["+18102594380", "+18103535467"] for p in report.packages)
    # The backup's one dependent folder is attachments/ beside it (no .derived/, Matt 2026-11-17 05:49).
    shared = next(p for p in report.packages if p.group_key == "calls-20260609173028 to sms-20260609173028")
    assert {m.path: m.role for m in shared.members}["sms/attachments/1/IMG.jpg"] == "attachment"
    assert stats["files"] == 4 and stats["attachments"] == 1
    assert any(u["code"] == "sms_backup_person_set" for u in report.unresolved)
    again, _ = propose_person(rows, result, person="Matt Salem", key_prefix=PREFIX, bucket="salem-data",
                              opener=opener, identity="vault:vault-v1#sms-sets", people=PEOPLE)
    assert again.containers[0].id == container.id


def test_katrina_container_keeps_matt_as_her_counterpart(tmp_path):
    rows, opener = _vault(tmp_path)
    result = census(rows, key_prefix=PREFIX, opener=opener, people=PEOPLE)
    report, _ = propose_person(rows, result, person="Katrina Kinzel", key_prefix=PREFIX, bucket="salem-data",
                               opener=opener, identity="vault:vault-v1#sms-sets", people=PEOPLE)
    assert [p.group_key for p in report.packages] == ["sms-20250218025955.xml"]
    # No counterpart rows any more (HARD RULE 2026-11-16, S5); the one backup file is the one package.
    assert "counterparts" not in report.packages[0].stats and len(report.packages[0].members) == 1


def test_unknown_owner_number_is_flagged(tmp_path):
    rows, opener = _vault(tmp_path)
    result = census(rows, key_prefix=PREFIX, opener=opener, people=PEOPLE)
    report, _ = propose_person(rows, result, person="Owner +13135550100", key_prefix=PREFIX, bucket="salem-data",
                               opener=opener, identity="vault:vault-v1#sms-sets", people=PEOPLE)
    assert report.containers[0].confidence == "candidate"
    assert any(u["code"] == "owner_not_in_people_map" for u in report.unresolved)


def test_undetermined_backups_share_one_staging_container(tmp_path):
    rows, opener = _vault(tmp_path)
    result = census(rows, key_prefix=PREFIX, opener=opener, people=PEOPLE)
    report, stats = propose_person(rows, result, person="Owner not determined", key_prefix=PREFIX, bucket="salem-data",
                                   opener=opener, identity="vault:vault-v1#sms-sets", people=PEOPLE)
    assert len(report.containers) == 1 and stats["files"] == 2
    assert any(u["code"] == "unknown_owner" for u in report.unresolved)


def test_census_reads_each_file_once_with_a_cache(tmp_path):
    rows, opener = _vault(tmp_path)
    opened = []

    def counting(rel):
        opened.append(rel)
        return opener(rel)
    reads = {}
    first = census(rows, key_prefix=PREFIX, opener=counting, people=PEOPLE, reads=reads)
    n = len(opened)
    second = census(rows, key_prefix=PREFIX, opener=counting, people=PEOPLE, reads=reads)
    assert n and len(opened) == n
    assert first["people"].keys() == second["people"].keys()
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)


def test_person_set_flags_the_viewer_files_and_offers_the_comments_export_beside_a_backup(tmp_path):
    """The live Katrina Kinzel folder holds sms.js, sms_bc.css, sms_bubble.css, sms_themes.xsl and
    sms-20250218025955.xml-drive-comments.html beside the XML (receipt 2026-11-16). The person-set route brings them in
    by name so the detector flags the resources (never members) and offers the comments export as its own candidate
    (Matt 2026-11-16 11:20-11:22; task studio, Claude Code · Opus 5.5 · 2026-11-16)."""
    rows, opener = _vault(tmp_path)
    folder = "Evidence/Call data/SMS Backup & Restore Data/"
    for name in ("sms.js", "sms_bc.css", "sms_bubble.css", "sms_themes.xsl", "sms-20250218025955.xml-drive-comments.html"):
        path = tmp_path.joinpath(*(folder + name).split("/"))
        path.write_text("x", encoding="utf-8")
        rows.append({"key": PREFIX + folder + name, "size": 1, "sha1": None, "object_version_id": None})
    rows.append({"key": PREFIX + "elsewhere/sms.js", "size": 1, "sha1": None, "object_version_id": None})
    result = census(rows, key_prefix=PREFIX, opener=opener, people=PEOPLE)
    report, _ = propose_person(rows, result, person="Katrina Kinzel", key_prefix=PREFIX, bucket="salem-data",
                               opener=opener, identity="vault:vault-v1#sms-sets", people=PEOPLE)
    (container,) = report.containers
    assert folder + "sms.js" in container.members and "elsewhere/sms.js" not in container.members
    members = {m.path for p in report.packages for m in p.members}
    assert not members & {folder + n for n in ("sms.js", "sms_bc.css", "sms_bubble.css", "sms_themes.xsl")}
    found = [u for u in report.unresolved if u.get("code") == "resource_files"]
    assert len(found) == 1 and len(found[0]["resources"]) == 4 and found[0]["home"] is None
    comments = [p for p in report.packages if p.group_key == "sms-20250218025955.xml-drive-comments.html"]
    assert len(comments) == 1 and comments[0].identity["comments_on"] == "sms-20250218025955.xml"
