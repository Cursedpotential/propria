"""Real embedded-engine tests for the read-only typed-retirement gate.

No production endpoint, mocked service, credentials, or infrastructure container.
The external wrapper's exact deployment wiring remains a separate acceptance check.
"""
from __future__ import annotations
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from surrealdb import AsyncSurreal, RecordID

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts/docstore'
sys.path.insert(0, str(SCRIPTS))
from retention_policy import RetractionHeld, validate_batch_retirements
from source_presence import DeclaredSourcePresence
from source_registry import SourceSpec


@pytest_asyncio.fixture
async def db():
    connection = AsyncSurreal('mem://')
    await connection.connect()
    await connection.use('retention_policy', 'isolated')
    await connection.query('DEFINE TABLE document SCHEMALESS; DEFINE TABLE chunk SCHEMALESS; DEFINE TABLE chunk_of TYPE RELATION SCHEMALESS;')
    yield connection
    await connection.close()


def source(root):
    return SourceSpec('probata', root, 'docs/', ('docs',), ('**/*.md',),
                      ('private/**', '**/to_be_deleted/**', '**/node_modules/**'), 'current-full-source')


def present(root):
    return DeclaredSourcePresence((source(root),))


def batch(*ids):
    return {'ups': [], 'flds': [], 'unf': [], 'rels': [],
            'dels': [RecordID(table, key) for table, key in ids]}


async def seed(db, name='removed', path='docs/removed.md'):
    await db.query('CREATE $doc CONTENT {source_path:$path,status:"active",body:"Keep original"}; '
                   'CREATE $chunk CONTENT {source_path:$path,status:"active",text:"Keep chunk"}; '
                   'RELATE $chunk -> $edge -> $doc;',
                   {'doc': RecordID('document', name), 'chunk': RecordID('chunk', name+'_c0'),
                    'edge': RecordID('chunk_of', name+'_edge'), 'path': path})


async def rows(db, table):
    result = await db.query('SELECT * FROM '+table+';')
    while isinstance(result, list) and len(result) == 1 and isinstance(result[0], list):
        result = result[0]
    return result


@pytest.mark.asyncio
async def test_missing_source_batch_is_held_before_any_write(db, tmp_path):
    await seed(db)
    parameters = batch(('chunk_of','removed_edge'),('chunk','removed_c0'),('document','removed'))
    with pytest.raises(RetractionHeld, match='docs/removed.md'):
        await validate_batch_retirements(db, parameters, present(tmp_path))
        await db.query('DELETE $ids;', {'ids': parameters['dels']})
    assert len(await rows(db, 'chunk_of')) == 1
    assert len(await rows(db, 'chunk')) == 1
    assert (await rows(db, 'document'))[0]['status'] == 'active'


@pytest.mark.asyncio
async def test_child_only_batch_is_held_without_document_delete(db, tmp_path):
    await seed(db)
    parameters = batch(('chunk_of','removed_edge'),('chunk','removed_c0'))
    with pytest.raises(RetractionHeld):
        await validate_batch_retirements(db, parameters, present(tmp_path))
        await db.query('DELETE $ids;', {'ids': parameters['dels']})
    assert len(await rows(db, 'chunk')) == 1
    assert len(await rows(db, 'chunk_of')) == 1


@pytest.mark.asyncio
async def test_existing_source_stale_chunks_delete_normally(db, tmp_path):
    await seed(db, 'edited', 'docs/edited.md')
    (tmp_path/'edited.md').write_text('# Current shorter body')
    parameters = batch(('chunk_of','edited_edge'),('chunk','edited_c0'))
    await validate_batch_retirements(db, parameters, present(tmp_path))
    await db.query('DELETE $ids;', {'ids': parameters['dels']})
    assert await rows(db, 'chunk') == []
    assert await rows(db, 'chunk_of') == []
    assert (await rows(db, 'document'))[0]['status'] == 'active'


@pytest.mark.asyncio
async def test_named_retraction_is_allowed_without_losing_original(db, tmp_path):
    await seed(db)
    parameters = batch(('chunk_of','removed_edge'),('chunk','removed_c0'),('document','removed'))
    await validate_batch_retirements(db, parameters, present(tmp_path), frozenset({'docs/removed.md'}))
    # Exercise the approved downstream state transition against the real engine.
    # The existing owner's query_raw rewrite supplies this retraction operation.
    await db.query('BEGIN; DELETE chunk_of:removed_edge; DELETE chunk:removed_c0; '
                   'UPDATE document:removed SET status="retracted"; COMMIT;')
    doc = (await rows(db, 'document'))[0]
    assert doc['status'] == 'retracted' and doc['body'] == 'Keep original'
    assert await rows(db, 'chunk') == []


