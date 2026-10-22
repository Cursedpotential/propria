#!/usr/bin/env python3
"""Reconcile historical D/F quarantine receipts into the live catalog through three Temporal Activities.

Inputs: retained move ledgers in the job directory and the existing Case Bible PostgreSQL container.
Outputs: normalized ledger, before/after counts, guarded SQL and a Temporal execution receipt.
Side effects: insert missing historical occurrences and append quarantine audit records; no source files move.
Choose this bounded repair for the missing F entries, rather than re-running filesystem quarantine.
Byline: Codex · GPT-6 · 2026-10-06.
"""
import asyncio
import csv
import hashlib
import io
import json
import subprocess
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path

EXPECTED = {"local/D-Backup": 10811, "local/F-case": 41, "local/F-Disk-Drill": 9165}
FILES = ["dbackup-quarantine-20261002.tsv", "20260913-124140-F-local-quarantine-APPLY.jsonl", "20260913-124716-F-local-quarantine-APPLY.jsonl"]


def normalize(work):
    """Validate move receipts and produce provenance-bearing rows without reading source payloads.

    Inputs: job directory; outputs: normalized rows and receipt hashes; effects: none.
    Choose for historical move evidence, not proof of current filesystem availability.
    """
    rows, seen, hashes = [], set(), {}
    bs = chr(92)
    roots = [("D:" + bs + "Backup" + bs, "local/D-Backup"), ("F:" + bs + "case" + bs, "local/F-case"), ("F:" + bs + "Disk Drill" + bs, "local/F-Disk-Drill")]
    for name in FILES:
        raw = (work / name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        if name.endswith(".tsv"):
            records = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter="\t")
        else:
            records = (json.loads(line) for line in raw.decode("utf-8-sig").splitlines())
        for line, r in enumerate(records, 2 if name.endswith(".tsv") else 1):
            if name.endswith(".tsv"):
                if (r["result"], r["post_check"], r["verified_zero"]) != ("moved", "ok", "yes"):
                    raise ValueError("unverified D receipt")
                src, dst, at = r["source"], r["dest"], "2026-10-02"
            else:
                if r["decision"] != "moved":
                    continue
                src, dst, at = r["src"], r["dst"], r["time"]
            root, source = next((root, source) for root, source in roots if src.startswith(root))
            rel = src[len(root):].replace(bs, "/")
            if ".." in rel.split("/") or not rel or int(r["size"]) <= 0:
                raise ValueError("invalid receipt path or size")
            target = ("D:" + bs + "Backup" + bs + "_quarantine_zero_filled" + bs + rel.replace("/", bs)) if source == "local/D-Backup" else ("F:" + bs + "_quarantine_zero_filled" + bs + ("case" if source == "local/F-case" else "Disk Drill") + bs + rel.replace("/", bs))
            if dst != target or (source, rel) in seen:
                raise ValueError("ambiguous destination or duplicate receipt")
            seen.add((source, rel))
            ledger = name if name.endswith(".tsv") else "dbackup/" + name
            rows.append([source, rel, int(r["size"]), dst, at, ledger, hashes[name], line])
    if dict(Counter(r[0] for r in rows)) != EXPECTED:
        raise ValueError("receipt counts differ from reviewed scope")
    return rows, hashes


def pg(sql):
    """Execute guarded job SQL using the existing container's local PostgreSQL socket.

    Inputs: SQL; outputs: psql text; effects: only those explicitly in SQL.
    Choose on ovh-files to avoid copying database credentials into this job.
    """
    names = subprocess.check_output(["docker", "ps", "--format", "{{.Names}}"], text=True).splitlines()
    matches = [n for n in names if n.startswith("casebible-pg-")]
    if len(matches) != 1:
        raise ValueError("expected exactly one Case Bible container")
    p = subprocess.run(["docker", "exec", "-i", matches[0], "psql", "-U", "postgres", "-d", "casebible", "-X", "-v", "ON_ERROR_STOP=1"], input=sql, text=True, capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr)
    return p.stdout


