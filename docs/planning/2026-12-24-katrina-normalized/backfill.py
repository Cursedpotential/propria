"""Owner-authorized bounded historical projection; execute on existing Linode runtime host.

Use the existing authenticated platform API container's configured analysis SDK.
No source contents leave the host. This operator is intentionally separate from
schema migration, future import hooks and provider analysis.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

CONTAINER = "propria-platform-api"
QUERY_RUNNER = r"""
import asyncio,json,sys
from server.api.sms_routes import _analysis_config
from server.analysis.surreal_client import query_sdk_async
async def main():
    req=json.load(sys.stdin)
    cfg=_analysis_config()
    assert cfg.namespace=='analysis' and cfg.database=='main'
    values=await query_sdk_async(req['sql'],config=cfg,variables=req.get('variables',{}),timeout=60.0)
    payloads=[v for v in values if isinstance(v,str)]
    assert len(payloads)==1
    print(payloads[0])
asyncio.run(main())
"""
SCOPE = """
LET $runs = SELECT record::id(id) AS key,source_b2_version_id AS version,cell_id AS cell,created_at AS created,
    array::len(selected_threads) AS key_count,crypto::sha256(encoding::json::encode(selected_threads)) AS key_sha
    FROM run WHERE backup_holder='katrina' AND tables=['katrina_sms_raw'] AND status='completed' ORDER BY created,key;