@pytest.mark.asyncio
async def test_unrelated_approval_does_not_authorize_missing_source(db, tmp_path):
    await seed(db)
    with pytest.raises(RetractionHeld):
        await validate_batch_retirements(db, batch(('document','removed')), present(tmp_path),
                                         frozenset({'docs/someone-else.md'}))


@pytest.mark.asyncio
async def test_document_delete_requires_approval_even_if_source_exists(db, tmp_path):
    await seed(db)
    (tmp_path/'removed.md').write_text('# Present')
    with pytest.raises(RetractionHeld):
        await validate_batch_retirements(db, batch(('document','removed')), present(tmp_path))


@pytest.mark.asyncio
async def test_blank_source_holds_old_chunk(db, tmp_path):
    await seed(db)
    (tmp_path/'removed.md').write_text(' \n\t')
    with pytest.raises(RetractionHeld):
        await validate_batch_retirements(db, batch(('chunk','removed_c0')), present(tmp_path))


@pytest.mark.asyncio
async def test_excluded_source_holds_old_chunk(db, tmp_path):
    await seed(db, 'blocked', 'docs/node_modules/generated.md')
    (tmp_path/'node_modules').mkdir()
    (tmp_path/'node_modules/generated.md').write_text('# Present but excluded')
    with pytest.raises(RetractionHeld):
        await validate_batch_retirements(db, batch(('chunk','blocked_c0')), present(tmp_path))


@pytest.mark.asyncio
async def test_missing_target_is_an_idempotent_noop(db, tmp_path):
    await validate_batch_retirements(db, batch(('document','already_missing')), present(tmp_path))


@pytest.mark.asyncio
async def test_missing_source_identity_fails_closed(db, tmp_path):
    await db.query('CREATE chunk:unknown CONTENT {text:"Unknown source"};')
    with pytest.raises(ValueError, match='source identity'):
        await validate_batch_retirements(db, batch(('chunk','unknown')), present(tmp_path))
    assert len(await rows(db, 'chunk')) == 1


@pytest.mark.asyncio
async def test_conflicting_relation_sources_fail_closed(db, tmp_path):
    await seed(db)
    await db.query('UPDATE chunk:removed_c0 SET source_path="docs/other.md";')
    with pytest.raises(ValueError, match='conflicting'):
        await validate_batch_retirements(db, batch(('chunk_of','removed_edge')), present(tmp_path))


@pytest.mark.asyncio
async def test_relation_replacement_batch_has_no_retirements(db, tmp_path):
    parameters = batch()
    parameters['rels'] = [{'id':RecordID('chunk_of','edge'), 'f':RecordID('chunk','c'),
                            't':RecordID('document','d'), 'c':{}}]
    before = dict(parameters)
    await validate_batch_retirements(db, parameters, present(tmp_path))
    assert parameters == before


@pytest.mark.asyncio
async def test_unknown_table_fails_closed(db, tmp_path):
    with pytest.raises(ValueError, match='Unknown Docstore retirement target'):
        await validate_batch_retirements(db, batch(('other','x')), present(tmp_path))


def test_source_presence_tracks_changes_without_stale_cache(tmp_path):
    check = present(tmp_path)
    path = tmp_path/'new.md'
    assert not check('docs/new.md')
    path.write_text('# Added')
    assert check('docs/new.md')
    path.write_text(' \n')
    assert not check('docs/new.md')


def test_folded_non_bmp_source_presence(tmp_path):
    (tmp_path/'note-😀.md').write_text('# Emoji')
    assert present(tmp_path)('docs/note-:grinning_face:.md')


def test_ambiguous_folded_source_identity_fails_closed(tmp_path):
    (tmp_path/'note-😀.md').write_text('# Emoji')
    (tmp_path/'note-:grinning_face:.md').write_text('# Literal name')
    with pytest.raises(ValueError, match='multiple current originals'):
        present(tmp_path)('docs/note-:grinning_face:.md')


def test_outside_root_and_symlink_are_not_present(tmp_path):
    (tmp_path/'target.md').write_text('# Source')
    (tmp_path/'link.md').symlink_to(tmp_path/'target.md')
    assert not present(tmp_path)('docs/link.md')
    assert not present(tmp_path)('docs/../target.md')
    assert not present(tmp_path)('unapproved/target.md')


class BatchBoundary:
    """Exercise the production policy helper at the real upstream query_raw call.

    This tiny adapter forwards to the actual embedded engine, not a fake service.
    It is an integration reference, not proof of the unpublished owner's wiring.
    """
    def __init__(self, db, presence, allowed=frozenset()):
        self.db, self.presence, self.allowed = db, presence, allowed

    async def query_raw(self, sql, params):
        from retention_policy import prepare_retained_batch
        return await self.db.query_raw(sql, await prepare_retained_batch(
            self.db, params, self.presence, self.allowed))