def sql_for(rows, stage):
    """Build a transaction that validates, applies or independently verifies exact receipt identities.

    Inputs: normalized rows, fixed stage; outputs: SQL; effects: none until executed.
    Choose exact source/path/size reconciliation; never infer identity from filename alone.
    """
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    sql = "BEGIN; SET LOCAL lock_timeout='15s'; SET LOCAL statement_timeout='180s'; SET LOCAL enable_nestloop=off;\n"
    if stage == "apply":
        sql += "LOCK TABLE raw_duck.source_occurrences IN SHARE ROW EXCLUSIVE MODE;\n"
    sql += "CREATE TEMP TABLE led(source text,path text,size bigint,dest text,at text,ledger text,sha256 text,line integer);\nCOPY led FROM STDIN WITH (FORMAT csv);\n" + buf.getvalue() + "\\.\n"
    sql += "ANALYZE led;\n"
    sql += """
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM led l JOIN raw_duck.source_occurrences o ON o.source=l.source AND o.scope='' AND o.path=l.path WHERE o.size<>l.size OR (o.integrity_status IS NOT NULL AND o.integrity_status NOT IN ('moved_to_quarantine','zero_filled')) OR (o.metadata ? 'quarantined_to' AND o.metadata->>'quarantined_to'<>l.dest)) THEN RAISE EXCEPTION 'conflicting catalog occurrence'; END IF;
 IF EXISTS(SELECT 1 FROM led l JOIN raw_duck.source_occurrences o ON o.source=l.source AND o.scope='' AND lower(o.path)=lower(l.path) WHERE o.path<>l.path) THEN RAISE EXCEPTION 'case ambiguous path'; END IF;
 IF EXISTS(SELECT 1 FROM led l LEFT JOIN raw_duck.source_occurrences o ON o.source=l.source AND o.scope='' AND o.path=l.path WHERE l.source='local/D-Backup' AND (o.path IS NULL OR o.integrity_status IS DISTINCT FROM 'moved_to_quarantine' OR o.metadata->>'quarantined_to' IS DISTINCT FROM l.dest)) THEN RAISE EXCEPTION 'D pre-existing move records differ'; END IF;
END $$;
SELECT l.source,count(*) AS receipts,count(o.path) AS catalog_rows,count(o.path) FILTER(WHERE o.integrity_status='moved_to_quarantine' AND o.metadata->>'quarantined_to'=l.dest) AS recorded_moves FROM led l LEFT JOIN raw_duck.source_occurrences o ON o.source=l.source AND o.scope='' AND o.path=l.path GROUP BY l.source ORDER BY l.source;
"""
    if stage == "apply":
        sql += """
CREATE TEMP TABLE preserved AS SELECT o.* FROM raw_duck.source_occurrences o JOIN led l ON o.source=l.source AND o.scope='' AND o.path=l.path;
INSERT INTO raw_duck.source_occurrences(source,scope,path,size,source_id,disposition,integrity_status,integrity_reason,metadata)
SELECT l.source,'',l.path,l.size,'','quarantined','moved_to_quarantine','all_zero_payload',jsonb_build_object('quarantined_to',l.dest,'quarantined_at',l.at,'ledger',l.ledger,'ledger_sha256',l.sha256,'ledger_line',l.line,'observation_basis','verified historical move receipt; current filesystem availability not rescanned') FROM led l WHERE l.source<>'local/D-Backup' AND NOT EXISTS(SELECT 1 FROM raw_duck.source_occurrences o WHERE o.source=l.source AND o.scope='' AND o.path=l.path);
UPDATE raw_duck.source_occurrences o SET integrity_status='moved_to_quarantine',integrity_reason='all_zero_payload',metadata=coalesce(o.metadata,'{}'::jsonb)||jsonb_build_object('quarantined_to',l.dest,'quarantined_at',l.at,'ledger',l.ledger,'ledger_sha256',l.sha256,'ledger_line',l.line,'observation_basis','verified historical move receipt; current filesystem availability not rescanned') FROM led l WHERE l.source<>'local/D-Backup' AND o.source=l.source AND o.scope='' AND o.path=l.path AND (o.integrity_status IS DISTINCT FROM 'moved_to_quarantine' OR o.metadata->>'ledger_sha256' IS DISTINCT FROM l.sha256);
INSERT INTO raw_duck.integrity_hold(catalog,bucket,path,size,status,reason,detector)
SELECT 'raw_duck.source_occurrences',l.source,l.path,l.size,'moved_to_quarantine','all_zero_payload','quarantine-catalog-reconcile-20261006 ledger sha256='||l.sha256||' line='||l.line FROM led l WHERE NOT EXISTS(SELECT 1 FROM raw_duck.integrity_hold h WHERE h.catalog='raw_duck.source_occurrences' AND h.bucket=l.source AND h.path=l.path AND h.status='moved_to_quarantine');
DO $$ BEGIN IF EXISTS(SELECT 1 FROM preserved p JOIN raw_duck.source_occurrences o USING(source,scope,path,source_id) WHERE (to_jsonb(p)-ARRAY['metadata','integrity_status','integrity_reason']) IS DISTINCT FROM (to_jsonb(o)-ARRAY['metadata','integrity_status','integrity_reason'])) THEN RAISE EXCEPTION 'original occurrence fields changed'; END IF; END $$;
"""
    if stage in ("apply", "verify"):
        sql += """
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM led l WHERE NOT EXISTS(SELECT 1 FROM raw_duck.source_occurrences o WHERE o.source=l.source AND o.scope='' AND o.path=l.path AND o.size=l.size AND o.integrity_status='moved_to_quarantine' AND o.integrity_reason='all_zero_payload' AND o.metadata->>'quarantined_to'=l.dest)) THEN RAISE EXCEPTION 'missing quarantine occurrence'; END IF;
 IF EXISTS(SELECT 1 FROM led l WHERE NOT EXISTS(SELECT 1 FROM raw_duck.integrity_hold h WHERE h.catalog='raw_duck.source_occurrences' AND h.bucket=l.source AND h.path=l.path AND h.status='moved_to_quarantine' AND h.size=l.size)) THEN RAISE EXCEPTION 'missing quarantine audit'; END IF;
END $$;
SELECT source,count(*) AS moved FROM raw_duck.source_occurrences WHERE integrity_status='moved_to_quarantine' AND source IN('local/D-Backup','local/F-case','local/F-Disk-Drill') GROUP BY source ORDER BY source;
"""
    return sql + ("COMMIT;\n" if stage == "apply" else "ROLLBACK;\n")


