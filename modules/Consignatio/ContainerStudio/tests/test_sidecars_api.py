"""Keeps become issued package manifests; untouched source, downloadable sidecars."""
import io, json, zipfile
from fastapi.testclient import TestClient
from test_workspace import store, config
from propria_containerkit.api import create_app


def test_sidecar_zip_requires_keep_and_source_stays_untouched(phone_files,tmp_path):
    ws,_=store(tmp_path)
    before={x.relative_to(phone_files).as_posix():x.stat().st_size for x in phone_files.rglob('*') if x.is_file()}
    app=create_app(config=config(tmp_path),workspace=ws,scan_roots={'phone':phone_files})
    with TestClient(app) as c:
        c.post('/api/scans',json={'root_id':'phone','provider':'phone'}).raise_for_status()
        pkg=c.get('/api/packages').json()[0]
        cont=c.get('/api/containers').json()[0]
        assert c.get(f"/api/packages/{pkg['unit_id']}/manifest").status_code==409
        assert c.post('/api/triage',json={'package_ids':[pkg['unit_id']],'action':'keep'}).status_code==200
        manifest=c.get(f"/api/packages/{pkg['unit_id']}/manifest").json()
        assert manifest['manifest_type']=='package_manifest'
        assert manifest['selection']=='keep'
        assert c.get(f"/api/packages/{pkg['unit_id']}/manifest.yaml").text.startswith('schema_version:')
        response=c.get(f"/api/containers/{cont['unit_id']}/sidecars.zip")
        assert response.status_code==200
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            names=archive.namelist()
            assert '.propria/container.yaml' in names
            assert '.propria/manifest.json' in names
            assert f".propria/packages/{pkg['unit_id']}/package.yaml" in names
            assert '.propria/inventory.jsonl' in names
            docs=json.loads(archive.read('.propria/manifest.json'))
            assert pkg['unit_id'] in docs['package_ids']
    after={x.relative_to(phone_files).as_posix():x.stat().st_size for x in phone_files.rglob('*') if x.is_file()}
    assert after==before
