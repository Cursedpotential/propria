"""Transport/configuration regressions. These are simulated, NOT native DB tests.

> _Byline: engine series 3 or 4 (SurrealDB 4 cutover): Claude Code · Opus 5.5 · 2026-11-13_
"""
from __future__ import annotations

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from threading import get_ident

import pytest

from propria_containerkit.api import create_app, configured_roots
from propria_containerkit.async_transport import AsyncSurrealBridge
from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage
from propria_containerkit.workspace import WorkspaceConfig, SurrealWorkspace, WorkspaceUnavailable
from test_workspace import FakeSurreal, FakeQuery, config


class AwaitableResult:
    def __init__(self, callback):
        self.callback = callback

    def __await__(self):
        async def execute():
            await asyncio.sleep(0)
            return self.callback()
        return execute().__await__()


class FakeAsyncSurreal:
    """Writes happen only when the result is awaited, like SDK 3.0 builders."""
    def __init__(self, url, store, log):
        self.url, self.items, self.log = url, store, log
        self.owner = None
        self.closed = False

    async def __aenter__(self):
        self.owner = (get_ident(), asyncio.get_running_loop())
        self.log.append('enter')
        return self

    async def __aexit__(self, *args):
        self.check_owner()
        self.closed = True
        self.log.append('exit')

    def check_owner(self):
        assert self.owner == (get_ident(), asyncio.get_running_loop())

    async def use(self, ns, db):
        self.check_owner()
        self.log.append(('use', ns, db))

    async def signin(self, auth):
        self.check_owner()
        self.log.append('signin')

    async def version(self):
        self.check_owner()
        return 'surrealdb-3.0.0'

    def upsert(self, rid, data):
        assert not str(rid).startswith('cs_edge:'), 'Relations must not use ordinary UPSERT'
        self.check_owner()
        def write():
            self.check_owner()
            self.items[str(rid)] = {'id': str(rid), **data}
            self.log.append('write')
            return dict(self.items[str(rid)])
        return AwaitableResult(write)

    def select(self, rid):
        self.check_owner()
        return AwaitableResult(lambda: self.items.get(str(rid)))

    def query(self, sql, params):
        self.check_owner()
        return AwaitableResult(lambda: [FakeQuery(self, sql, params).first()])


def test_async_transport_awaits_writes_and_closes_on_owner_loop(phone_files, tmp_path):
    documents, log, created = {}, [], []
    def factory(url):
        db = FakeAsyncSurreal(url, documents, log)
        created.append(db)
        return db
    bridge = AsyncSurrealBridge(config(tmp_path).url, factory=factory)
    with SurrealWorkspace(config(tmp_path), client=bridge, record_factory=lambda t, k: t+':'+k) as ws:
        ws.save_report(discover(LocalStorage(phone_files), provider='phone'))
        assert len(ws.list_packages()) == 1
        pid = ws.list_packages()[0]['unit_id']
        ws.triage([pid], 'keep')
        assert ws.package_manifest(pid)['selection'] == 'keep'
        assert ws._list('cs_edge')
        with ThreadPoolExecutor(max_workers=3) as pool:
            assert all(pool.map(lambda _: len(ws.list_containers()) == 1, range(6)))
    assert log.count('enter') == log.count('exit') == 1
    assert 'write' in log and 'signin' not in log
    assert created[0].closed and bridge._thread is None


