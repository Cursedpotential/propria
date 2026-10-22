"""Run the existing source-bound B2 repair stages against a frozen server driver.

Inputs: private work directory, driver SHA256 and unique workflow ID.
Outputs: stage receipts and independent Temporal terminal history receipt.
Effects: temporary VPS worker; existing stages may restore absent damaged keys.
Choose for the October 7 HEIF follow-up without replacing earlier as-run drivers.
Byline: Codex / GPT-6 / 2026-10-07.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
from datetime import timedelta

from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy
from temporalio.worker import Worker, UnsandboxedWorkflowRunner

ROOT = Path('/data/consignatio/restoration-audit-20261005')


async def stage(args, name):
    """Execute one frozen sibling stage and heartbeat its bounded process state.

    Inputs: work path, source hash and allowlisted stage. Outputs: receipt path.
    Effects: stage-specific reads/copies, retained logs; cancellation stops own child.
    Choose inside this workflow; no arbitrary command or unpinned driver executes.
    """
    work = Path(args['work']).resolve()
    if work.parent != ROOT or not work.name.startswith('zero-repair-'):
        raise ValueError('invalid_work_directory')
    filename = ('restoration_b2_history_20261007.py' if args.get('operation') == 'history' else
                'restoration_zero_catalog_20261006.py' if args.get('operation') == 'catalog'
                else 'restoration_zero_repair_20261006.py')
    driver = work / filename
    if hashlib.sha256(driver.read_bytes()).hexdigest() != args['driver_sha256']:
        raise ValueError('driver_changed')
    info = activity.info()
    log_path = work / (name + '.activity.log')
    with log_path.open('x', encoding='utf-8') as log:
        log.write(json.dumps({'workflow': info.workflow_id, 'run': info.workflow_run_id,
                              'activity': info.activity_id, 'attempt': info.attempt,
                              'stage': name, 'host': 'ovh-files'}) + '\n')
        log.flush()
        proc = subprocess.Popen(['python3', '-B', str(driver), name, '--work', str(work)],
                                stdout=log, stderr=log, env=os.environ.copy())
        try:
            while proc.poll() is None:
                activity.heartbeat({'stage': name, 'pid': proc.pid})
                await asyncio.sleep(5)
            if proc.returncode:
                raise RuntimeError(f'{name} exited {proc.returncode}; retained log {log_path}')
        except BaseException:
            if proc.poll() is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(asyncio.to_thread(proc.wait), 30)
                except asyncio.TimeoutError:
                    proc.kill()
            raise
    return str(log_path)


@activity.defn(name='restoration_b2_scope_20261007')
async def scope(args):
    """Pin the remaining damaged placements and source-bound candidate observations.

    Inputs: frozen run configuration. Outputs: scope receipt and Activity log.
    Effects: metadata reads and derived receipt writes. Choose before validation.
    """
    return await stage(args, 'scope')


@activity.defn(name='restoration_b2_validate_20261007')
async def validate(args):
    """Validate exact candidate bodies and supported formats, including HEIF.

    Inputs: scope pins. Outputs: per-version validation evidence and Activity log.
    Effects: VPS body reads and derived writes. Choose before repair selection.
    """
    return await stage(args, 'validate')


@activity.defn(name='restoration_b2_select_20261007')
async def select(args):
    """Select uniquely source-bound good copies for absent damaged placements.

    Inputs: scope and format checks. Outputs: guarded replacement manifest.
    Effects: derived writes only. Choose before copying; ambiguous variants stay held.
    """
    return await stage(args, 'select')


@activity.defn(name='restoration_b2_copy_20261007')
async def copy(args):
    """Restore the selected absent B2 placements without deleting damaged versions.

    Inputs: guarded manifest. Outputs: exact copy-version receipts.
    Effects: source-bound B2 copies. Choose after successful validation and selection.
    """
    return await stage(args, 'copy')


@activity.defn(name='restoration_b2_readback_20261007')
async def readback(args):
    """Independently read complete replacement versions and check their hashes.

    Inputs: copy receipts. Outputs: per-file hash and visible-placement readback.
    Effects: B2 reads and derived writes. Choose before catalog admission.
    """
    return await stage(args, 'readback')


@activity.defn(name='restoration_b2_catalog_20261007')
async def catalog(args):
    """Register the independently verified replacements in the existing catalog.

    Inputs: completed physical receipts. Outputs: transaction receipt.
    Effects: bounded additive facts and audits. Choose after full physical readback.
    """
    return await stage(args, 'catalog')


@activity.defn(name='restoration_b2_catalog_readback_20261007')
async def catalog_readback(args):
    """Independently compare the admitted catalog rows to their physical proofs.

    Inputs: verified physical and transaction receipts. Outputs: exact SELECT readback.
    Effects: reads and derived writes. Choose after catalog registration.
    """
    return await stage(args, 'catalog_readback')


@workflow.defn(name='RestorationB2Catalog20261007')
class CatalogWorkflow:
    """Track catalog admission and independent readback after physical repair.

    Inputs: frozen catalog driver and completed physical run. Outputs: catalog receipt.
    Effects: two tracked Activities. Choose without rerunning completed physical copies.
    """

    @workflow.run
    async def run(self, args):
        """Register proven repairs and independently verify the exact admitted rows.

        Inputs: catalog configuration. Outputs: catalog readback path.
        Effects: two bounded Activities. Choose after the physical workflow completes.
        """
        for name in ('catalog', 'catalog_readback'):
            await workflow.execute_activity('restoration_b2_' + name + '_20261007', args,
                start_to_close_timeout=timedelta(minutes=10), heartbeat_timeout=timedelta(seconds=60),
                retry_policy=RetryPolicy(maximum_attempts=1))
        return args['work'] + '/catalog_readback.json'


@workflow.defn(name='RestorationB2History20261007')
class HistoryWorkflow:
    """Track exact original-key version discovery and full-body validation.

    Inputs: frozen history driver. Outputs: history validation reference.
    Effects: two read-only B2 Activities. Choose before older-version restoration.
    """

    @workflow.run
    async def run(self, args):
        """List historical versions then validate their complete bounded payloads.

        Inputs: source pins. Outputs: validation receipt path. Effects: B2 reads.
        Choose for explicit historical coverage without mutating placements.
        """
        for name in ('scope', 'validate'):
            await workflow.execute_activity('restoration_b2_' + name + '_20261007', args,
                start_to_close_timeout=timedelta(hours=2), heartbeat_timeout=timedelta(seconds=60),
                retry_policy=RetryPolicy(maximum_attempts=1))
        return args['work'] + '/validation.json'


@workflow.defn(name='RestorationB2Repair20261007')
class RepairWorkflow:
    """Track the five independent operations of the bounded B2 repair pass.

    Inputs: frozen driver hash and work path. Outputs: independent readback reference.
    Effects: orchestration only. Choose for this source-bound historical damage scope.
    """

    @workflow.run
    async def run(self, args):
        """Sequence source binding, validation, selection, copying and readback.

        Inputs: frozen configuration. Outputs: final receipt path.
        Effects: five tracked Activities. Choose one unique run per work directory.
        """
        for name in ('scope', 'validate', 'select', 'copy', 'readback'):
            await workflow.execute_activity('restoration_b2_' + name + '_20261007', args,
                start_to_close_timeout=timedelta(hours=2), heartbeat_timeout=timedelta(seconds=60),
                retry_policy=RetryPolicy(maximum_attempts=1))
        return args['work'] + '/readback.json'


async def run(args):
    """Host one temporary VPS worker and retain terminal history even on failure.

    Inputs: CLI pins. Outputs: exclusive terminal receipt. Effects: one tracked
    workflow and its bounded source-bound repairs. Choose instead of untracked CLI stages.
    """
    client = await Client.connect(args.pop('address'))
    workflow_id = args.pop('workflow_id')
    queue = workflow_id + '-queue'
    operation = args.get('operation', 'repair')
    selected = (CatalogWorkflow if operation == 'catalog' else
                HistoryWorkflow if operation == 'history' else RepairWorkflow)
    async with Worker(client, task_queue=queue, workflows=[selected],
                      activities=[scope, validate, select, copy, readback, catalog, catalog_readback],
                      workflow_runner=UnsandboxedWorkflowRunner(), max_concurrent_activities=1):
        handle = await client.start_workflow(selected.run, args, id=workflow_id, task_queue=queue)
        print(json.dumps({'workflow_id': handle.id, 'run_id': handle.first_execution_run_id}), flush=True)
        result, failure = None, None
        try:
            result = await handle.result()
        except Exception as exc:
            failure = repr(exc)
        history = await handle.fetch_history()
        receipt = {'workflow_id': handle.id, 'run_id': handle.first_execution_run_id,
                   'completed': failure is None, 'result_ref': result, 'error': failure,
                   'events': [e.event_type for e in history.events], 'config': args,
                   'byline': 'Codex / GPT-6 / 2026-10-07'}
        receipt_name = 'catalog_temporal_receipt.json' if operation == 'catalog' else 'temporal_receipt.json'
        with (Path(args['work']) / receipt_name).open('x', encoding='utf-8') as stream:
            json.dump(receipt, stream, indent=2)
        if failure:
            raise RuntimeError(failure)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    parser.add_argument('--driver-sha256', required=True)
    parser.add_argument('--workflow-id', required=True)
    parser.add_argument('--operation', choices=['repair', 'catalog', 'history'], default='repair')
    parser.add_argument('--address', default='100.91.190.107:7233')
    asyncio.run(run(vars(parser.parse_args())))
