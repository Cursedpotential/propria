"""worker_sync - one sync pass for the cloud docstore: incremental ingest -> graph rebuild -> health.

Byline: Claude Code - Opus 5 - 2026-09-10

Owner orders 2026-09-10: run on the server on a cron; use CocoIndex change detection ("the whole point
of ccc") so only changed files re-index; every re-index updates the database.

Runs at container start (each deploy of a docs change is the change event) and from the Coolify
scheduled task. Always FULL scope: CocoIndex deletes whatever a run does not declare, so a partial
run would wipe documents (SETUP.md GOTCHA 9). Change detection keeps a full run cheap.
A lock file prevents overlapping runs. Prints one compact summary line; non-zero exit on failure.
"""
from __future__ import annotations

import asyncio
import json
import os
import pathlib
import signal
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_support import WorkerBusy, read_current_status, worker_lock, write_current_status, write_receipt, run_child
from cdc_verify import retire_unexpected_projection, snapshot_sources, verify_projection

# The SurrealDB reply timeout for this process's health and CDC checks is set where the connection is
# opened, in sq.connect (DOCSTORE_SURREAL_RPC_TIMEOUT_S, default 600 s); _bounded_health() still caps
# the health check at 60 s. Byline: Claude Code · Opus 5.5 · 2026-11-04.


class WorkerCancelled(RuntimeError):
    pass

LOCK = pathlib.Path(os.environ.get("DOCSTORE_SYNC_LOCK",
    str(HERE.parents[1] / '.docstore/sync.lock') if os.name == 'nt' else "/data/state/sync.lock"))
RECEIPTS = pathlib.Path(os.environ.get('DOCSTORE_RUN_RECEIPTS', str(LOCK.parent / 'runs')))
STATUS = pathlib.Path(os.environ.get('DOCSTORE_RUN_STATUS', str(LOCK.parent / 'latest-run.json')))


def _rows(r):
    while isinstance(r, list) and len(r) == 1 and isinstance(r[0], list):
        r = r[0]
    return r if isinstance(r, list) else ([r] if r else [])


def _run(script: str, timeout: int, log_path: pathlib.Path) -> dict:
    return run_child([sys.executable, str(HERE / script)], dict(os.environ), timeout, log_path)


async def _health() -> dict:
    import sq
    db = await sq.connect("docs", "probata", "docs")
    try:
        out = {}
        for table in ("document", "chunk", "links_to", "cites"):
            r = _rows(await db.query(f"SELECT count() AS n FROM {table} GROUP ALL;"))
            out[table] = r[0]["n"] if r and isinstance(r[0], dict) else 0
        idx = _rows(await db.query("INFO FOR INDEX chunk_embedding ON chunk;"))
        out["hnsw"] = (idx[0] if idx else {}).get("building", {}).get("status")
        # Orphan chunks = chunks without a chunk_of edge to an existing document. The old per-chunk
        # graph walk (array::len(->chunk_of->document) = 0) took 12.9 s on 21,348 chunks with the
        # store idle and crossed the SDK reply limit under post-graph load; this counts the same set
        # from the edge table in about 2.5 s (measured live 2026-11-03, both returned 0).
        # Byline: Claude Code · Opus 5.5 · 2026-11-03.
        linked = _rows(await db.query(
            "RETURN array::len(array::distinct((SELECT VALUE in FROM chunk_of WHERE record::exists(out))));"))
        linked_n = linked[0] if linked and isinstance(linked[0], int) else 0
        out["orphan_chunks"] = max(int(out.get("chunk") or 0) - linked_n, 0)
        return out
    finally:
        await db.close()


def main(*, preserve_existing: bool = False) -> int:
    """Run the full sync, optionally requiring reuse of an already-attributed index."""
    if os.environ.get('DOCSTORE_ONLY_FILES', '').strip():
        print(json.dumps({'sync':'rejected','reason':'Partial source filters can retire unselected documents; no worker started'}))
        return 2
    try:
        def cancel(_signum, _frame):
            raise WorkerCancelled("Cancellation requested")
        signal.signal(signal.SIGTERM, cancel)
        signal.signal(signal.SIGINT, cancel)
        with worker_lock(LOCK):
            return _sync(preserve_existing=preserve_existing)
    except WorkerBusy as exc:
        print(json.dumps({'sync':'skipped','reason':str(exc)}))
        return 2
    except WorkerCancelled:
        print(json.dumps({'sync':'cancelled','reason':'Cancellation requested'}))
        return 3
    except Exception as exc:
        print(json.dumps({'sync':'failed','error_type':type(exc).__name__,
                          'reason':'Worker/receipt failure; inspect retained run events'}))
        return 1