def action(table, key, value=None, *, endpoints=None):
    from cocoindex.connectors.surrealdb._target import _RecordAction
    return _RecordAction(table, table == 'chunk_of', key, value,
                         endpoints[0] if endpoints else None,
                         endpoints[1] if endpoints else None)


async def apply_real_upstream(connection, actions):
    from cocoindex.connectors.surrealdb._target import _SharedRecordApplier
    # _apply_chunk itself only needs its supplied connection; no fake factory
    # is constructed or used. This is the installed 1.1.0 connector implementation.
    await _SharedRecordApplier._apply_chunk(None, connection, actions)


@pytest.mark.asyncio
async def test_real_coco_110_missing_source_is_held_and_retry_is_possible(db, tmp_path):
    await seed(db)
    actions = [action('chunk_of','removed_edge'), action('chunk','removed_c0'),
               action('document','removed')]
    with pytest.raises(RetractionHeld):
        await apply_real_upstream(BatchBoundary(db, present(tmp_path)), actions)
    assert (await rows(db, 'document'))[0]['status'] == 'active'
    assert len(await rows(db, 'chunk')) == 1
    assert len(await rows(db, 'chunk_of')) == 1
    await apply_real_upstream(BatchBoundary(db, present(tmp_path),
                              frozenset({'docs/removed.md'})), actions)
    assert (await rows(db, 'document'))[0]['status'] == 'retracted'
    assert (await rows(db, 'document'))[0]['body'] == 'Keep original'
    assert await rows(db, 'chunk') == []
    assert await rows(db, 'chunk_of') == []


@pytest.mark.asyncio
async def test_real_coco_110_existing_source_chunk_cleanup_and_relation_upsert(db, tmp_path):
    await seed(db, 'edited', 'docs/edited.md')
    (tmp_path/'edited.md').write_text('# Present')
    boundary = BatchBoundary(db, present(tmp_path))
    await apply_real_upstream(boundary, [action('chunk_of','edited_edge', {},
        endpoints=(('chunk','edited_c0'),('document','edited')))])
    assert len(await rows(db, 'chunk_of')) == 1
    await apply_real_upstream(boundary, [action('chunk_of','edited_edge'),action('chunk','edited_c0')])
    assert await rows(db, 'chunk') == []
    assert (await rows(db, 'document'))[0]['status'] == 'active'


@pytest.mark.asyncio
async def test_real_coco_110_unrelated_upsert_not_applied_in_held_batch(db, tmp_path):
    await seed(db)
    actions = [action('document','unrelated', {'body':'Must not be committed'}),
               action('chunk','removed_c0')]
    with pytest.raises(RetractionHeld):
        await apply_real_upstream(BatchBoundary(db, present(tmp_path)), actions)
    assert len(await rows(db, 'document')) == 1
    assert len(await rows(db, 'chunk')) == 1


@pytest.mark.asyncio
async def test_prepared_parameters_do_not_mutate_caller_and_retain_other_lanes(db, tmp_path):
    from retention_policy import prepare_retained_batch
    await seed(db)
    parameters = batch(('document','removed'))
    parameters['unf'].append({'id': RecordID('chunk','x'), 'c': {'old_field': None}})
    original_deletes = list(parameters['dels'])
    original_unf = list(parameters['unf'])
    result = await prepare_retained_batch(db, parameters, present(tmp_path),
                                          frozenset({'docs/removed.md'}))
    assert parameters['dels'] == original_deletes
    assert parameters['unf'] == original_unf
    assert result['dels'] == []
    assert result['unf'][:-1] == original_unf
    assert result['unf'][-1]['c'] == {'status': 'retracted'}


@pytest.mark.asyncio
@pytest.mark.parametrize('invalid', [
    'docs/removed.md.extra', {'docs/removed.md': True}, ['docs/removed.md'],
    frozenset({42}), frozenset({''}), frozenset({'docs/removed.md\nother'}),
])
async def test_malformed_approval_never_grants_substring_or_mapping_membership(db, tmp_path, invalid):
    from retention_policy import prepare_retained_batch
    await seed(db)
    with pytest.raises(ValueError, match='exact set'):
        await prepare_retained_batch(db, batch(('document','removed')), present(tmp_path), invalid)
    assert (await rows(db, 'document'))[0]['status'] == 'active'


@pytest.mark.asyncio
async def test_real_coco_110_missing_document_retraction_does_not_create_stub(db, tmp_path):
    await apply_real_upstream(BatchBoundary(db, present(tmp_path)),
                              [action('document', 'already_missing')])
    assert await rows(db, 'document') == []
