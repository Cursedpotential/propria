# Byline: local Vault copy without compressed/uncompressed folders, Claude Code · Opus 5.5 · 2026-11-13
from __future__ import annotations
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
import pytest
from propria_containerkit.models import InventoryRow
from propria_containerkit.catalog import MemoryIndex,CatalogQuery
from propria_containerkit.engine import discover_from_catalog,discover
from propria_containerkit.storage import LocalStorage,S3Storage
from propria_containerkit.inventory import scan_storage
from propria_containerkit.manifest import write_sidecars
from propria_containerkit.paths import safe_key
from propria_containerkit.compare import compare_message_docs
from propria_containerkit.rules import propose_rule,test_rule as evaluate_rule,approve_rule
from propria_containerkit.vault import copy_verified_container


def test_catalog_only_never_claims_packages():
    ix=MemoryIndex([InventoryRow(uri='s3://bucket/one',path='+12345678901.zip',size=100)])
    r=discover_from_catalog(ix,CatalogQuery(),provider='phone')
    assert len(r.containers)==1 and len(r.packages)==1
    assert r.packages[0].confidence=='candidate' and r.packages[0].selection=='pending'
    assert r.status=='catalog_only_candidates'
    assert any(x['code']=='content_not_inspected' for x in r.unresolved)


def test_sidecars_external_and_no_source_writes(snapchat_files,tmp_path):
    original=sorted(p.relative_to(snapchat_files).as_posix() for p in snapchat_files.rglob('*') if p.is_file())
    # Keep the chat-history JSON package by its key (HARD RULES 2026-11-16 02:05: one package per file or folder with
    # its dependents). Claude Code · Opus 5.5 · S5b.
    report=discover(LocalStorage(snapchat_files),provider='snapchat',keep=['json/chat_history.json'])
    with pytest.raises(ValueError):write_sidecars(report,snapchat_files/'.propria',source_root=snapchat_files)
    output=tmp_path/'manifests';w=write_sidecars(report,output,source_root=snapchat_files)
    assert w[0]['packages']>0
    c=report.containers[0]
    sidecar=output/c.id/'.propria'
    data=json.loads((sidecar/'manifest.json').read_text())
    assert 'unassigned_in_packages' in data
    assert (sidecar/'container.yaml').exists()
    assert any(x.selection=='keep' for x in report.packages)
    if w[0]['inventory_format'].startswith('jsonl'):
        assert (sidecar/'inventory.jsonl').exists() and not (sidecar/'inventory.parquet').exists()
    after=sorted(p.relative_to(snapchat_files).as_posix() for p in snapchat_files.rglob('*') if p.is_file())
    assert original==after


def test_source_copy_verified(phone_files,tmp_path):
    report=discover(LocalStorage(phone_files),provider='phone')
    vault=tmp_path/'vault'
    with pytest.raises(PermissionError):copy_verified_container(report.containers[0],phone_files,vault)
    r=copy_verified_container(report.containers[0],phone_files,vault,explicit=True)
    assert len(r['files'])==len(report.containers[0].members)
    assert (vault/'containers'/report.containers[0].id/'+19062044529.zip').exists()  # no subfolders (owner 2026-11-13)
    assert (vault/'containers'/report.containers[0].id/'+19062044529.txt').exists()
    assert all(x['status']=='already_verified' for x in copy_verified_container(report.containers[0],phone_files,vault,explicit=True)['files'])


def test_unsafe_keys():
    for key in ('../evil','/abs','a//b','C:/x','a/./b','a/../b','a\\b'):
        with pytest.raises(ValueError):safe_key(key)


def test_zip_with_traversal_is_flagged(tmp_path):
    root=tmp_path/'src';root.mkdir()
    with zipfile.ZipFile(root/'strange.zip','w') as z:
        z.writestr('../escaping.txt',b'bad')
        z.writestr('safe.txt',b'ok')
    rows=scan_storage(LocalStorage(root),inspect_zip=True)
    assert any(r.kind=='inspection_issue' and r.metadata['code']=='unsafe_zip_path' for r in rows)
    assert any(r.kind=='archive_member' and r.path=='safe.txt' for r in rows)