@pytest.mark.parametrize('scheme', ['file', 'surrealkv'])
def test_persistent_url_aliases_resolve_once(scheme, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = WorkspaceConfig(url=scheme+'://data/mydb', data_dir=tmp_path/'state')
    assert cfg.embedded_path == tmp_path/'data'/'mydb'
    assert cfg.public()['storage_engine'] == 'SURREALKV'
    monkeypatch.chdir(tmp_path.parent)
    assert cfg.embedded_path == tmp_path/'data'/'mydb'


@pytest.mark.parametrize('url', ['mem://', 'surrealkv:/bad', 'file:///', 'file://x?token=bad', 'file://x#frag'])
def test_invalid_or_ephemeral_embedded_urls_fail_closed(url, tmp_path):
    with pytest.raises(ValueError):
        WorkspaceConfig(url=url, data_dir=tmp_path)


def test_source_guard_uses_custom_database_path(tmp_path):
    original = tmp_path/'source'
    original.mkdir()
    cfg = WorkspaceConfig(url='surrealkv://'+str(original/'accidental-db'), data_dir=tmp_path/'state')
    with pytest.raises(ValueError, match='scanned source root'):
        create_app(config=cfg, scan_roots={'source': original})
    assert not (original/'accidental-db').exists()


def test_relative_scan_roots_are_rejected_before_resolving():
    with pytest.raises(ValueError, match='absolute'):
        configured_roots({'CS_SCAN_ROOTS_JSON': '{"unsafe":"relative/path"}'})


@pytest.mark.parametrize('actual,required', [('surrealdb-2.3.10', '3'), ('surrealdb-3.3.0', '3.0'), ('unknown', '3'),
                                             ('surrealdb-4.0.1', '3'), ('surrealdb-3.3.4', '4')])
def test_version_check_precedes_schema_writes(actual, required, tmp_path):
    fake = FakeSurreal()
    fake.version = lambda: actual
    cfg = WorkspaceConfig(url='file://'+str(tmp_path/'db'), data_dir=tmp_path, engine_series=required)
    ws = SurrealWorkspace(cfg, client=fake, record_factory=lambda t, k: t+':'+k)
    with pytest.raises(WorkspaceUnavailable, match='outside the configured'):
        ws.connect()
    assert not fake.items
    assert not fake.connected


def test_minor_engine_policy_and_public_status(tmp_path):
    cfg = WorkspaceConfig.load({'CS_DATA_DIR':str(tmp_path), 'CS_DB_ENGINE_SERIES':'3.0'})
    with SurrealWorkspace(cfg, client=FakeSurreal(), record_factory=lambda t, k: t+':'+k) as ws:
        assert ws.runtime_status()['engine_version'] == 'surrealdb-3.0.0'
        assert cfg.public()['required_engine_series'] == '3.0'
    for bad in ('2', '5', '34', 'latest', '3.x', '4.x'):
        with pytest.raises(ValueError, match='ENGINE_SERIES'):
            WorkspaceConfig.load({'CS_DATA_DIR':str(tmp_path), 'CS_DB_ENGINE_SERIES':bad})


def test_hosted_authentication_stays_hosted(tmp_path):
    log = []
    cfg = WorkspaceConfig(mode='hosted', url='wss://example.test/rpc', username='appuser', password='private', data_dir=tmp_path)
    bridge = AsyncSurrealBridge(cfg.url, factory=lambda url: FakeAsyncSurreal(url, {}, log))
    with SurrealWorkspace(cfg, client=bridge, record_factory=lambda t, k: t+':'+k):
        assert log.index('signin') < next(i for i, v in enumerate(log) if isinstance(v, tuple) and v[0]=='use')
    assert 'private' not in json.dumps(cfg.public())


def test_embedded_rejects_signin_even_at_bridge_layer(tmp_path):
    with pytest.raises(ValueError, match='no server signin'):
        AsyncSurrealBridge('surrealkv://'+str(tmp_path/'db')).signin({'username':'root','password':'secret'})


def test_sync_lazy_upsert_also_executes_for_injected_clients(phone_files, tmp_path):
    class Lazy:
        def __init__(self, callback): self.callback = callback
        def execute(self): return self.callback()
    class LazySync(FakeSurreal):
        def upsert(self, rid, data):
            return Lazy(lambda: FakeSurreal.upsert(self, rid, data))
    with SurrealWorkspace(config(tmp_path), client=LazySync(), record_factory=lambda t, k: t+':'+k) as ws:
        ws.save_report(discover(LocalStorage(phone_files), provider='phone', keep=['+19062044529']))
        assert ws.list_packages()[0]['selection'] == 'keep'
        assert ws._list('cs_edge')
        snapshot = ws.snapshot()
    with SurrealWorkspace(config(tmp_path), client=LazySync(), record_factory=lambda t, k: t+':'+k) as other:
        other.import_snapshot(snapshot, explicit=True)
        assert other._list('cs_edge')
        assert other.list_packages()[0]['selection'] == 'keep'


def test_failed_context_enter_stops_loop(tmp_path):
    class Failing:
        async def __aenter__(self): raise RuntimeError('synthetic open failure')
        async def close(self): pass
    bridge = AsyncSurrealBridge('file://'+str(tmp_path/'db'), factory=lambda _: Failing())
    with pytest.raises(RuntimeError, match='synthetic'):
        bridge.connect()
    assert bridge._thread is None and bridge._loop is None


def test_graph_edge_cannot_change_endpoints(phone_files, tmp_path):
    with SurrealWorkspace(config(tmp_path), client=FakeSurreal(), record_factory=lambda t, k: t+':'+k) as ws:
        ws.save_report(discover(LocalStorage(phone_files), provider='phone'))
        edge = ws._list('cs_edge')[0]
        changed = {**edge, 'out':'cs_package:other'}
        with pytest.raises(ValueError, match='endpoints'):
            ws._write_edge(edge['unit_id'], changed)
        assert ws._read('cs_edge',edge['unit_id'])['out'] == edge['out']


def test_engine_series_4_accepts_a_4_server(tmp_path):
    """SurrealDB 4 cutover (2026-11-13): series 4 (or 4.0) connects to a 4.0.1 server; 3 is still accepted."""
    for series in ('4', '4.0'):
        fake = FakeSurreal()
        fake.version = lambda: 'surrealdb-4.0.1'
        cfg = WorkspaceConfig.load({'CS_DATA_DIR': str(tmp_path), 'CS_DB_ENGINE_SERIES': series})
        with SurrealWorkspace(cfg, client=fake, record_factory=lambda t, k: t+':'+k) as ws:
            assert ws.runtime_status()['engine_version'] == 'surrealdb-4.0.1'
            assert cfg.public()['required_engine_series'] == series
