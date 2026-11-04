"""Real native release gates. Skipping these NEVER establishes deployment readiness."""
from __future__ import annotations

from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage
from propria_containerkit.workspace import WorkspaceConfig, SurrealWorkspace

ROOT = Path(__file__).resolve().parents[1]


def require_native():
    for dependency in ('surrealdb', 'surrealdb-embedded'):
        try:
            version = metadata.version(dependency)
        except metadata.PackageNotFoundError:
            pytest.skip('Native validation not run: install .[embedded,ui,test]')
        # surrealdb-embedded spells the same release '3.0.0-beta.10'; compare as versions, not strings.
        from packaging.version import Version
        assert Version(version) == Version('3.0.0b10'), f'{dependency} must match the pinned validation pair'


@pytest.mark.parametrize('scheme', ['file', 'surrealkv'])
def test_real_persistence_graph_and_reopen_in_new_process(scheme, tmp_path, phone_files):
    require_native()
    db_path = tmp_path/'native-state'/'db'
    cfg = WorkspaceConfig(url=scheme+'://'+str(db_path), data_dir=tmp_path/'native-state', namespace='studio_native_test', database='main', engine_series=os.environ.get('CS_DB_ENGINE_SERIES','3'))
    with SurrealWorkspace(cfg) as ws:
        report = discover(LocalStorage(phone_files), provider='phone')
        ws.save_report(report)
        container = ws.list_containers()[0]
        package = ws.list_packages()[0]
        ws.triage([package['unit_id']], 'keep')
        queued = ws.stage_for_platform(container['unit_id'])
        # A relation row alone does not prove a traversable graph edge.
        graph = ws._query('SELECT VALUE ->cs_edge->cs_package.unit_id FROM ONLY $record;',
                          {'record':ws._rid('cs_container',container['unit_id'])})
        assert package['unit_id'] in json.dumps(graph)
        assert ws.package_manifest(package['unit_id'])['selection']=='keep'
        assert ws.runtime_status()['engine_version']
    payload = {'url':cfg.url,'namespace':cfg.namespace,'database':cfg.database,'data_dir':str(cfg.data_dir),'engine_series':cfg.engine_series}
    child = '''
import json, sys
from pathlib import Path
from propria_containerkit.workspace import WorkspaceConfig, SurrealWorkspace
p=json.loads(sys.argv[1]); p['data_dir']=Path(p['data_dir'])
with SurrealWorkspace(WorkspaceConfig(**p)) as ws:
    print(json.dumps({'runtime':ws.runtime_status(),'packages':ws.list_packages(),
                      'outbox':ws.list_outbox(),'snapshot':ws.snapshot()}))
'''
    result = subprocess.run([sys.executable,'-c',child,json.dumps(payload)],
        env={**os.environ,'PYTHONPATH':str(ROOT/'src')},capture_output=True,text=True,timeout=90)
    assert result.returncode==0, result.stderr
    reopened=json.loads(result.stdout)
    assert reopened['packages'][0]['unit_id']==package['unit_id']
    assert reopened['packages'][0]['selection']=='keep'
    assert reopened['outbox'] and reopened['snapshot']['tables']['cs_edge']
    print(json.dumps({'scheme':scheme, 'native_runtime':reopened['runtime'], 'new_process_reopen':'passed'}))
