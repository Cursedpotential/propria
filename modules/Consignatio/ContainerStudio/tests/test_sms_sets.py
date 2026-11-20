"""SMS Backup & Restore sets: one candidate container per folder of backups, from names and root elements only.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05; pattern match only, grouped by folder: Claude Code · Opus · 2026-11-17_

Detector rule (``docs/OWNER-RULES.md``, 2026-11-17): match the file name, type and root element, suggest a candidate,
stop. No record is read, so no owner number, person, message, counterpart or call is found or stored here.
"""
from __future__ import annotations

from propria_containerkit.sms_sets import census, propose_group

PREFIX = "archive/vault/v1/"


def _sms(owner, other, body, date):
    return f"""<smses count="2" backup_date="{date}">
  <sms address="{other}" contact_name="Katrina" date="{date}" type="1" body="{body}"/>
  <mms date="{date + 1000}" msg_box="2" address="{other}">
    <parts><part ct="text/plain" text="photo"/></parts>
    <addrs><addr address="{owner}" type="137"/><addr address="{other}" type="151"/></addrs>
  </mms>
</smses>"""


CALLS_A = """<calls count="2"><call number="+18103533592" date="1700000400000" type="1" duration="5"/>
<call number="+18108695919" date="1700000500000" type="2" duration="9"/></calls>"""

