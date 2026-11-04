"""Exact compact sync receipts over real temporary source files and OS locks.

Inputs: isolated seven-root source fixtures, never live credentials or services.
Outputs: plan identity, preservation, journal and transport-size assertions.
Effects: temporary fixture files only. These are offline tests, not live indexing.
Byline: Codex / 2026-11-04.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import source_sync


def entry(path, content='# new\n', project='propria'):
    """Return one exact synthetic source body, without reading or writing files."""
    return {'project': project, 'path': path, 'content': content,
            'sha256': hashlib.sha256(content.encode()).hexdigest()}


@pytest.fixture
def sources(tmp_path, monkeypatch):
    """Build seven approved temporary roots; production locking stays enabled."""
    root = tmp_path / 'mirror'
    projects = []
    for project, (relative, prefix) in source_sync.ROOTS.items():
        (root / relative).mkdir(parents=True, exist_ok=True)
        projects.append({'project_id': project, 'source_root': relative,
                         'canonical_prefix': prefix, 'registration_status': 'active',
                         'required': True, 'excluded_patterns': ['private/**', '**/to_be_deleted/**']})
    registry = tmp_path / 'registry.json'
    registry.write_text(json.dumps({'monorepo_root': str(root), 'projects': projects}))
    monkeypatch.setenv('DOCSTORE_PROJECT_REGISTRY', str(registry))
    monkeypatch.setenv('DOCSTORE_SYNC_LOCK', str(tmp_path / 'sync.lock'))
    return root


def retain(path, content='# held\n'):
    """Return an exact no-body reference to a synthetic existing source."""
    value = entry(path, content)
    del value['content']
    return {**value, 'retain_existing': True}


def test_compact_plan_has_identical_id_and_complete_change_details(sources):
    """Verify mode changes presentation only and leaves the source untouched."""
    (sources / 'docs/held.md').write_text('# held\n')
    payload = {'roots': list(source_sync.ROOTS), 'files': [retain('held.md'), entry('new.md')]}
    full = source_sync.operation('plan', payload)
    compact = source_sync.operation('plan', {**payload, 'receipt_mode': 'compact'})
    assert compact['plan_id'] == full['plan_id']
    assert compact['current_digest'] == full['current_digest']
    assert compact['incoming_digest'] == full['incoming_digest']
    assert compact['changed'] == ['propria/new.md']
    assert compact['changed_hashes'] == {'propria/new.md': entry('new.md')['sha256']}
    assert compact['retained_hash_count'] == 1
    assert compact['incoming_hash_count'] == 2
    assert compact['retained_digest'] == source_sync.digest(full['retained_hashes'])
    assert compact['retracted_sources'] == []
    assert 'incoming_hashes' not in compact and 'retained_hashes' not in compact
    assert (sources / 'docs/held.md').read_text() == '# held\n'
    assert not (sources / 'docs/new.md').exists()


def test_compact_apply_preserves_full_journal_and_all_hashes(sources):
    """Verify exact source bytes and journal with the real worker OS lock."""
    held = sources / 'docs/held.md'
    held.write_text('# held\n')
    before = held.stat().st_mtime_ns
    payload = {'roots': list(source_sync.ROOTS), 'files': [retain('held.md'), entry('new.md')]}
    plan = source_sync.operation('plan', payload)
    result = source_sync.operation('apply', {**payload, 'plan_id': plan['plan_id'], 'receipt_mode': 'compact'})
    assert result['verified'] and result['applied'] and not result['index_started']
    assert result['actual_digest'] == result['incoming_digest']
    assert result['actual_hash_count'] == 2
    assert result['changed_actual_hashes'] == result['changed_hashes']
    assert held.stat().st_mtime_ns == before
    journal = json.loads((sources.parent / 'source-sync.json').read_text())
    assert journal['plan'] == plan
    assert journal['actual_hashes'] == plan['incoming_hashes']
    assert journal['state'] == 'verified'
    assert (sources / 'docs/new.md').read_text() == '# new\n'


def test_compact_retraction_is_explicit_and_guarded(sources):
    """Keep every retraction hash visible and require naming before apply."""
    old = sources / 'docs/held.md'
    old.write_text('# held\n')
    payload = {'roots': list(source_sync.ROOTS), 'files': [entry('new.md')], 'receipt_mode': 'compact'}
    plan = source_sync.operation('plan', payload)
    assert plan['retracted_sources'] == ['propria/held.md']
    assert plan['retracted_hashes'] == {'propria/held.md': entry('held.md', '# held\n')['sha256']}
    with pytest.raises(ValueError, match='without being named'):
        source_sync.operation('apply', {**payload, 'plan_id': plan['plan_id']})
    assert old.read_text() == '# held\n' and not (sources / 'docs/new.md').exists()
    result = source_sync.operation('apply', {**payload, 'plan_id': plan['plan_id'], 'retract': ['propria/held.md']})
    assert result['preserved']
    assert result['retracted_hashes'] == plan['retracted_hashes']
    assert not old.exists()
    assert list((sources / 'docs/to_be_deleted').rglob('held.md'))[0].read_text() == '# held\n'


def test_stale_retained_hash_and_invalid_mode_fail_before_source_writes(sources):
    """Reject changed retained identity and unknown presentation without mutation."""
    held = sources / 'docs/held.md'
    held.write_text('# held\n')
    payload = {'roots': list(source_sync.ROOTS), 'files': [retain('held.md'), entry('new.md')], 'receipt_mode': 'compact'}
    plan = source_sync.operation('plan', payload)
    held.write_text('# concurrent update\n')
    with pytest.raises(ValueError, match='Retained source hash mismatch'):
        source_sync.operation('apply', {**payload, 'plan_id': plan['plan_id']})
    with pytest.raises(ValueError, match='receipt_mode'):
        source_sync.operation('apply', {**payload, 'plan_id': plan['plan_id'], 'receipt_mode': 'truncate'})
    assert not (sources / 'docs/new.md').exists()
    assert not (sources.parent / 'source-sync.json').exists()


def test_1658_retained_sources_fit_cloud_envelope_without_omissions(sources):
    """Reproduce large full receipts and verify all 1,664 exact source identities."""
    held = []
    for number in range(1658):
        path = 'reference/' + 'long-source-locator-' * 6 + f'{number:04d}.md'
        target = sources / 'docs' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('# held\n')
        held.append(retain(path))
    new = [entry(f'reviews/report-{number}.md') for number in range(6)]
    payload = {'roots': list(source_sync.ROOTS), 'files': held + new}
    full = source_sync.operation('plan', payload)
    compact = source_sync.operation('plan', {**payload, 'receipt_mode': 'compact'})
    def envelope_size(value):
        """Measure the duplicated MCP text/structured result representation."""
        return len(json.dumps({'content': [{'type': 'text', 'text': json.dumps(value)}],
                               'structuredContent': value}).encode())
    assert envelope_size(full) > 1000000
    assert envelope_size(compact) < 20000
    assert compact['count'] == 1664 and compact['retained_hash_count'] == 1658
    assert compact['retracted_sources'] == [] and len(compact['changed_hashes']) == 6
    result = source_sync.operation('apply', {**payload, 'plan_id': compact['plan_id'], 'receipt_mode': 'compact'})
    assert result['actual_hash_count'] == 1664
    assert result['actual_digest'] == full['incoming_digest']
    assert envelope_size(result) < 20000
    assert source_sync.state()[1] == full['incoming_hashes']
