"""Container Studio Accept on the Platform API side (plan C4): bundle checks and the /v1/units/import door.

Nothing is mocked. The hash and outbox-ID formulas are checked against the real kit. Route tests run the real
AcceptService with settings removed, so each answer is the clear error a missing setting gives in production. The
end-to-end Accept (SurrealDB intake/context, Temporal, casebible) is the C4 live proof on the server.
"""

from __future__ import annotations

import json
import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

pytest.importorskip("propria_containerkit", reason="Container Studio kit is not installed in this environment")

from propria_containerkit.workspace import UNIT_CONTRACT, digest_id

from server.studio.accept import AcceptError, AcceptService, bundle_hash, check_bundle, outbox_id_for, register_accept


def _bundle() -> dict:
    return {
        "contract": UNIT_CONTRACT,
        "container": {"id": "ctr_1", "provider": "phone", "export_key": "+1"},
        "packages": [{"id": "pkg_1", "selection": "keep"}],
        "occurrences": [],
        "findings": [],
        "note": "é",
    }


def _body(bundle: dict) -> tuple[bytes, dict[str, str]]:
    digest = bundle_hash(bundle)
    headers = {
        "Idempotency-Key": outbox_id_for(bundle["container"]["id"], digest),
        "X-Unit-Contract": UNIT_CONTRACT,
        "X-Unit-Bundle-SHA256": digest,
        "X-Propria-Subject": "subject_test",
        "Content-Type": "application/json",
    }
    return json.dumps({"bundle_hash": digest, "bundle": bundle}, ensure_ascii=False).encode(), headers


def test_hash_and_outbox_id_match_the_kit() -> None:
    bundle = _bundle()
    serialized = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    import hashlib

    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()  # the kit's stage_for_platform formula
    assert bundle_hash(bundle) == digest
    assert outbox_id_for("ctr_1", digest) == digest_id("outbox", "ctr_1", digest)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda b: b.update(contract="other/v1"), "contract"),
        (lambda b: b.update(packages=[]), "Keep"),
        (lambda b: b["container"].update(id=""), "no container"),
    ],
)
def test_check_bundle_refuses_with_a_named_reason(change, message) -> None:
    bundle = _bundle()
    change(bundle)
    digest = bundle_hash(bundle)
    with pytest.raises(AcceptError, match=message):
        check_bundle(bundle, digest, outbox_id_for(bundle["container"].get("id") or "", digest))


def test_check_bundle_refuses_a_tampered_bundle_and_a_foreign_key() -> None:
    bundle = _bundle()
    digest = bundle_hash(bundle)
    assert check_bundle(bundle, digest, outbox_id_for("ctr_1", digest)) == "ctr_1"
    with pytest.raises(AcceptError, match="SHA-256"):
        check_bundle({**bundle, "note": "edited"}, digest, outbox_id_for("ctr_1", digest))
    with pytest.raises(AcceptError, match="Idempotency-Key"):
        check_bundle(bundle, digest, "not-the-outbox")


def _client(monkeypatch: pytest.MonkeyPatch, **env: str) -> TestClient:
    for name in list(os.environ):
        if name.startswith(("PROPRIA_CONTEXT_SURREAL_", "TEMPORAL_", "PROFFER_MATTER_ID", "PROPRIA_WORKSPACE_")):
            monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    app = FastAPI()
    register_accept(app, AcceptService(env=dict(os.environ)))
    return TestClient(app)


def test_import_names_the_missing_matter_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    body, headers = _body(_bundle())
    response = _client(monkeypatch).post("/v1/units/import", content=body, headers=headers)
    assert response.status_code == 503 and "PROFFER_MATTER_ID" in response.json()["detail"]


def test_import_names_the_missing_catalog_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    body, headers = _body(_bundle())
    client = _client(monkeypatch, PROFFER_MATTER_ID="8c1d3c55-0000-4000-8000-000000000001")
    response = client.post("/v1/units/import", content=body, headers=headers)
    assert response.status_code == 503 and "PROPRIA_CONTEXT_SURREAL_URL" in response.json()["detail"]


def test_import_refuses_before_any_write(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch, PROFFER_MATTER_ID="8c1d3c55-0000-4000-8000-000000000001")
    body, headers = _body(_bundle())
    assert (
        client.post("/v1/units/import", content=body, headers={**headers, "X-Unit-Bundle-SHA256": "0" * 64}).status_code
        == 422
    )
    assert (
        client.post("/v1/units/import", content=body, headers={**headers, "X-Propria-Subject": ""}).status_code == 403
    )
    assert client.post("/v1/units/import", content=body, headers={**headers, "Idempotency-Key": "x"}).status_code == 422
    assert client.post("/v1/units/import", content=b"{", headers=headers).status_code == 422


def test_write_import_stores_once_and_refuses_a_different_bundle_under_the_same_key() -> None:
    import asyncio

    from surrealdb import AsyncSurreal

    from server.studio.accept import write_import

    async def run() -> None:
        async with AsyncSurreal("mem://") as db:
            await db.use("intake", "context")
            bundle = _bundle()
            digest = bundle_hash(bundle)
            key = outbox_id_for("ctr_1", digest)
            assert await write_import(db, key, digest, bundle, "subject_test") is True
            assert await write_import(db, key, digest, bundle, "subject_test") is False
            rows = (await db.query("SELECT * FROM context_container_import;"))[0]
            assert len(rows) == 1 and json.loads(rows[0]["bundle_json"]) == bundle
            with pytest.raises(AcceptError, match="different bundle"):
                await write_import(db, key, "f" * 64, bundle, "subject_test")

    asyncio.run(run())
