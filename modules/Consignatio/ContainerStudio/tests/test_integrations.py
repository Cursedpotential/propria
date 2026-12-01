"""Integration interfaces tested with fake services; no production credentials."""
import json
import subprocess
import sys
import os
from pathlib import Path
import pytest
from propria_containerkit.drive import GoogleDriveStorage
from propria_containerkit.engine import discover
from propria_containerkit.storage import LocalStorage
from propria_containerkit.manifest import write_sidecars
from propria_containerkit.plugin_sdk import PluginRegistry,builtin_manifest,PluginManifest


class Request:
    def __init__(self,result):self.result=result
    def execute(self):return self.result
class Files:
    def __init__(self):self.calls=[]
    def list(self,**kw):
        self.calls.append(kw)
        if kw['q'].startswith("'root'"):
            if not kw['pageToken']:
                return Request({'files':[{'id':'folder','name':'extract','mimeType':'application/vnd.google-apps.folder'},
                                          {'id':'txt','name':'+12345678901.txt','mimeType':'text/plain','size':'10'}],
                                'nextPageToken':'next'})
            return Request({'files':[{'id':'pdf','name':'+12345678901.pdf','mimeType':'application/pdf','size':'9'}]})
        return Request({'files':[{'id':'nested','name':'example.html','mimeType':'text/html','size':'4'}]})
    def get_media(self,**kw):return Request(b'data')
class Service:
    def __init__(self):self.f=Files()
    def files(self):return self.f


def test_google_drive_read_only_pagination_and_id_preservation():
    service=Service()
    d=GoogleDriveStorage('root',service=service)
    result=list(d.list())
    assert len(result)==3
    assert {x.uri for x in result}=={'gdrive://txt','gdrive://pdf','gdrive://nested'}
    assert len([x for x in service.f.calls if x['q'].startswith("'root'")])==2
    with d.open('extract/example.html') as h:assert h.read()==b'data'
    with pytest.raises(PermissionError):d.write('another',None,1)


def test_package_schema_and_repeatable_sidecars(phone_files,tmp_path):
    schema=pytest.importorskip('jsonschema')
    root=Path(__file__).parents[1]
    r=discover(LocalStorage(phone_files),provider='phone',keep=['+19062044529'])
    out=tmp_path/'sidecars';write_sidecars(r,out,source_root=phone_files)
    loc=out/r.containers[0].id/'.CELL'
    c=json.loads((loc/'manifest.json').read_text())
    p=json.loads((next((loc/'packages').iterdir())/'.PACK'/'manifest.json').read_text())
    vault=json.loads((out/'.valt'/'manifest.json').read_text())
    assert (out/vault['cells'][0]['manifest']).resolve() == (loc/'manifest.json').resolve()
    cs=json.loads((root/'schemas/container-manifest.schema.json').read_text())
    ps=json.loads((root/'schemas/package-manifest.schema.json').read_text())
    schema.Draft202012Validator(cs).validate(c)
    schema.Draft202012Validator(ps).validate(p)
    before={x.relative_to(out).as_posix():x.read_bytes() for x in out.rglob('*') if x.is_file()}
    write_sidecars(r,out,source_root=phone_files)
    after={x.relative_to(out).as_posix():x.read_bytes() for x in out.rglob('*') if x.is_file()}
    assert before==after


def test_new_provider_writes_inert_plugin_template(tmp_path):
    env={**os.environ,'PYTHONPATH':str(Path(__file__).parents[1]/'src')}
    cmd=[sys.executable,'-m','propria_containerkit','new-provider','my_new_provider','--output',str(tmp_path)]
    result=subprocess.run(cmd,capture_output=True,text=True,env=env,check=True)
    info=json.loads(result.stdout)
    assert info['registered'] is False
    directory=tmp_path/'my_new_provider'
    assert (directory/'plugin.json').exists()
    assert (directory/'plugin.py').exists()
    with pytest.raises(PermissionError):
        registry=PluginRegistry()
        class Example:
            name='my_new_provider';version='0.0.1-draft'
        manifest=PluginManifest.from_dict(json.loads((directory/'plugin.json').read_text()))
        registry.register(Example(),manifest)


def test_google_takeout_copy_named_folders_not_automerged():
    from propria_containerkit.grouping import group_containers
    keys=['Takeout 3/Google Account/ChangeHistory.html',
          'Takeout 3 (copy 1)/Google Account/ChangeHistory.html']
    result=group_containers(keys,provider='google_takeout',source_identity='fixture')
    assert len(result.containers)==2
    assert result.containers[0].id!=result.containers[1].id