def _sync(*, preserve_existing: bool = False) -> int:
    t0 = time.time()
    journal=LOCK.parent/'source-sync.json'
    if journal.exists() and json.loads(journal.read_text()).get('state')!='verified':
        raise RuntimeError('Incomplete source sync must be repaired before indexing')
    requested_run_id = os.environ.get('DOCSTORE_RUN_ID', '').strip()
    if requested_run_id and (len(requested_run_id) != 32 or any(c not in '0123456789abcdef' for c in requested_run_id)):
        raise ValueError('DOCSTORE_RUN_ID must be 32 lowercase hexadecimal characters')
    run_id = requested_run_id or uuid.uuid4().hex
    requested_paths = tuple(filter(None, os.environ.get('DOCSTORE_REQUESTED_PATHS', '').split('\n')))
    full_reprocess = os.environ.get('DOCSTORE_FULL_REPROCESS', '').strip() == '1'
    rebuild_tracking = os.environ.get('DOCSTORE_REBUILD_TRACKING', '').strip() == '1'
    allowed = frozenset(filter(None, os.environ.get('DOCSTORE_RETRACT_PATHS', '').split('\n')))
    if preserve_existing:
        if full_reprocess or rebuild_tracking or allowed:
            raise ValueError("A preserving run cannot reprocess, rebuild tracking or retract sources")
        source_snapshot, source_digest = snapshot_sources()
    else:
        from adr import refresh_projections
        asyncio.run(refresh_projections(materialize=True))
        source_snapshot, source_digest = snapshot_sources()
    source_paths = {row.source_path for row in source_snapshot}
    if requested_paths and (len(requested_paths) > 20 or len(set(requested_paths)) != len(requested_paths)
                            or any(path not in source_paths for path in requested_paths)):
        raise ValueError('Selected paths are not a bounded subset of the complete source snapshot')
    summary: dict = {'sync':'running', 'app':'ProbataDocStore',
                     'environment':'probata-docstore', 'source_scope':'full',
                     'worker_pid':os.getpid(),
                     'requested_scope':'selected' if requested_paths else 'full',
                     'requested_paths':list(requested_paths),
                     'full_reprocess':full_reprocess,
                     'tracking_rebuild':rebuild_tracking,
                     'source_count':len(source_snapshot), 'source_digest_before':source_digest,
                     'cdc_verified':False}
    sequence = 0

    def record():
        nonlocal sequence
        path = write_receipt(RECEIPTS, run_id, sequence, summary)
        sequence += 1
        return path

    def verify_completed() -> int:
        after_snapshot, after_digest = snapshot_sources()
        summary['source_digest_after'] = after_digest
        if after_digest != source_digest:
            summary['sync'] = 'degraded'
            summary['error_type'] = 'SourceChangedDuringRun'
            return 1
        summary["health"] = asyncio.run(_bounded_health())
        if summary["health"].get("hnsw") != "ready" or summary["health"].get("orphan_chunks"):
            summary["sync"] = "degraded"
            return 1
        summary['cdc_attribution'] = asyncio.run(verify_projection(after_snapshot))
        if summary['cdc_attribution'].get('status') != 'verified':
            summary['sync'] = 'degraded'
            return 1
        if summary.get('enrichment',{}).get('failed_documents'):
            summary['sync']='degraded'
            summary['reason']='Source attribution verified; provider enrichment remains pending'
            return 1
        summary['sync'] = 'execution_finished'
        return 0

    record()  # A durable start is required before any child is launched.
    try:
        # The current status must also be durable before expensive work begins.
        write_current_status(STATUS, {**summary, 'run_id': run_id})
        if preserve_existing:
            # Document attribution does not cover metadata-only changes. Regular
            # runs still let CocoIndex evaluate those inputs and pending work.
            current = asyncio.run(verify_projection(source_snapshot))
            if current.get('status') != 'verified':
                summary['sync'] = 'degraded'
                summary['reason'] = 'Staged sources differ from the retained index'
                summary['cdc_attribution'] = current
                return 1
            pending_file = LOCK.parent / 'pending-enrichment.json'
            pending = set(json.loads(pending_file.read_text())) if pending_file.is_file() else set()
            summary['ingest'] = {'mode': 'reused_verified_index', 'indexed_documents': 0}
            summary['graph'] = {'mode': 'preserved'}
            summary['enrichment'] = {'mode': 'preserved', 'pending_documents': len(pending & source_paths)}
            return verify_completed()
        if rebuild_tracking:
            state_db = pathlib.Path(os.environ.get('DOCSTORE_COCOINDEX_DB', '')).resolve(strict=False)
            if not state_db.is_absolute() or state_db.parent != STATUS.parent.resolve(strict=False):
                raise RuntimeError('Tracking rebuild requires the dedicated worker state directory')
            quarantine = state_db.parent / 'to_be_deleted' / f'cocoindex-tracking-{run_id}'
            quarantine.mkdir(parents=True, exist_ok=False)
            moved = []
            for candidate in (state_db, pathlib.Path(str(state_db) + '-wal'), pathlib.Path(str(state_db) + '-shm')):
                if candidate.exists():
                    destination = quarantine / candidate.name
                    os.replace(candidate, destination)
                    moved.append(str(destination))
            summary['tracking_state_quarantined'] = bool(moved)
            summary['tracking_quarantine_path'] = str(quarantine)
            record()
        from upgrade import verify_required
        asyncio.run(verify_required())
        async def previous_hashes():
            import sq
            db=await sq.connect('docs','probata','docs')
            try:
                return {row['source_path']:row.get('content_hash') for row in _rows(await db.query('SELECT source_path,content_hash FROM document WHERE status != "retracted";'))}
            finally:
                await db.close()
        previous=asyncio.run(previous_hashes())
        pending_file=LOCK.parent/'pending-enrichment.json'
        pending=set(json.loads(pending_file.read_text()) if pending_file.exists() else [])
        pending.update(row.source_path for row in source_snapshot if previous.get(row.source_path)!=row.content_hash)
        pending_file.write_text(json.dumps(sorted(pending)))
        for stage, script, timeout in [('ingest','flow_docs.py',int(os.environ.get('DOCSTORE_INGEST_TIMEOUT_S','3600')))]:
            result = _run(script, timeout, RECEIPTS / f'{run_id}-{stage}.log')
            summary[stage] = result
            if result['exit_code'] != 0 or result['timed_out'] or result['diagnostic_errors']:
                summary['sync'] = 'failed'
                return 1
            record()
        if True:
            # 0.8.1-r3 retraction guard: only the paths this run request named in retract_paths are retracted.
            summary['projection_retirement'] = asyncio.run(retire_unexpected_projection(source_snapshot, allowed=allowed))
            held = (summary['projection_retirement'] or {}).get('held_count') or 0
            if held:
                summary['retraction_held'] = summary['projection_retirement']['held_paths'][:50]
                summary['reason'] = (f'Retraction held: {held} stored document(s) are missing from the source; '
                                     'restore them, or name them in retract_paths to retract')
            record()
        from knowledge import enrich_changed, EnrichmentIncomplete
        try:
            summary['enrichment'] = asyncio.run(enrich_changed(tuple(row for row in source_snapshot if row.source_path in pending)))
            pending_file.write_text('[]')
        except EnrichmentIncomplete as exc:
            failures=exc.result['failed_documents']
            pending_file.write_text(json.dumps([item['source_path'] for item in failures]))
            summary['enrichment']={**exc.result,'failed_documents':failures[:20],
                                   'failed_count':len(failures),'failures_truncated':len(failures)>20}
        from adr import refresh_projections
        projections=asyncio.run(refresh_projections()).get('projections',[])
        summary['adr_projection']={'count':len(projections),
                                   'indexed_count':sum(bool(item.get('indexed')) for item in projections)}
        for stage, script, timeout in [('graph','graph_build.py',900)]:
            result = _run(script, timeout, RECEIPTS / f'{run_id}-{stage}.log')
            summary[stage] = result
            if result['exit_code'] != 0 or result['timed_out'] or result['diagnostic_errors']:
                summary['sync'] = 'failed'
                return 1
            record()
        return verify_completed()
    except BaseException as exc:
        summary['sync'] = 'cancelled' if isinstance(exc, WorkerCancelled) else 'failed'
        summary['error_type'] = type(exc).__name__
        raise
    finally:
        summary["seconds"] = round(time.time() - t0)
        summary['receipt_path'] = str(record())
        write_current_status(STATUS, {**summary, 'run_id': run_id})
        print(json.dumps(read_current_status(STATUS), default=str))


async def _bounded_health() -> dict:
    return await asyncio.wait_for(_health(), timeout=60)


if __name__ == "__main__":
    raise SystemExit(main())