KATRINA = "Evidence/Call data/SMS Backup & Restore Data"
FILES = {
    "sms/sms-20260609173028.xml": _sms("+18102594380", "+18103533592", "new phone", 1780000000000),
    "sms/calls-20260609173028.xml": CALLS_A,
    "sms/attachments/1/IMG.jpg": "jpg",
    "Court & Legal Project/Archive/sms-20251102230302.xml": _sms("+18103535467", "+18103533592", "old phone", 1760000000000),
    KATRINA + "/sms-20250218025955.xml": _sms("+18102689630", "+18102959302", "hi", 1739000000000),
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


def test_census_groups_backups_by_folder_and_reads_no_record(tmp_path):
    rows, opener = _vault(tmp_path)
    result = census(rows, key_prefix=PREFIX, opener=opener)
    assert set(result["groups"]) == {"sms", "Court & Legal Project/Archive", KATRINA}
    assert result["groups"]["sms"]["files"] == 2 and result["groups"]["sms"]["owner_number"] is None
    by_path = {f["path"]: f for f in result["files"]}
    assert all(f["owner"] is None for f in result["files"])
    assert by_path["sms/sms-20260609173028.xml"]["message_count"] == 2
    assert by_path["sms/sms-20260609173028.xml"]["backup_date"] == "1780000000000"
    assert not any("attachments/" in f["path"] for f in result["files"])
    # Nothing from inside the records reaches the result: no numbers, names or text.
    dump = repr(result)
    for canary in ("8102594380", "8103533592", "Katrina", "new phone", "photo"):
        assert canary not in dump, canary


def test_folder_candidate_is_one_package_per_backup_with_its_attachments(tmp_path):
    rows, opener = _vault(tmp_path)
    result = census(rows, key_prefix=PREFIX, opener=opener)
    report, stats = propose_group(rows, result, group="sms", key_prefix=PREFIX, bucket="salem-data",
                                  opener=opener, identity="vault:vault-v1#sms-sets")
    (container,) = report.containers
    assert container.provider == "sms_backup" and container.metadata["folder"] == "sms"
    assert container.metadata["sms_owner_numbers"] == [] and "person" not in container.metadata
    # The two backups beside sms/attachments/ share that folder, so they and it are one package.
    (package,) = report.packages
    assert package.group_key == "calls-20260609173028 to sms-20260609173028"
    assert {m.path: m.role for m in package.members}["sms/attachments/1/IMG.jpg"] == "attachment"
    assert stats["files"] == 2 and stats["attachments"] == 1
    assert any(u["code"] == "sms_backup_folder_set" and u["owner_number"] is None for u in report.unresolved)
    again, _ = propose_group(rows, result, group="sms", key_prefix=PREFIX, bucket="salem-data",
                             opener=opener, identity="vault:vault-v1#sms-sets")
    assert again.containers[0].id == container.id


def test_census_reads_each_file_once_with_a_cache(tmp_path):
    rows, opener = _vault(tmp_path)
    opened = []

    def counting(rel):
        opened.append(rel)
        return opener(rel)
    reads = {}
    first = census(rows, key_prefix=PREFIX, opener=counting, reads=reads)
    n = len(opened)
    second = census(rows, key_prefix=PREFIX, opener=counting, reads=reads)
    assert n and len(opened) == n
    assert first["groups"].keys() == second["groups"].keys()


def test_folder_set_flags_the_viewer_files_and_leaves_a_comments_export_out(tmp_path):
    """Viewer files beside a backup are flagged as resources, never members ("That's a resource file / It has a
    different home", Matt 2026-11-16 11:20). A ``<file>-drive-comments.html`` beside it is not brought into the
    candidate container at all: those files are undecided (docs/OWNER-RULES.md:256). Claude
    Code · Fable 5.2 · 2026-11-19."""
    rows, opener = _vault(tmp_path)
    folder = KATRINA + "/"
    for name in ("sms.js", "sms_bc.css", "sms_bubble.css", "sms_themes.xsl", "sms-20250218025955.xml-drive-comments.html"):
        path = tmp_path.joinpath(*(folder + name).split("/"))
        path.write_text("x", encoding="utf-8")
        rows.append({"key": PREFIX + folder + name, "size": 1, "sha1": None, "object_version_id": None})
    rows.append({"key": PREFIX + "elsewhere/sms.js", "size": 1, "sha1": None, "object_version_id": None})
    result = census(rows, key_prefix=PREFIX, opener=opener)
    report, _ = propose_group(rows, result, group=KATRINA, key_prefix=PREFIX, bucket="salem-data",
                              opener=opener, identity="vault:vault-v1#sms-sets")
    (container,) = report.containers
    assert folder + "sms.js" in container.members and "elsewhere/sms.js" not in container.members
    members = {m.path for p in report.packages for m in p.members}
    assert not members & {folder + n for n in ("sms.js", "sms_bc.css", "sms_bubble.css", "sms_themes.xsl")}
    found = [u for u in report.unresolved if u.get("code") == "resource_files"]
    assert len(found) == 1 and len(found[0]["resources"]) == 4 and found[0]["home"] is None
    comments = folder + "sms-20250218025955.xml-drive-comments.html"
    assert comments not in container.members and comments not in members
    assert not [p for p in report.packages if p.group_key == "sms-20250218025955.xml-drive-comments.html"]


def test_where_the_host_runs_temporal_the_propose_route_starts_the_engine_workflow(tmp_path):
    """The route starts ContainerStudioSmsProposeWorkflow through the host's service and does no work itself.

    The service stands in for the Platform API's (server/studio/detection.py), as test_block_proposals.py does for the
    approval service. The job route reads the run through the same service. Claude Code · Opus 5.5 · 2026-11-20
    (task smsflow)."""
    import pytest
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    from fastapi.testclient import TestClient
    from propria_containerkit.api import create_app
    from propria_containerkit.sessions import SessionManager
    from test_candidates_only import cfg, connected

    calls = []

    class Service:
        def start_sms(self, root_id, folder):
            calls.append(("start", root_id, folder))
            return {"state": "started", "workflow_id": "container-studio-sms-propose-x", "run_id": "r1",
                    "root_id": root_id, "folder": folder}

        def status(self, workflow_id):
            calls.append(("status", workflow_id))
            return {"workflow_id": workflow_id, "state": "completed", "result": {"candidate_container_id": "ctr_1"}}

    SessionManager.reset()
    ws = connected(tmp_path)
    try:
        (tmp_path / "vault").mkdir()
        app = create_app(config=cfg(tmp_path), workspace=ws, scan_roots={"vault-v1": tmp_path / "vault"})
        app.state.detection_workflow = Service()
        with TestClient(app) as client:
            started = client.post("/api/sms/sets/propose", json={"root_id": "vault-v1", "folder": KATRINA})
            assert started.status_code == 202 and started.json()["workflow_id"] == "container-studio-sms-propose-x"
            read = client.get("/api/sms/sets/jobs/container-studio-sms-propose-x")
            assert read.status_code == 200 and read.json()["result"]["candidate_container_id"] == "ctr_1"
            assert not ws._query("SELECT unit_id FROM cs_container;")  # the route itself wrote nothing
        assert calls == [("start", "vault-v1", KATRINA), ("status", "container-studio-sms-propose-x")]
    finally:
        ws.close()
        SessionManager.reset()
