#!/usr/bin/env python3
"""Publish a complete dated damage register from retained recovery evidence.

Inputs: frozen server recovery manifest, completed validation chunks and repair receipts.
Outputs: CSV/JSONL registers, a readable report and hash-verified publication receipt.
Effects: writes report artifacts under the existing Case Bible Code/wiki prefix only.
Choose for reporting observed damage; this never deduplicates originals or repairs source files.
Byline: Codex / GPT-6 / 2026-10-07.
"""
import asyncio
import collections
import csv
import hashlib
import io
import json
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.worker import Worker

ROOT = Path('/data/consignatio/restoration-audit-20261005')
WORK = ROOT / 'zero-candidate-manifest-20261007-exhaustive-run02'
OUT = ROOT / 'damage-report-20261007-run01'
REMOTE = 'b2native-full:salem-data/consignatio/casevault/Code/wiki'
BYLINE = 'Codex / GPT-6 / 2026-10-07'

def digest(data):
    """Hash exact report bytes; input bytes, output SHA-256, no effects; use for readback proof."""
    return hashlib.sha256(data).hexdigest()

def remote(*args):
    """Run a bounded report-only storage operation; arguments in, bytes out, requested B2 effects only."""
    p = subprocess.run(['rclone', *args], capture_output=True, timeout=300)
    if p.returncode:
        raise RuntimeError('Report storage operation failed: ' + args[0])
    return p.stdout

def identity(row):
    """Identify a recorded location, not an original; row in, source/path/size tuple out, no effects."""
    return row.get('source', ''), row.get('path', ''), int(row.get('size') or 0)

def save_jsonl(path, rows):
    """Save complete evidence rows; path and rows in, UTF-8 JSONL out; writes derived report only."""
    with path.open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')

def save_csv(path, rows, fields):
    """Save a human-readable register; rows and columns in, CSV out; writes derived report only."""
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in row.items()})

