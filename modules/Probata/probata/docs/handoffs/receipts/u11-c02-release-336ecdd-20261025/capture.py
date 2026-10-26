import json, pathlib
from app.repo import imported_pg as pg
from app.runtime import imported as runtime
from fastapi import FastAPI
from fastapi.testclient import TestClient

base=pathlib.Path('/home/kasm-user/wb-u11-release-20261025')
for name,value in dict(imported_pg_host='wb-u11-release-pg-20261025',imported_pg_port=5432,imported_pg_database='wb_u11_20261025',imported_pg_user='postgres',imported_pg_password_file=str(base/'postgres.password')).items():
    setattr(pg.settings,name,value)
app=FastAPI();app.include_router(runtime.router)
client=TestClient(app);responses={}
for kind in ['all','no_person','unconfirmed']:
    result=client.get('/api/imported/unknown-numbers',params={'kind':kind})
    assert result.status_code==200
    responses[kind]=result.json()
(base/'receipts/api-readback.json').write_text(json.dumps(responses,indent=2))
try:
    import main
except Exception as exc:
    (base/'receipts/full-app-import.json').write_text(json.dumps({'passed':False,'exception':type(exc).__name__,'reason':str(exc)},indent=2))
else:
    (base/'receipts/full-app-import.json').write_text(json.dumps({'passed':True,'note':'import only; protected app not started'}))