def run_stage(stage, directory):
    """Run one fixed reconciliation stage and retain its input hashes and database proof.

    Inputs: prepare/apply/verify, job path; outputs: stage JSON/log; effects: apply alone writes catalog.
    Choose as a Temporal Activity subprocess so failures retain bounded diagnostic artifacts.
    """
    if stage not in ("prepare", "apply", "verify"):
        raise ValueError("unknown stage")
    work = Path(directory)
    rows, hashes = normalize(work)
    if stage != "prepare" and hashes != json.loads((work / "prepare.json").read_text())["ledger_sha256"]:
        raise ValueError("receipt changed after preparation")
    sql = sql_for(rows, stage)
    (work / (stage + ".sql")).write_text(sql)
    output = pg(sql)
    (work / (stage + ".log")).write_text(output)
    result = {"stage": stage, "counts": EXPECTED, "ledger_sha256": hashes, "historical_F_scan": 9207, "verified_F_moves": 9206, "unreceipted_F_gap": 1, "byline": "Codex GPT-6 2026-10-06"}
    (work / (stage + ".json")).write_text(json.dumps(result, indent=2))
    return result


from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy
from temporalio.worker import Worker, UnsandboxedWorkflowRunner

@activity.defn(name="quarantine_catalog_stage_20261006")
async def stage(args: list[str]) -> dict:
    """Execute a fixed stage subprocess; input stage/path, output receipt, apply writes catalog only."""
    proc = await asyncio.create_subprocess_exec(sys.executable, __file__, args[0], args[1], stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    task = asyncio.create_task(proc.communicate())
    while not task.done():
        activity.heartbeat(args[0])
        await asyncio.wait([task], timeout=10)
    out, err = await task
    if proc.returncode:
        raise RuntimeError(err.decode())
    return json.loads(out)

@workflow.defn(name="QuarantineCatalogReconcile20261006")
class Reconcile:
    """Track ordered repair stages; input job path, output stage receipts, apply mutates catalog."""
    @workflow.run
    async def run(self, directory: str) -> list[dict]:
        """Run three bounded Activities in order; use for receipt-driven quarantine metadata repair."""
        result = []
        for name in ("prepare", "apply", "verify"):
            result.append(await workflow.execute_activity("quarantine_catalog_stage_20261006", [name, directory], start_to_close_timeout=timedelta(minutes=10), heartbeat_timeout=timedelta(seconds=60), retry_policy=RetryPolicy(maximum_attempts=1)))
        return result



async def temporal_run(directory, workflow_id):
    """Execute preparation, catalog mutation and independent readback as separate tracked Activities.

    Inputs: job path and unique workflow ID; outputs: workflow history receipt; effects: bounded catalog repair.
    Choose instead of an untracked SSH mutation; retries are disabled to expose conflicts explicitly.
    """
    client = await Client.connect("100.91.190.107:7233")
    async with Worker(client, task_queue="quarantine-catalog-20261006", workflows=[Reconcile], activities=[stage], workflow_runner=UnsandboxedWorkflowRunner()):
        handle = await client.start_workflow(Reconcile.run, directory, id=workflow_id, task_queue="quarantine-catalog-20261006")
        result = await handle.result()
        history = await handle.fetch_history()
        from temporalio.api.enums.v1 import EventType
        counts = Counter(EventType.Name(e.event_type) for e in history.events)
        receipt = {"workflow_id": workflow_id, "run_id": handle.first_execution_run_id, "events": dict(counts), "results": result, "byline": "Codex GPT-6 2026-10-06"}
        Path(directory, "temporal-receipt.json").write_text(json.dumps(receipt, indent=2))
        print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    if sys.argv[1] == "temporal":
        asyncio.run(temporal_run(sys.argv[2], sys.argv[3]))
    else:
        print(json.dumps(run_stage(sys.argv[1], sys.argv[2])))
