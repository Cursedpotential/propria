# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
"""Hosted settings and source/workspace separation (the PlatformPublisher tests left with the retired
legacy Accept, 2026-11-11)."""
from __future__ import annotations
import json
from pathlib import Path
import pytest

from propria_containerkit.api import create_app
from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage
from test_workspace import store, config


def test_hosted_api_safe_database_status(phone_files,tmp_path):
    from fastapi.testclient import TestClient
    ws,_=store(tmp_path,'hosted')
    app=create_app(config=config(tmp_path,'hosted'),workspace=ws,scan_roots={'phone':phone_files})
    with TestClient(app) as client:
        s=client.get('/api/settings').json()
        assert s['database']['mode']=='hosted' and s['database']['endpoint']=='db.example.test'
        assert s['security']['browser_database_credentials'] is False
        assert s['database']['namespace']=='studio_test'


def test_source_and_embedded_db_never_cohabit(phone_files,tmp_path):
    from propria_containerkit.workspace import WorkspaceConfig
    cfg=WorkspaceConfig(mode='embedded',url='surrealkv://'+str(phone_files/'db'),data_dir=phone_files)
    with pytest.raises(ValueError,match='cannot be inside scanned'):
        create_app(config=cfg,scan_roots={'unsafe':phone_files})
