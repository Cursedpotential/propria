"""Validate CocoIndex 1.1 typed retirements before its transaction is submitted.

This read-only gate complements the connector's document-to-retraction rewrite.
It must run on the ORIGINAL dels list, before moving document IDs into unf.
Held batches raise instead of reporting success: CocoIndex must retain its
tracking state so the exact attempted deletions can be retried safely later.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping


class RetractionHeld(RuntimeError):
    """A batch contains source retirements that were not explicitly named."""

    def __init__(self, paths):
        self.paths = tuple(sorted(set(paths)))
        preview = ', '.join(self.paths[:20])
        suffix = ' ...' if len(self.paths) > 20 else ''
        super().__init__(
            f'Retraction held before target writes: {len(self.paths)} source(s). '
            f'Restore the originals or explicitly name retract_paths: {preview}{suffix}'
        )


def _table(record) -> str:
    """Validate the typed record IDs expected from the Docstore connector."""
    table = getattr(record, 'table_name', None)
    key = getattr(record, 'id', None)
    if table not in {'document', 'chunk', 'chunk_of'} or not isinstance(key, str) or not key:
        raise ValueError('Unknown Docstore retirement target; no transaction submitted')
    return table


async def validate_batch_retirements(connection, parameters: Mapping,
                                     source_present: Callable[[str], bool],
                                     retract_paths: frozenset[str] = frozenset()) -> frozenset[str]:
    """Read target identities and refuse unnamed missing-source deletions.

    Inputs: native connection, original typed batch parameters, a current
    filesystem-presence predicate, and the run's explicitly named source paths.
    Output: IDs already retracted, or RetractionHeld. Effects: one bounded SELECT and filesystem
    reads only. The caller submits no part of this batch until validation passes.
    Existing-source chunk cleanup and separate relation replacements are left
    unchanged. Canonical documents always require explicit named retraction.
    """
    if not isinstance(parameters, Mapping):
        raise ValueError('Docstore batch parameters must be a mapping')
    if not isinstance(retract_paths, (set, frozenset)) or any(
            not isinstance(path, str) or not path or '\n' in path or '\r' in path
            for path in retract_paths):
        raise ValueError('Retraction approval must be an exact set of canonical source paths')
    deletes = parameters.get('dels')
    if not isinstance(deletes, list):
        raise ValueError('Unknown CocoIndex retirement batch shape; no transaction submitted')
    if not deletes:
        return frozenset()
    tables = {str(record): _table(record) for record in deletes}
    result = await connection.query(
        'SELECT id, source_path, status, in.source_path AS chunk_source_path, '
        'out.source_path AS document_source_path, in.status AS chunk_status, '
        'out.status AS document_status FROM $targets;',
        {'targets': deletes},
    )
    while isinstance(result, list) and len(result) == 1 and isinstance(result[0], list):
        result = result[0]
    if not isinstance(result, list) or any(not isinstance(row, dict) for row in result):
        raise ValueError('Unexpected retention lookup response; no transaction submitted')
    held = set()
    already_retracted = set()
    presence = {}
    seen = set()
    for row in result:
        identity = str(row.get('id'))
        if identity not in tables or identity in seen:
            raise ValueError('Unexpected retention lookup identity; no transaction submitted')
        seen.add(identity)
        table = tables[identity]
        paths = [row.get('source_path')] if table != 'chunk_of' else [
            row.get('document_source_path'), row.get('chunk_source_path')]
        paths = [path for path in paths if isinstance(path, str) and path]
        if not paths or len(set(paths)) != 1:
            raise ValueError('Missing or conflicting target source identity; no transaction submitted')
        path = paths[0]
        if ((table != 'chunk_of' and row.get('status') == 'retracted')
                or (table == 'chunk_of' and row.get('chunk_status') == 'retracted'
                    and row.get('document_status') == 'retracted')):
            already_retracted.add(identity)
            continue
        if path in retract_paths:
            continue
        if table == 'document':
            held.add(path)
            continue
        if path not in presence:
            presence[path] = source_present(path)
        if not presence[path]:
            held.add(path)
    # A target already absent is an idempotent no-op. Missing source identity
    # on a PRESENT target, by contrast, failed closed above.
    if held:
        raise RetractionHeld(held)
    return frozenset(already_retracted)


async def prepare_retained_batch(connection, parameters: Mapping,
                                 source_present: Callable[[str], bool],
                                 retract_paths: frozenset[str] = frozenset()) -> dict:
    """Validate the original retirement set, then retain approved document rows.

    Input/output: CocoIndex 1.1's exact five-list typed parameter mapping. Effects:
    read-only preflight; returns a copy that moves approved document deletions to
    the existing unf UPDATE/MERGE lane and drops retirement requests for already
    retracted rows. Other operations remain unchanged. Call before the native query_raw submission.
    """
    keys = {'ups', 'flds', 'unf', 'rels', 'dels'}
    if not isinstance(parameters, Mapping) or set(parameters) != keys or any(
            not isinstance(parameters[key], list) for key in keys):
        raise ValueError('Unknown CocoIndex typed batch shape; no transaction submitted')
    preserved = await validate_batch_retirements(connection, parameters, source_present, retract_paths)
    retained = dict(parameters)
    retained['dels'] = []
    retained['unf'] = list(parameters['unf'])
    for target in parameters['dels']:
        if str(target) in preserved:
            continue
        if _table(target) == 'document':
            retained['unf'].append({'id': target, 'c': {'status': 'retracted'}})
        else:
            retained['dels'].append(target)
    return retained
