"""Strict v0.3 UnitBundle and snapshot schema checks against synthesized fixtures."""
from __future__ import annotations
import json
from pathlib import Path
import pytest
from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage
from test_workspace import store

ROOT=Path(__file__).parents[1]


def test_unit_bundle_schema(phone_files,tmp_path):
    jsonschema=pytest.importorskip('jsonschema')
    with store(tmp_path)[0] as ws:
        report=discover(LocalStorage(phone_files),provider='phone',keep=['+19062044529'])
        ws.save_report(report)
        bundle=ws.unit_bundle(report.containers[0].id)
        schema=json.loads((ROOT/'schemas'/'unit-bundle.schema.json').read_text())
        jsonschema.validate(bundle,schema)
        assert bundle['source_files_modified'] is False
        assert len(bundle['packages'])==1
        assert len(bundle['occurrences'])>0
        assert all('id' in p for p in bundle['packages'])


def test_workspace_snapshot_schema_and_reimport(phone_files,tmp_path):
    jsonschema=pytest.importorskip('jsonschema')
    with store(tmp_path)[0] as ws:
        report=discover(LocalStorage(phone_files),provider='phone')
        ws.save_report(report)
        snap=ws.snapshot()
    schema=json.loads((ROOT/'schemas'/'workspace-snapshot.schema.json').read_text())
    jsonschema.validate(snap,schema)
    assert all(not k.lower().endswith('password') for k in snap['source_backend'].keys())


def test_db_cli_status_safe_and_platform_dry_run(tmp_path):
    import os, subprocess, sys
    env={**os.environ,'CS_DATA_DIR':str(tmp_path),
         'PYTHONPATH':str(ROOT/'src')}
    info=subprocess.run([sys.executable,'-m','propria_containerkit','db','status'],env=env,text=True,capture_output=True,check=True)
    assert 'embedded' in info.stdout
    assert str(tmp_path) not in info.stdout
    out=subprocess.run([sys.executable,'-m','propria_containerkit','platform','publish','--outbox-id','demo'],env=env,text=True,capture_output=True,check=True)
    assert json.loads(out.stdout)['will_dispatch'] is False