def test_compare_fields_do_not_assume_later_complete():
    left={'p':[{'From':'p','Created(microseconds)':1,'Content':'A'},{'From':'p','Created(microseconds)':2,'Content':'B'}]}
    right={'p':[{'From':'p','Created(microseconds)':1,'Content':'A'},{'From':'p','Created(microseconds)':3,'Content':'C'}]}
    res=compare_message_docs(left,right)
    assert (res['shared_records'],res['only_left'],res['only_right'])==(1,1,1)
    assert 'not be more complete' in res['note']


def test_rule_draft_review_and_approval():
    rule=propose_rule(['inbox/a.txt','inbox/b.txt'],['elsewhere/c.txt'],provider='generic')
    check=evaluate_rule(rule)
    assert check['ready_for_review'] and rule.status=='draft'
    with pytest.raises(ValueError):approve_rule(rule,actor='',reason='test')
    approve_rule(rule,actor='owner',reason='scoped test')
    assert rule.status=='approved' and rule.approval['actor']=='owner'


def test_cli_read_only_and_save(snapchat_files,tmp_path):
    import os
    out=tmp_path/'sidecars'
    env={**os.environ,'PYTHONPATH':str(Path(__file__).parents[1]/'src')}
    cmd=[sys.executable,'-m','propria_containerkit','scan','--root',str(snapchat_files),'--provider','snapchat']
    r=subprocess.run(cmd,env=env,capture_output=True,text=True,check=True)
    assert json.loads(r.stdout)['summary']['packages']==8  # one per file or folder with its dependents (HARD RULES, S5b 2026-11-16)
    assert not out.exists()
    r=subprocess.run(cmd+['--write-sidecars','--output',str(out),'--keep','json/chat_history.json'],env=env,capture_output=True,text=True,check=True)
    assert json.loads(r.stdout)['summary']['kept_packages']>=1
    assert out.exists()


class _Body(io.BytesIO):pass
class _Client:
    def __init__(self, data):self.data=data;self.ranges=[]
    def head_object(self,**kw):return {'ContentLength':len(self.data),'ETag':'fake-etag'}
    def get_object(self,**kw):
        start,end=map(int,kw['Range'].removeprefix('bytes=').split('-'))
        self.ranges.append((start,end))
        return {'Body':_Body(self.data[start:end+1])}


def test_s3_range_zip_read(tmp_path):
    from propria_containerkit.reader import SourceReader
    mem=io.BytesIO()
    with zipfile.ZipFile(mem,'w') as z:z.writestr('archive_browser.html','<html></html>')
    c=_Client(mem.getvalue());s=S3Storage(bucket='test',client=c)
    assert SourceReader(s).zip_members('file.zip')[0][0]=='archive_browser.html'
    assert c.ranges
    assert max(e-b+1 for b,e in c.ranges)<=1024*1024


def test_bulk_triage_by_name_and_group_guard(facebook_files):
    from propria_containerkit.triage import apply_triage
    report=discover(LocalStorage(facebook_files),provider='facebook')
    # The detector parses no participants any more (HARD RULE, S5 2026-11-16): one package per thread folder, kept by its key;
    # the group guard still holds when participant labels come from elsewhere (processing). Claude Code · Opus 5.5.
    p=report.packages[0]
    assert 'participants' not in p.identity
    audit=apply_triage(report,{'keep':{'counterparts':[p.group_key]}})
    assert p.selection=='keep'
    assert len(audit)>=1 and all(a['source_files_changed'] is False for a in audit)
    p.selection='pending'
    p.identity['participants']=['Alice','Me','Person C']
    apply_triage(report,{'keep':{'people':['Alice']}})
    assert p.selection=='pending'
    apply_triage(report,{'overrides':{p.group_key:'keep'}})
    assert p.selection=='keep'


def test_pending_package_not_written_as_registered(snapchat_files,tmp_path):
    r=discover(LocalStorage(snapchat_files),provider='snapchat')
    w=write_sidecars(r,tmp_path/'external',source_root=snapchat_files)
    assert w[0]['packages']==0
    c=r.containers[0]
    side=tmp_path/'external'/c.id/'.propria'
    manifest=json.loads((side/'manifest.json').read_text())
    assert manifest['package_ids']==[]
    assert manifest['discovered_package_candidates']==len(r.packages)
    assert not (side/'packages').exists()
