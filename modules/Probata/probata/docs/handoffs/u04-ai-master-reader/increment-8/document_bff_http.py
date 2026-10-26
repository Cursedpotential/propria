"""Exercise actual U04 document BFF routes against isolated HTTP upstream records.
Inputs: synthetic source/actor. Outputs: assertions and JSON receipt. Effects: loopback requests only.
Choose for HTTP serialization and relay checks, not production Temporal acceptance.
"""
import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import httpx
from fastapi import FastAPI, Request
from app.config import settings
from app.runtime.context_sources import router

captured = []
scenario = {"mode": "normal"}
class Upstream(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        captured.append({"method": "POST", "path": self.path, "body": payload, "actor": self.headers.get("X-authentik-uid"), "key": self.headers.get("Idempotency-Key"), "auth": self.headers.get("Authorization") == "Bearer " + "s" * 64})
        self.send_response(202); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(json.dumps({"workflow_id": "context-source:synthetic", "run_id": "synthetic-run"}).encode())
    def do_GET(self):
        captured.append({"method": "GET", "path": self.path, "actor": self.headers.get("X-authentik-uid")})
        code = 503 if scenario["mode"] == "unavailable" else 200
        result = {"detail": "synthetic upstream unavailable"} if code == 503 else {"workflow_id": "context-source:other" if scenario["mode"] == "wrong" else "context-source:synthetic", "source_version_ref": "synthetic-version", "body_ref": "file:///synthetic/body.txt", "text": "Complete prose.\nUser: still prose.\n雪 🌳", "search_status": "verified"}
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(json.dumps(result).encode())

async def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    token = Path("synthetic-service-token").resolve(); token.write_text("s" * 64)
    settings.proffer_starter_url = f"http://127.0.0.1:{server.server_port}"
    settings.proffer_service_token_file = str(token)
    app = FastAPI()
    @app.middleware("http")
    async def synthetic_actor(request: Request, call_next):
        if request.headers.get("X-Synthetic-Anonymous") != "1":
            request.state.subject_uid, request.state.principal = "synthetic-owner", "synthetic-owner"
        return await call_next(request)
    app.include_router(router)
    checks = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://synthetic-bff") as client:
        source = {"source_ref": "upload://" + "a" * 64, "source_kind": "narrative", "declared_format": "plain_text", "title": "Synthetic account", "attribution": "owner_account"}
        for lineage in ({}, {"source_sha256": "b" * 64}, {"source_sha256": "c" * 64, "historical_source_version_id": "00000000-0000-4000-8000-000000000004"}):
            result = await client.post("/api/context/sources", json={**source, **lineage}, headers={"Idempotency-Key": "synthetic-submit"})
            assert result.status_code == 202, result.text
            sent = captured[-1]
            assert sent["actor"] == "synthetic-owner" and sent["auth"] and sent["key"] == "synthetic-submit"
            assert all(sent["body"][k] == v for k, v in {**source, **lineage}.items())
            assert bool(sent["body"].get("source_sha256")) == bool(lineage)
        before = len(captured)
        assert (await client.post("/api/context/sources?mode=DEV", json=source, headers={"Idempotency-Key": "dev-submit"})).status_code == 409
        assert len(captured) == before
        checks.append("original attribution and optional lineage forwarded through actual HTTP; Dev submission refused before dispatch")
        bad = await client.post("/api/context/sources", json={**source, "historical_source_version_id": "00000000-0000-4000-8000-000000000004"}, headers={"Idempotency-Key": "bad"})
        assert bad.status_code == 422
        path = "/api/context/sources/workflows/context-source:synthetic/document"
        result = await client.get(path)
        assert result.status_code == 200 and result.json()["text"] == "Complete prose.\nUser: still prose.\n雪 🌳"
        scenario["mode"] = "wrong"; assert (await client.get(path)).status_code == 502
        scenario["mode"] = "unavailable"; assert (await client.get(path)).status_code == 503
        scenario["mode"] = "normal"; assert (await client.get(path, headers={"X-Synthetic-Anonymous": "1"})).status_code == 401
        checks.append("exact Unicode read, wrong workflow, upstream failure and missing actor")
        resume = {"run_id": "synthetic-before", "source_version_ref": "synthetic-version"}
        for unused in range(2):
            result = await client.post(path + "/resume?mode=LIVE", json=resume, headers={"Idempotency-Key": "synthetic-resume"})
            assert result.status_code == 202, result.text
            assert captured[-1]["body"] == resume and captured[-1]["key"] == "synthetic-resume"
        assert captured[-1] == captured[-2]
        before = len(captured)
        assert (await client.post(path + "/resume?mode=DEV", json=resume, headers={"Idempotency-Key": "dev"})).status_code == 409
        assert (await client.post(path + "/resume", json={**resume, "generation": "override"}, headers={"Idempotency-Key": "bad"})).status_code == 422
        assert len(captured) == before
        checks.append("exact recovery references, stable retry, Dev pre-dispatch refusal, no generation override")
    server.shutdown(); server.server_close()
    print(json.dumps({"passed": True, "checks": checks, "upstream_requests": len(captured)}, indent=2))

asyncio.run(main())
