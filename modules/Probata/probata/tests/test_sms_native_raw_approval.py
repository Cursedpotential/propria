"""Source-wide native raw publication retains the existing owner approval gate."""
from types import SimpleNamespace

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from server.api import cell_routes, message_progress, sms_routes


def test_native_raw_requires_owner_and_exact_source_pin(monkeypatch):
    app = FastAPI()
    calls = []
    owner = {"allowed": False}
    source = {"ready": True}
    digest = "1" * 64

    def require_owner(_request):
        if not owner["allowed"]:
            raise HTTPException(403, "Owner required")
        return SimpleNamespace(subject="fixture-owner")

    def document(package, member_limit):
        assert (package, member_limit) == ("pkg-fixture", 1)
        return {"adopted": True, "owner_container_id": "ctr_fixture"}

    def resolve(workspace, cell, *, package, revision):
        calls.append(("pin", cell, package, revision))
        if not source["ready"] or revision != ("immutable-source-version", digest):
            raise HTTPException(409, "Exact completed source required")
        return SimpleNamespace(
            proof={"holder": "matt"},
            key="fixture/usage.txt",
            store={"scheme": "seafile", "bucket": "fixture-vault", "pin": {"fixture": True}},
            size=123,
            version=revision[0],
        )

    async def submit(_request, payload, package, names, queue):
        calls.append(("submit", payload))
        return {"state": "queued"}

    async def no_thread_decision(*_args, **_kwargs):
        raise AssertionError("Carrier metadata or unresolved Photos is not a direct phone thread")

    monkeypatch.setattr(cell_routes, "owner", require_owner)
    monkeypatch.setattr(sms_routes, "_placement_service", lambda app: SimpleNamespace(workspace=SimpleNamespace(package_document=document)))
    monkeypatch.setattr(sms_routes, "resolve_sms", resolve)
    monkeypatch.setattr(sms_routes, "_sql", no_thread_decision)
    monkeypatch.setattr(sms_routes, "_setting", lambda _name: "fixture-vault-queue")
    monkeypatch.setattr(message_progress, "submit", submit)
    sms_routes.register_sms_routes(app)
    client = TestClient(app)
    url = "/v1/sms/packages/pkg-fixture/process"
    body = {"format": "google_fi_records_tsv", "expected_count": 47, "sha256": digest, "version": "immutable-source-version"}

    assert client.post(url, json=body).status_code == 403
    assert not calls
    owner["allowed"] = True
    assert client.post(url, json={**body, "thread_key": "+12025550123"}).status_code == 422
    assert not calls
    assert client.post(url, json={**body, "sha256": "2" * 64}).status_code == 409
    assert [call[0] for call in calls] == ["pin"]
    calls.clear()
    source["ready"] = False
    assert client.post(url, json=body).status_code == 409
    assert [call[0] for call in calls] == ["pin"]
    source["ready"] = True
    calls.clear()
    assert client.post(url, json=body).status_code == 200
    assert [call[0] for call in calls] == ["pin", "submit"]
    payload = calls[-1][1]
    assert payload["native"]["actor"] == "fixture-owner"
    assert payload["native"]["format"] == body["format"]
    assert payload["native"]["expected_count"] == body["expected_count"]
    assert payload["native"]["sha256"] == digest
    assert payload["native"]["thread_key"] == ""
    assert payload["source_b2_version_id"] == body["version"]
    assert payload["source_store"]["scheme"] == "seafile"

def test_archive_member_explicit_owner_route_only_for_whole_templates(monkeypatch):
    app=FastAPI()
    calls=[]
    owner={"allowed":False}
    digest="1"*64
    operation="b"*32

    def require_owner(_request):
        if not owner["allowed"]:
            raise HTTPException(403,"Owner required")
        return SimpleNamespace(subject="fixture-owner")

    def resolve(workspace, cell, *, package, revision, archive_member_operation):
        calls.append(("pin",cell,package,revision,archive_member_operation))
        if archive_member_operation != operation or revision != ("member-version",digest):
            raise HTTPException(409,"Verified derivative required")
        return SimpleNamespace(proof={"holder":"matt"},key="fixture/Original/usage.txt",
                               store={"scheme":"seafile","bucket":"fixture","pin":{"archive_lineage":{"proof":True}}},
                               size=123,version=revision[0])
    async def submit(_request,payload,package,names,queue):
        calls.append(("submit",payload))
        return {"state":"queued"}

    monkeypatch.setattr(cell_routes,"owner",require_owner)
    monkeypatch.setattr(sms_routes,"_placement_service",lambda app: SimpleNamespace(
        workspace=SimpleNamespace(package_document=lambda *a,**kw:{"adopted":True,"owner_container_id":"ctr_fixture"})))
    monkeypatch.setattr(sms_routes,"resolve_sms",resolve)
    monkeypatch.setattr(sms_routes,"_setting",lambda _name:"fixture-vault-queue")
    monkeypatch.setattr(message_progress,"submit",submit)
    sms_routes.register_sms_routes(app)
    client=TestClient(app)
    url="/v1/sms/packages/pkg-fixture/process"
    body={"format":"google_fi_records_tsv","expected_count":11,"sha256":digest,
          "version":"member-version","archive_member_operation":operation}
    assert client.post(url,json=body).status_code==403
    assert not calls
    owner["allowed"]=True
    assert client.post(url,json=body|{"format":"imessage_html","thread_key":"+12025550123"}).status_code==422
    assert not calls
    assert client.post(url,json=body|{"archive_member_operation":"c"*32}).status_code==409
    assert [call[0] for call in calls]==["pin"]
    calls.clear()
    assert client.post(url,json=body).status_code==200
    assert [call[0] for call in calls]==["pin","submit"]
    assert calls[-1][1]["native"]["archive_member_operation"]==operation
    assert calls[-1][1]["source_store"]["pin"]["archive_lineage"]=={"proof":True}
    # Caller cannot provide a forged lineage payload.
    assert client.post(url,json=body|{"archive_lineage":{"forged":True}}).status_code==422
