"""Preserve the complete R2 hash ledger through the existing preservation stages.

Inputs: frozen explicit manifest, hash-pinned existing stage driver and unique Temporal ID.
Outputs: source/body/version hashes, immutable B2 copies, independent readbacks and catalog receipts.
Side effects: private VPS caches, additive B2 copies and existing preservation-table inserts.
Choose for the all-account retirement ledger batch, avoiding a process per small source object.
Byline: Codex GPT-6 2026-10-07.
"""
import asyncio
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

DEST = 'consignatio/_system/source-preservation/r2/'
BUCKET = 'casebible-hash-ledger'
STAGES = ('bulk_sources', 'copy', 'verify_copies', 'record')
try:
    from temporalio import activity, workflow
    from temporalio.common import RetryPolicy
except ModuleNotFoundError:
    activity = workflow = None


if workflow is not None:
    @activity.defn(name='r2_hashledger_bulk_stage_20261007')
    async def stage_activity(args):
        """Execute one fixed ledger stage with heartbeats and cancel its own process when interrupted.

        Inputs: stage/directory. Outputs: stage JSON. Effects: stage-specific reads/copies/catalog writes.
        Choose within the finite ledger workflow.
        """
        proc = await asyncio.create_subprocess_exec(sys.executable, '-B', __file__, *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        task = asyncio.create_task(proc.communicate())
        try:
            while not task.done():
                activity.heartbeat(args[0])
                await asyncio.wait([task], timeout=10)
            out, err = await task
            if proc.returncode:
                raise RuntimeError(err.decode()[-3000:])
            return json.loads(out)
        except BaseException:
            if proc.returncode is None:
                proc.terminate()
            raise

    @workflow.defn(name='R2HashLedgerBulk20261007')
    class LedgerWorkflow:
        """Preserve the exact ledger through source hash, copy, independent verify and catalog readback.

        Inputs: frozen job directory. Outputs: four stage receipts. Effects: orchestration only.
        Choose for the complete hash-ledger bucket through the existing preservation stages.
        """
        @workflow.run
        async def run(self, directory):
            """Run the four fixed preservation stages sequentially with bounded Activity timeouts.

            Inputs: reviewed job directory. Outputs: stage-result list. Effects: declared by Activities.
            Choose after the explicit ledger scope and frozen driver have passed preflight.
            """
            results = []
            for name in STAGES:
                results.append(await workflow.execute_activity(stage_activity, [name, directory], start_to_close_timeout=timedelta(hours=18), heartbeat_timeout=timedelta(seconds=60), retry_policy=RetryPolicy(maximum_attempts=1)))
            return results


def guard_key(key):
    """Validate a relative ledger object key before local cache or bulk-manifest use.

    Inputs: source key. Outputs: unchanged key. Effects: none; use before file operations.
    """
    if not key or key.startswith('/') or '..' in key.split('/') or any(c in key for c in ('\n', '\r', '\x00', '\\')):
        raise ValueError('unsafe ledger key')
    return key


def run_logged(work, name, args):
    """Run one bounded bulk rclone operation and retain diagnostics without printing credentials.

    Inputs: job directory, log name, fixed argv. Outputs: completed process. Effects: argv-specific copies.
    Choose connection-reusing bulk operations rather than per-object subprocesses.
    """
    with (work / (name + '.log')).open('a') as log:
        subprocess.run(args, stdout=log, stderr=log, check=True)


def listing(work, name, remote):
    """Retain a complete metadata listing and reject duplicate relative object identities.

    Inputs: remote prefix and receipt name. Outputs: path-indexed metadata. Effects: metadata reads only.
    Choose for source bracketing and B2 native-version bracketing around independent readback.
    """
    target = work / (name + '.json')
    with target.open('w') as out, (work / (name + '.err')).open('w') as err:
        subprocess.run(['rclone', 'lsjson', '-R', '--files-only', '--hash', '--no-modtime', '--no-mimetype', '--fast-list', remote], stdout=out, stderr=err, check=True)
    rows = json.loads(target.read_text())
    result = {r['Path']: r for r in rows}
    if len(result) != len(rows):
        raise ValueError('duplicate listing keys')
    return result


def hash_local(path):
    """Hash every byte of a cached original with three independent digest algorithms.

    Inputs: exact local cache path. Outputs: size/SHA1/SHA256/MD5. Effects: local reads only.
    Choose after the bulk source download, and compare with independently downloaded B2 bytes.
    """
    hashes = {k: hashlib.new(k) for k in ('sha1', 'sha256', 'md5')}
    size = 0
    with path.open('rb') as f:
        while chunk := f.read(1024 * 1024):
            size += len(chunk)
            for h in hashes.values():
                h.update(chunk)
    return {'size': size, **{k: h.hexdigest() for k, h in hashes.items()}}


def load_base(work):
    """Load the frozen existing preservation driver only after its configured SHA256 matches.

    Inputs: scope.json and base-stage.py. Outputs: existing stage module. Effects: no remote changes.
    Choose reuse of approved copy/readback/catalog stages over a new transport or catalog.
    """
    scope = json.loads((work / 'scope.json').read_text())
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != scope['driver_sha256']:
        raise ValueError('frozen bulk driver changed')
    path = work / 'base-stage.py'
    if hashlib.sha256(path.read_bytes()).hexdigest() != scope['base_sha256']:
        raise ValueError('frozen existing driver changed')
    spec = importlib.util.spec_from_file_location('frozen_preservation', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.DEST = DEST
    return module


def execute(stage, directory):
    """Extend the existing pipeline with bulk source hashing and bounded catalog transactions.

    Inputs: one allowlisted stage and frozen job directory. Outputs: retained stage receipt.
    Effects: source reads, immutable copies/readbacks or additive catalog inserts according to stage.
    Choose only for the exact 338845-object hash-ledger batch; no corpus filtering applies.
    """
    work = Path(directory)
    base = load_base(work)
    rows = json.loads((work / 'manifest.json').read_text())
    if len(rows) != 338845 or sum(r['size'] for r in rows) != 411460963 or len({r['key'] for r in rows}) != len(rows):
        raise ValueError('ledger scope cardinality changed')
    for r in rows:
        if r['bucket'] != BUCKET or r['b2_key'] is not None:
            raise ValueError('invalid explicit ledger scope')
        guard_key(r['key'])
    if stage == 'bulk_sources':
        scope_config = json.loads((work / 'scope.json').read_text())
        previous_listing_sha = scope_config.get('reuse_source_before_sha256')
        if previous_listing_sha:
            path = work / 'source-before.json'
            if hashlib.file_digest(path.open('rb'), 'sha256').hexdigest() != previous_listing_sha:
                raise ValueError('completed source listing changed')
            listing_rows = json.loads(path.read_text())
            before = {r['Path']: r for r in listing_rows}
            if len(before) != len(listing_rows):
                raise ValueError('duplicate source listing identities')
        else:
            before = listing(work, 'source-before', 'r2:' + BUCKET)
        if set(before) != {r['key'] for r in rows}:
            raise ValueError('source membership changed')
        files = work / ('copy-' + BUCKET + '.files')
        files.write_text(''.join(r['key'] + '\n' for r in rows))
        cache = work / 'source-cache'
        run_logged(work, 'source-download', ['rclone', 'copy', 'r2:' + BUCKET, str(cache), '--files-from-raw', str(files), '--no-traverse', '--immutable', '--transfers', '16', '--checkers', '32', '--retries', '2', '--stats', '30s'])
        after = listing(work, 'source-after', 'r2:' + BUCKET)
        if before != after:
            raise ValueError('source metadata changed across body download')
        for r in rows:
            observed = hash_local(cache / r['key'])
            meta = before[r['key']]
            if observed['size'] != r['size'] or (r['md5'] and observed['md5'] != r['md5']) or meta['Size'] != r['size']:
                raise ValueError('source bytes differ from frozen inventory')
            native_md5 = meta.get('Hashes', {}).get('md5')
            if native_md5 and native_md5 != observed['md5']:
                raise ValueError('source metadata MD5 differs from full-body digest')
            r.update(observed=observed, source_sha1=observed['sha1'], source_sha256=observed['sha256'], source_metadata_before=meta, source_metadata_after=after[r['key']])
        (work / 'source-hashes.json').write_text(json.dumps(rows, ensure_ascii=False))
        result = {'objects': len(rows), 'bytes': 411460963, 'source_metadata_stable': True}
    elif stage == 'copy':
        result = base.run_stage('copy', directory)
    elif stage == 'verify_copies':
        remote = 'b2native-full:salem-data/' + DEST + BUCKET
        before = listing(work, 'b2-before-readback', remote)
        result = base.run_stage('verify_copies', directory)
        after = listing(work, 'b2-after-readback', remote)
        verified = json.loads((work / 'verified-copies.json').read_text())
        for r in verified:
            first, last = before.get(r['key']), after.get(r['key'])
            if not first or not first.get('ID') or not last or first['ID'] != last.get('ID') or first['Size'] != r['size'] or last['Size'] != r['size']:
                raise ValueError('destination native version changed or unavailable')
            r.update(b2_object_version_id=first['ID'], b2_version_before=first, b2_version_after=last, hash_observation_kind='bulk_full_body_version_bound')
        (work / 'verified-copies.json').write_text(json.dumps(verified, ensure_ascii=False))
        result['version_bound_objects'] = len(verified)
    elif stage == 'record':
        verified = json.loads((work / 'verified-copies.json').read_text())
        completed = 0
        for start in range(0, len(verified), 1000):
            batch = work / 'catalog-batches' / f'{start:06d}'
            batch.mkdir(parents=True, exist_ok=True)
            (batch / 'verified-copies.json').write_text(json.dumps(verified[start:start+1000], ensure_ascii=False))
            (batch / 'workflow-id.txt').write_text((work / 'workflow-id.txt').read_text())
            completed += base.run_stage('record', str(batch))['catalog_verified']
        if completed != len(verified):
            raise ValueError('catalog readback cardinality differs')
        result = {'catalog_verified': completed, 'transactions': (completed + 999) // 1000}
    else:
        raise ValueError('unknown stage')
    result.update(stage=stage, byline='Codex GPT-6 2026-10-07')
    (work / (stage + '.json')).write_text(json.dumps(result, indent=2))
    return result


async def temporal(directory, workflow_id):
    """Run the four existing preservation responsibilities as tracked, heartbeat-enabled Activities.

    Inputs: job directory and unique workflow ID. Outputs: launch and terminal history receipts.
    Effects: temporary worker and the declared stage effects; no recurring service or source deletion.
    Choose for the authorized VPS bulk preservation batch after fixture tests pass.
    """
    from temporalio.client import Client
    from temporalio.worker import Worker, UnsandboxedWorkflowRunner

    client = await Client.connect('100.91.190.107:7233')
    queue = 'r2-hashledger-bulk-20261007'
    async with Worker(client, task_queue=queue, workflows=[LedgerWorkflow], activities=[stage_activity], workflow_runner=UnsandboxedWorkflowRunner()):
        work = Path(directory)
        (work / 'workflow-id.txt').write_text(workflow_id)
        handle = await client.start_workflow(LedgerWorkflow.run, directory, id=workflow_id, task_queue=queue)
        receipt = {'workflow_id': handle.id, 'run_id': handle.first_execution_run_id, 'destination_prefix': DEST + BUCKET + '/', 'objects': 338845, 'bytes': 411460963, 'byline': 'Codex GPT-6 2026-10-07'}
        (work / 'launch.json').write_text(json.dumps(receipt, indent=2))
        print(json.dumps(receipt), flush=True)
        receipt['results'] = await handle.result()
        (work / 'temporal-receipt.json').write_text(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    if sys.argv[1] == 'temporal':
        asyncio.run(temporal(*sys.argv[2:]))
    else:
        print(json.dumps(execute(*sys.argv[1:])))