@activity.defn
async def build_report():
    """Freeze retained damage and recovery observations into complete report files.

    Inputs: fixed server evidence paths. Outputs: counts and report hashes.
    Effects: creates a new report directory; reads existing evidence without changing it.
    Choose before publication, so every reported recovery has a retained receipt.
    Byline: Codex / GPT-6 / 2026-10-07.
    """
    OUT.mkdir(parents=True, exist_ok=False)
    at = datetime.now(timezone.utc).isoformat()
    damages, prior, inventories = [], {}, []
    manifest = WORK / 'candidate_manifest.jsonl'
    for line in manifest.open():
        row = json.loads(line)
        kind = row.get('record_type')
        if kind == 'zero_quarantine_occurrence': damages.append(row)
        elif kind == 'previously_verified_repair': prior[identity(row)] = row
        elif kind == 'current_inventory_receipt': inventories.append(row)
    assert len(damages) == 20017
    assert len({identity(r) for r in damages}) == 20017
    results = collections.defaultdict(collections.Counter)
    leads = collections.defaultdict(list)
    counts, seen, checkpoints = collections.Counter(), set(), []
    for path in sorted(WORK.glob('validation-result-*.jsonl')):
        raw = path.read_bytes()
        checkpoints.append({'path': str(path), 'sha256': digest(raw)})
        for line in raw.splitlines():
            row = json.loads(line)
            cid = row['candidate_id']
            if cid in seen: continue
            seen.add(cid)
            status = row.get('status', 'unknown')
            counts[status] += 1
            for link in row.get('damage_rows', []):
                key = identity(link)
                results[key][status] += 1
                if row.get('recovery_eligible'): results[key]['source_qualified_candidate'] += 1
                if status == 'verified_good':
                    leads[key].append({k: row.get(k) for k in ['candidate_id', 'provider', 'bucket', 'key', 'object_version_id', 'sha256', 'recovery_eligible', 'source_context_matches']})
    register = []
    for n, row in enumerate(damages, 1):
        key = identity(row)
        previous = prior.get(key)
        counts_row = dict(results[key])
        state = 'previously_verified_repair' if previous else ('source_qualified_candidate_pending_placement' if counts_row.get('source_qualified_candidate') else ('good_alternate_identity_unproven' if counts_row.get('verified_good') else 'unresolved_search_in_progress'))
        register.append({**row, 'report_row': n, 'report_as_of_utc': at, 'recovery_status': state,
            'candidate_counts': counts_row, 'verified_good_candidates': counts_row.get('verified_good', 0),
            'zero_candidates': counts_row.get('all_zero_body_rejected', 0),
            'format_unresolved_candidates': counts_row.get('body_verified_format_unresolved', 0),
            'source_qualified_candidates': counts_row.get('source_qualified_candidate', 0),
            'prior_repair_evidence': previous, 'good_candidate_references': leads[key],
            'weak_path_size_group': digest(json.dumps([row['path'], row['size']], ensure_ascii=False).encode()),
            'original_identity': 'unresolved; zero-payload hashes do not identify original contents',
            'byline': BYLINE})
    assert sum(bool(r['prior_repair_evidence']) for r in register) == 91
    b2_path = Path('/data/consignatio/court-ready-20261001/copy/zero.tsv')
    b2 = list(csv.DictReader(io.StringIO(b2_path.read_text()), delimiter='\t'))
    assert len(b2) == 103
    repaired = {}
    repair_inputs = []
    for p in sorted(ROOT.glob('zero-repair-*/readback.json')):
        data = p.read_bytes(); repair_inputs.append({'path': str(p), 'sha256': digest(data)})
        for row in json.loads(data).get('rows', []):
            if row.get('status') == 'replacement_verified': repaired[row['dest_key']] = {**row, 'receipt': str(p), 'receipt_sha256': digest(data)}
    for row in b2:
        # The damaged original is src_key; dest_key is its retained quarantine location.
        proof = repaired.get(row['src_key'])
        row.update({'recovery_status': 'replacement_verified' if proof else 'unresolved_other_sources_not_exhausted', 'replacement_evidence': proof, 'report_as_of_utc': at, 'byline': BYLINE})
    save_jsonl(OUT/'damaged-files.jsonl', register)
    save_csv(OUT/'damaged-files.csv', register, ['report_row','source','scope','path','size','quarantined_to','integrity_status','integrity_reason','recovery_status','verified_good_candidates','zero_candidates','format_unresolved_candidates','source_qualified_candidates','source_id','b2_key','source_observation_recorded_at','native_hash_kind','native_hash','md5','prior_repair_evidence','weak_path_size_group','original_identity','report_as_of_utc','byline'])
    save_jsonl(OUT/'damaged-b2-originals.jsonl', b2)
    save_csv(OUT/'damaged-b2-originals.csv', b2, list(b2[0]))
    remote_latest = remote('cat','b2native-full:salem-data/consignatio/_system/lake/LATEST').decode().strip()
    summary = {'byline': BYLINE, 'as_of_utc': at, 'damaged_local_locations': len(register), 'local_sources':dict(collections.Counter(r['source'] for r in register)), 'weak_path_size_groups':len({(r['path'],r['size']) for r in register}), 'previously_verified_local_repairs':91, 'local_recovery_states':dict(collections.Counter(r['recovery_status'] for r in register)), 'b2_damaged_object_ledger':len(b2),'b2_verified_replacements_in_ledger':sum(r['replacement_evidence'] is not None for r in b2),'b2_states':dict(collections.Counter(r['recovery_status'] for r in b2)), 'unique_original_count':None,'permanently_irreplaceable_count':None,'candidate_validation_counts':dict(counts),'validated_unique_candidates':len(seen),'planned_candidates':74077,'snapshot_checkpoint_count':len(checkpoints),'lake_latest_observed':remote_latest,'scope':'All rows in the frozen known-zero manifest plus the separate 103-object B2 damage ledger; not a full corruption scan of every corpus file.'}
    evidence = {'byline':BYLINE,'manifest':{'path':str(manifest),'sha256':digest(manifest.read_bytes())},'b2_ledger':{'path':str(b2_path),'sha256':digest(b2_path.read_bytes())},'validation_checkpoints':checkpoints,'repair_inputs':repair_inputs,'inventory_receipts':inventories,'summary':summary}
    (OUT/'evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2))
    (OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    text = f'''---
title: Damaged files and recovery report
date: 2026-10-07
author: "{BYLINE}"
---
# Damaged files and recovery report

**Snapshot: {at}. This is a full list of the recorded damage population, not a claim that every file in every source has been checked. Recovery continues.**

## The full lists

- [All 20,017 damaged local file locations (CSV)](../assets/damage-report-20261007/damaged-files.csv)
- [Same complete list, including good-candidate references and prior repair evidence (JSONL)](../assets/damage-report-20261007/damaged-files.jsonl)
- [Separate 103 damaged B2 objects (CSV)](../assets/damage-report-20261007/damaged-b2-originals.csv)
- [B2 list with replacement proof (JSONL)](../assets/damage-report-20261007/damaged-b2-originals.jsonl)
- [Counts and exact snapshot time](../assets/damage-report-20261007/summary.json)
- [Input hashes, validation checkpoint hashes and inventory coverage receipts](../assets/damage-report-20261007/evidence.json)

## What the numbers mean

There are **20,017 recorded damaged local locations**: {json.dumps(summary['local_sources'])}. All are recorded as zero-filled and moved to quarantine in the manifest. **91 have prior verified local repair evidence**. The quarantine copies remain in the list because the original damage observation must survive a repair.

The separate B2 ledger contains **103 damaged object locations**, of which **{summary['b2_verified_replacements_in_ledger']} have replacement readbacks in the retained repair runs**. This historical ledger can overlap the local population. Do not add 103 to 20,017 and call that unique files; historical software binaries in this ledger are outside the current user-data recovery scope.

**Distinct lost originals: not established. Permanently irreplaceable originals: not established.** The 11,410 path-and-size groups are only possible correspondence groups. A matching filename or size is insufficient proof, and unrelated zero-filled files of equal size have identical damaged-content hashes.

At this snapshot, {len(seen):,} of 74,077 unique candidate copies have validation results: {json.dumps(dict(counts))}. A good candidate is not automatically a replacement: original identity, source context, export/package boundaries and placement readback must also pass. Source-qualified candidates are still pending placement unless a retained completed repair receipt says otherwise.

The original 60 held B2 keys had their available exact-key versions checked: 60 full payload bodies were all zero. That rules out those exact versions, not aliases, archives, other buckets or permanent recovery. Separately, an archive investigation found 88 format-good alternates and 14 video checks held by a runtime resource failure; none was source-qualified as a replacement in that batch. Runtime failure is not a corruption finding.

One previously reported F: scan location was not confirmed moved: `Disk Drill/Takeout/Google Photos/Fuck man\\uF028/IMG_5605.PNG` (1,664,871 bytes). It is outside the 20,017 moved-location count and requires reconciliation; it must not silently disappear from the outstanding work.

## How to read each row

`source` plus `path` identifies the observed location. `quarantined_to` records the retained damaged copy. `integrity_reason` records the finding. `recovery_status` distinguishes a proven prior repair, a source-qualified candidate awaiting placement, a good alternate without proven identity, and unresolved search. CSV candidate counts describe checks completed at this snapshot. JSONL retains candidate version IDs, hashes and references; evidence.json pins the input and validation receipts. A zero-payload hash identifies damaged bytes, not the missing original.

## Catalog, lake, lakehouse: you were right

Think of a warehouse and its inventory ledger. The files are the stock; the catalog is the ledger describing what is there, where it came from and what has been verified. A data lake is storage holding data. A catalog describes that data. A lakehouse combines object storage, organized table data, catalog metadata and query/processing tools. Several buckets can participate in one logical lakehouse; they do not need duplicate independent catalogs.

Here are our actual pieces:

| Piece | Actual location | Job |
|---|---|---|
| Original/raw files | B2 `salem-data/consignatio/vault/v1/`, R2 source buckets, local drives | Holds document, photo, message, recording and archive bytes |
| Organized Case Vault | B2 `salem-data/consignatio/casevault/` | Holds organized corpus units and this wiki |
| Working catalog | PostgreSQL `casebible.raw_duck` on ovh-files | Stores inventory, provenance and integrity/recovery observations |
| Current bucket listing | `raw_duck.bucket_objects_current` with inventory coverage receipts | Selects the current recorded generation per bucket; a listing is not a byte/format check |
| Catalog registry | `raw_duck.catalog_registry` | Describes tables, producers, scope and replacements |
| Published lake tables | B2 `salem-data/consignatio/_system/lake/<generation>/` | Parquet snapshots of catalog tables, with publication metadata |
| Search projection | Weaviate, populated through the appropriate indexing pipelines | Finds indexed content; it is not the inventory authority |
| Query engine | DuckDB | Reads, joins, filters and presents table data; it need not create another saved catalog |

**The confusing part is our naming:** the folder called `lake` publishes catalog data as Parquet. Those Parquet files contain table rows describing the corpus; they do not contain another full copy of every PDF, photograph or archive. The working PostgreSQL catalog and its Parquet publication are two representations of catalog information, with different observation/publication times.

The `LATEST` pointer read during report generation was `{remote_latest}`. This report does not certify that generation's entire publication or that it contains these newer recovery observations. The frozen recovery inputs include B2's complete whole-bucket listing at `2026-10-07T07:26:22.722468Z`; all joined listing receipts and their precise times/hashes are in evidence.json. A complete listing proves listing coverage, not that all listed bytes are healthy or that every D: original reached B2.

## What remains open

Finish candidate validation and source-qualified placement; retain copy/hash/format and catalog readbacks. Reconcile archive/member identity without merging separate export/account units. Reconcile the one unmoved F: observation. Establish original identities before giving a distinct-original loss count. Broader malformed, truncated or missing files require separate integrity observations: absence from this known-zero register is not proof of health. This report is a dated read-only projection of existing evidence, not another catalog or a corpus cleanup instruction.

_Byline: {BYLINE}._
'''
    (OUT/'damaged-files-20261007.md').write_text(text,encoding='utf-8')
    return summary

@activity.defn
async def publish_report():
    """Publish and independently hash-read every report file, then extend the existing wiki index.

    Inputs: completed fixed report directory. Outputs: per-file hashes and verification receipt.
    Effects: adds report assets and one index link; retains the old index and checks concurrent changes.
    Choose only after build_report has validated the full manifest row counts.
    Byline: Codex / GPT-6 / 2026-10-07.
    """
    index_key = REMOTE + '/INDEX.md'
    before = remote('cat', index_key)
    (OUT/'INDEX.before.md').write_bytes(before)
    entries = []
    names = ['damaged-files.csv','damaged-files.jsonl','damaged-b2-originals.csv','damaged-b2-originals.jsonl','summary.json','evidence.json','damaged-files-20261007.md']
    for name in names:
        path = OUT/name
        relative = 'receipts/'+name if name.endswith('.md') else 'assets/damage-report-20261007/'+name
        target = REMOTE+'/'+relative
        # A dated report must not overwrite an earlier report with different evidence.
        stat = subprocess.run(['rclone','lsjson','--stat',target],capture_output=True,timeout=120)
        if stat.returncode == 0:
            obj = json.loads(stat.stdout)
            if obj.get('IsDir') is False and remote('cat',target) != path.read_bytes():
                raise RuntimeError('Existing dated report differs: '+name)
        remote('copyto',str(path),target,'--immutable')
        readback = remote('cat',target)
        assert digest(readback) == digest(path.read_bytes())
        entries.append({'path':relative,'size':len(readback),'sha256':digest(readback),'verified':True})
    link = '\n- [Damaged files and recovery report — 2026-10-07](receipts/damaged-files-20261007.md)\n'
    if link.strip() not in before.decode('utf-8'):
        assert remote('cat',index_key) == before, 'Concurrent wiki INDEX change; report files are retained'
        after = before + link.encode()
        (OUT/'INDEX.after.md').write_bytes(after)
        remote('copyto',str(OUT/'INDEX.after.md'),index_key)
        assert remote('cat',index_key) == after
        entries.append({'path':'INDEX.md','sha256':digest(after),'prior_sha256':digest(before),'verified':True})
    receipt = {'byline':BYLINE,'at':datetime.now(timezone.utc).isoformat(),'remote_prefix':REMOTE,'files':entries}
    (OUT/'publication-readback.json').write_text(json.dumps(receipt,indent=2))
    return receipt

@workflow.defn
class DamageReport:
    """Track report build and publication separately; no inputs, receipts out, report-only effects."""
    @workflow.run
    async def run(self):
        """Build then publish; outputs summary and readback; choose for this fixed dated report."""
        summary = await workflow.execute_activity(build_report,start_to_close_timeout=timedelta(minutes=15))
        receipt = await workflow.execute_activity(publish_report,start_to_close_timeout=timedelta(minutes=20))
        return {'summary':summary,'publication':receipt}

async def main():
    """Run the fixed report workflow on ovh-files; outputs a receipt; starts a temporary SDK worker."""
    client = await Client.connect('100.91.190.107:7233')
    async with Worker(client,task_queue='damage-report-20261007-run01',workflows=[DamageReport],activities=[build_report,publish_report]):
        result = await client.execute_workflow(DamageReport.run,id='damage-report-20261007-run01',task_queue='damage-report-20261007-run01')
        print(json.dumps(result))

if __name__ == '__main__':
    asyncio.run(main())