RETURN encoding::json::encode($runs);
"""
PAGE = """
BEGIN TRANSACTION;
LET $r=type::record('run',$key);
IF $r.source_b2_version_id!=$version OR $r.cell_id!=$cell OR crypto::sha256(encoding::json::encode($r.selected_threads))!=$key_sha { THROW 'accepted source scope changed'; };
LET $c=IF $cursor=NONE OR $cursor=NULL { NONE } ELSE { type::record('katrina_sms_raw',$cursor) };
LET $receipt=fn::normalize_katrina_message_page($r,$version,$r.selected_threads,$c,$limit);
RETURN encoding::json::encode({seen:$receipt.rows_seen,added:$receipt.messages_added,present:$receipt.messages_present,cursor:IF $receipt.next_after=NONE { NONE } ELSE { record::id($receipt.next_after) }});
COMMIT TRANSACTION;
"""
VERIFY = """
LET $raw=(SELECT VALUE id FROM katrina_sms_raw);
LET $native=(SELECT VALUE raw FROM katrina_message WHERE source_kind='native_sms');
LET $exact=(SELECT VALUE count() FROM katrina_message WHERE source_kind='native_sms' AND raw.run=record::id(source_run) AND source_run.source_b2_version_id=source_version AND source_run.cell_id=source_cell GROUP ALL)[0];
LET $unknown=(SELECT VALUE count() FROM katrina_message WHERE device=NONE AND device_revision=NONE GROUP ALL)[0];
LET $direction=(SELECT VALUE count() FROM katrina_message WHERE (direction='sent' AND sender=source_holder) OR (direction='received' AND recipients CONTAINS source_holder) GROUP ALL)[0];
LET $native_direction=(SELECT VALUE count() FROM katrina_message WHERE direction=fn::sbr_direction(IF raw.element='mms' {raw.msg_box} ELSE {raw.type}) GROUP ALL)[0];
LET $exceptions=SELECT *,fn::raw_to_message(raw,own_lines,source_holder,device) AS native FROM katrina_message WHERE NOT ((direction='sent' AND sender=source_holder) OR (direction='received' AND recipients CONTAINS source_holder));
LET $canonical_exceptions=array::len($exceptions.filter(|$r| $r.direction=$r.native.direction AND $r.sender=$r.native.sender AND $r.recipients=$r.native.recipients));
RETURN encoding::json::encode({raw_count:array::len($raw),native_count:array::len($native),unique_native:array::len(array::distinct($native)),missing_or_extra:array::len(array::difference($raw,$native)),pin_exact:$exact,device_unknown:$unknown,direction_holder_consistent:$direction,native_direction_exact:$native_direction,canonical_exceptions:$canonical_exceptions,threads:(SELECT VALUE count() FROM katrina_thread GROUP ALL)[0],unified:(SELECT VALUE count() FROM message GROUP ALL)[0]});
"""


def query(sql, **variables):
    result = subprocess.run(
        ["docker","exec","-i",CONTAINER,"python3","-c",QUERY_RUNNER],
        input=json.dumps({"sql":sql,"variables":variables}),text=True,
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=75,check=True
    )
    return json.loads(result.stdout)


def save(path, value):
    pending=path.with_suffix(".part")
    with pending.open("w",encoding="utf-8") as stream:
        json.dump(value,stream)
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(path)


def mem_available_mib():
    for row in Path("/proc/meminfo").read_text().splitlines():
        if row.startswith("MemAvailable:"):
            return int(row.split()[1])//1024
    raise RuntimeError("MemAvailable missing")


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--dir",type=Path,required=True)
    ap.add_argument("--expected-native",type=int,required=True)
    ap.add_argument("--expected-memberships",type=int,required=True)
    ap.add_argument("--expected-threads",type=int,required=True)
    ap.add_argument("--expected-scope-sha",required=True)
    ap.add_argument("--expected-unified",type=int,required=True)
    ap.add_argument("--min-host-mib",type=int,default=1000)
    ap.add_argument("--limit",type=int,default=256,choices=(128,256,512))
    args=ap.parse_args()
    os.umask(0o077)
    directory=args.dir.resolve()
    directory.mkdir(parents=True,exist_ok=True)
    checkpoint=directory/"checkpoint.json"
    scope=query(SCOPE)
    if len(scope)!=2 or any(not row["version"] or not row["cell"] or not row["created"] or row["key_count"]<=0 for row in scope):
        raise RuntimeError("unexpected accepted run scope")
    scope_sha=hashlib.sha256(json.dumps(scope,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if scope_sha!=args.expected_scope_sha:
        raise RuntimeError("accepted run scope differs from approved snapshot")
    state=json.loads(checkpoint.read_text()) if checkpoint.exists() else {"scope_sha":scope_sha,"run":0,"cursor":None,"pages":0,"seen":0,"added":0,"present":0}
    if state["scope_sha"]!=scope_sha:
        raise RuntimeError("accepted run scope changed since checkpoint")
    while state["run"]<len(scope):
        if (directory/"PAUSE").exists():
            save(checkpoint,state)
            print("PAUSED settled=0",flush=True)
            return
        memory=mem_available_mib()
        if memory<args.min_host_mib:
            save(checkpoint,state)
            print(f"PAUSED host_mem_mib={memory} settled=0",flush=True)
            return
        run=scope[state["run"]]
        started=time.monotonic()
        receipt=query(PAGE,key=run["key"],version=run["version"],cell=run["cell"],key_sha=run["key_sha"],cursor=state["cursor"],limit=args.limit)
        elapsed=time.monotonic()-started
        seen,added,present=(receipt[k] for k in ("seen","added","present"))
        if not (0<=added<=seen<=args.limit and present==seen) or (seen==args.limit and receipt["cursor"] is None):
            raise RuntimeError("page receipt mismatch")
        state["pages"]+=1
        state["seen"]+=seen
        state["added"]+=added
        state["present"]+=present
        previous=state["cursor"]
        state["cursor"]=receipt["cursor"]
        if state["cursor"] is None:
            state["run"]+=1
        elif state["cursor"]==previous:
            raise RuntimeError("cursor did not advance")
        save(checkpoint,state)
        print(f"page={state['pages']} run={state['run']+1} seen={seen} added={added} present={present} total_seen={state['seen']} total_added={state['added']} seconds={elapsed:.2f} host_mem_mib={memory}",flush=True)
        if elapsed>30:
            print("PAUSED page latency threshold; settled=0",flush=True)
            return
        time.sleep(1)
    verification=query(VERIFY)
    print("FINAL",json.dumps(verification,sort_keys=True),flush=True)
    save(directory/"verification.json",verification)
    assert verification["raw_count"]==verification["native_count"]==verification["unique_native"]==verification["pin_exact"]==args.expected_native
    assert verification["missing_or_extra"]==0 and verification["unified"]==args.expected_unified
    assert verification["device_unknown"]==args.expected_native and verification["native_direction_exact"]==args.expected_native
    assert verification["direction_holder_consistent"]+verification["canonical_exceptions"]==args.expected_native
    assert verification["threads"]==args.expected_threads and state["seen"]==args.expected_memberships

if __name__=="__main__":
    main()
