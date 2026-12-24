"""Synthetic-only actual SurrealDB projection acceptance. Run on approved isolated host."""
import base64
import json
import pathlib
import secrets
import socket
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request

draft = pathlib.Path(__file__).resolve().parent
schema = pathlib.Path(sys.argv[1]).resolve()
image = "surrealdb/surrealdb@sha256:6fab040facf541eeb5bb69a4cb5b4d0cf5f0b65e1083b2bcc766ca5c11a3f918"
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
name = "katrina-projection-fixture-" + secrets.token_hex(4)
password = secrets.token_hex(20)
base = f"http://127.0.0.1:{port}"
auth = "Basic " + base64.b64encode(("fixture:" + password).encode()).decode()
headers = {"Authorization": auth, "Surreal-NS": "fixture", "Surreal-DB":"fixture", "Accept":"application/json"}

def query(sql, fail=None):
    req = urllib.request.Request(base + "/sql", data=sql.encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        raise AssertionError(error.read().decode()) from error
    errors = [x for x in result if x["status"] != "OK"]
    if fail:
        assert errors and any(fail.lower() in str(x).lower() for x in errors), result
        return None
    assert not errors, errors
    return result[-1]["result"] if result else None

def check(label, condition):
    assert condition, label
    print("PASS", label, flush=True)

try:
    subprocess.run(["sudo","docker","run","-d","--rm","--name",name,"--network","host",
                    "--memory","512m","--memory-swap","512m","--cpus","1","--pids-limit","128",
                    "--no-healthcheck","-e","SURREAL_HNSW_CACHE_SIZE=33554432",
                    "-e","SURREAL_DISKANN_CACHE_SIZE=33554432",image,"start","--log","error",
                    "--bind",f"127.0.0.1:{port}","--user","fixture","--pass",password,"memory"],
                    check=True,stdout=subprocess.DEVNULL)
    for _ in range(80):
        try:
            with urllib.request.urlopen(base + "/health",timeout=1): break
        except OSError: time.sleep(.25)
    with urllib.request.urlopen(base + "/version",timeout=5) as r:
        check("actual pinned SurrealDB 4.1.5","4.1.5" in r.read().decode())
    query("DEFINE NAMESPACE IF NOT EXISTS fixture; USE NS fixture; DEFINE DATABASE IF NOT EXISTS fixture;")
    query((schema/"00_types.surql").read_text())
    query((schema/"01_analyzers.surql").read_text())
    for t in ("person","identifier","identifies","device","holder_of","run","review_decision",
              "sms_raw","katrina_sms_raw","thread","message"):
        query((schema/"tables"/(t+".surql")).read_text())
    canonical = (schema/"02_functions.surql").read_text().splitlines()
    for line in canonical:
        if line.startswith("DEFINE FUNCTION OVERWRITE fn::") and any(
            line.startswith("DEFINE FUNCTION OVERWRITE fn::"+f+"(")
            for f in ("sbr_party","sbr_party_kind","sbr_identifier","sbr_direction","sbr_ms","sbr_who",
                      "resolve_identifier","raw_to_message")):
            query(line)
    order_only = len(sys.argv)>2
    manifest = tomllib.loads(pathlib.Path(sys.argv[2]).read_text()) if order_only else None
    if manifest:
        before = next(x for x in manifest["steps"] if x["id"] == "assert_new_tables_absent")
        check("formal absent assertion",query(before["sql"]) is True)
    files = {"katrina_projection_functions": schema / "03_katrina_projection.surql", "katrina_message": schema / "tables/katrina_message.surql", "katrina_thread": schema / "tables/katrina_thread.surql"}
    for t in (("katrina_projection_functions","katrina_message","katrina_thread") if order_only else ("katrina_thread","katrina_message","katrina_projection_functions")):
        query(files[t].read_text())
    if manifest:
        for step in manifest["steps"]:
            if step["kind"] == "assert_sql" and step["id"] != "assert_new_tables_absent":
                check(step["id"],query(step["sql"]) is True)
        sys.exit(0)
    query("""
    CREATE person:owner CONTENT {name:'Synthetic owner',review_status:'approved',requires_human_review:false,retired:false,ref_rev:4};
    CREATE person:other CONTENT {name:'Synthetic other',review_status:'approved',requires_human_review:false,retired:false,ref_rev:2};
    CREATE ONLY type::record('identifier',['phone','+18105550101']) CONTENT {kind:'phone',normalized_value:'+18105550101',created_by:'registry_import',ref_rev:1};
    CREATE ONLY type::record('identifier',['phone','+18105550102']) CONTENT {kind:'phone',normalized_value:'+18105550102',created_by:'registry_import',ref_rev:1};
    RELATE identifier:['phone','+18105550101']->identifies->person:owner CONTENT {basis:'synthetic owner fixture',state:'confirmed'};
    RELATE identifier:['phone','+18105550102']->identifies->person:other CONTENT {basis:'synthetic other fixture',state:'confirmed'};
    CREATE device:primary CONTENT {native_key:'fixture primary',kind:'phone',third_party_device:false,ref_rev:1};
    RELATE person:other->holder_of->device:primary CONTENT {basis:'fixture primary'};
    CREATE run:one CONTENT {status:'completed',backup_holder:'katrina',tables:['katrina_sms_raw'],source_b2_version_id:'v-one',cell_id:'cell-one',own_lines_used_for_key:['+18105550101'],selected_threads:['+18105550102','+18105550103'],package_dir:'fixture-one/'};
    CREATE run:two CONTENT {status:'completed',backup_holder:'katrina',tables:['katrina_sms_raw'],source_b2_version_id:'v-two',cell_id:'cell-two',own_lines_used_for_key:['+18105550101'],selected_threads:['+18105550102','+18105550103'],package_dir:'fixture-two/'};
    CREATE katrina_sms_raw:a CONTENT {element:'sms',type:'2',date:'1700000000000',address:'+18105550102',body:'fixture sent',thread_key:'+18105550102',run:'one',runs:['one','two'],source_b2_version_id:'v-one'};
    CREATE katrina_sms_raw:b CONTENT {element:'sms',type:'1',date:'1700000001000',address:'+18105550103',body:'fixture received',thread_key:'+18105550103',run:'two',runs:['two'],source_b2_version_id:'v-two'};
    CREATE katrina_sms_raw:c CONTENT {element:'mms',msg_box:'2',date:'1700000002000',date_sent:'1700000002',address:'+18105550102',addrs:[{type:'137',address:'+18105550101'},{type:'151',address:'+18105550102'}],parts:[{seq:'0',ct:'text/plain',text:'fixture MMS'},{seq:'1',ct:'image/png',path:'attachments/fixture.png',bytes:3,sha256:'fixture-digest'}],thread_key:'+18105550102',run:'two',runs:['two'],source_b2_version_id:'v-two'};
    CREATE sms_raw:a CONTENT {element:'sms',type:'1',date:'1700000000000',address:'+18105550101',body:'unified fixture',thread_key:'+18105550102',run:'matt',runs:['matt']};
    CREATE ONLY type::record('thread',['sms','+18105550102']) CONTENT {platform:'sms',conversation_key:'+18105550102',is_group:false,counterparts:[person:owner]};
    LET $unified = fn::raw_to_message(sms_raw:a,[type::record('identifier',['phone','+18105550102'])],person:other,device:primary); INSERT INTO message $unified;
    """)
    check("owner and unresolved device",query("RETURN fn::katrina_run_context(run:one,'v-one').owner = person:owner AND fn::katrina_run_context(run:one,'v-one').device = NONE;") is True)
    query("RETURN fn::katrina_run_context(run:one,'bad');",fail="completed exact selected holder")
    query("RETURN fn::normalize_katrina_message_page(run:one,'v-one',['wrong'],NONE,1);",fail="explicit selected native thread")
    a=query("RETURN fn::normalize_katrina_message_page(run:one,'v-one',['+18105550102'],NONE,1);")
    check("page exact added and cursor",a["messages_added"]==1 and a["rows_seen"]==1 and "a" in str(a["next_after"]))
    checked=query("RETURN fn::normalize_katrina_message_page(run:two,'v-two',['+18105550102','+18105550103'],NONE,10);")
    check("overlapping raw identity idempotence",checked["messages_added"]==2 and checked["rows_seen"]==3 and checked["messages_present"]==3)
    check("source holder direction original pins",query("""RETURN count((SELECT VALUE id FROM katrina_message WHERE raw=katrina_sms_raw:a AND direction='sent' AND sender=person:owner AND recipients CONTAINS person:other AND source_run=run:one AND source_version='v-one' AND source_cell='cell-one' AND device=NONE))=1;"""))
    check("unresolved peer and received owner",query("""RETURN count((SELECT VALUE id FROM katrina_message WHERE raw=katrina_sms_raw:b AND direction='received' AND record::tb(sender)='identifier' AND recipients CONTAINS person:owner AND source_run=run:two AND source_version='v-two'))=1;"""))
    check("MMS native time and attachment pin",query("""RETURN count((SELECT VALUE id FROM katrina_message WHERE raw=katrina_sms_raw:c AND kind='mms' AND date_sent=d"2023-11-14T22:13:22Z" AND attachments[0].path='fixture-two/attachments/fixture.png' AND body='fixture MMS'))=1;"""))
    repeat=query("RETURN fn::normalize_katrina_message_page(run:two,'v-two',['+18105550102','+18105550103'],NONE,10);")
    check("repeat exact scope creates zero",repeat["messages_added"]==0 and repeat["messages_present"]==3)
    query("""BEGIN TRANSACTION; CREATE katrina_sms_raw:bad CONTENT {element:'sms',type:'1',date:'1700000003000',address:'+18105550103',body:'synthetic conflicting source',thread_key:'+18105550103',run:'two',runs:['two'],source_b2_version_id:'wrong-version'}; RETURN fn::normalize_katrina_message_page(run:two,'v-two',['+18105550103'],NONE,10); COMMIT TRANSACTION;""",fail="provenance conflict")
    check("native source conflict rolls back exact transaction",query("RETURN count((SELECT VALUE id FROM katrina_sms_raw))=3 AND count((SELECT VALUE id FROM katrina_message))=3;"))
    check("no raw/unified writes",query("RETURN count((SELECT VALUE id FROM sms_raw))=1 AND count((SELECT VALUE id FROM katrina_sms_raw))=3 AND count((SELECT VALUE id FROM message WHERE raw=sms_raw:a AND body='unified fixture'))=1 AND count((SELECT VALUE id FROM thread))=1;"))
    query("BEGIN TRANSACTION; CREATE katrina_message:bad CONTENT {source_kind:'screenshot_ocr',source_holder:person:owner,source_holder_revision:4,source_version:'fake',source_time_status:'ocr_unresolved',raw:katrina_sms_raw:a}; COMMIT TRANSACTION;",fail="OCR screenshot projection")
    check("invalid OCR did not persist",query("RETURN count((SELECT VALUE id FROM katrina_message))=3;"))
    print("ALL SYNTHETIC ASSERTIONS PASSED")
finally:
    subprocess.run(["sudo","docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
