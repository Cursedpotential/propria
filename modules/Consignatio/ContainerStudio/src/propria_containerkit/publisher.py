"""Explicit platform bridge adapter, WITHOUT invented Propria endpoint contracts.

The platform owner configures a real endpoint that accepts UnitBundle v1 and
returns an exact hash+record-ID receipt. This client NEVER guesses platform
PostgreSQL schema or writes to existing Propria databases directly.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable, Any
from urllib.parse import urlsplit
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .workspace import SurrealWorkspace, UNIT_CONTRACT


@dataclass(frozen=True)
class PlatformTarget:
    url: str
    token: str | None = None
    allow_insecure_loopback: bool = False
    # Signed-in subject sent as X-Propria-Subject; the Probata Platform API's /v1/units/import requires it.
    subject: str | None = None

    def __post_init__(self):
        parts = urlsplit(self.url)
        if parts.scheme not in ("https", "http") or not parts.netloc or not parts.path or parts.path == "/":
            raise ValueError("Platform requires a configured absolute HTTPS ingestion endpoint")
        if parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError("No credentials, query strings or fragments in platform endpoint URL")
        if parts.scheme == "http" and not (self.allow_insecure_loopback and parts.hostname in ("127.0.0.1", "localhost", "::1")):
            raise ValueError("Platform publication requires HTTPS (or explicitly authorized loopback)")


class PlatformPublisher:
    """Synchronous adapter for owner-supplied ingest API (never auto-runs)."""

    def __init__(self, target: PlatformTarget, *, sender: Callable[[Request], dict] | None = None):
        self.target=target
        self.sender=sender or self._send

    @staticmethod
    def _send(request: Request) -> dict:
        # Never follow a redirect with sensitive bundle content or bearer tokens.
        class RejectRedirects(HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                raise HTTPError(req.full_url, code, "Refusing to redirect private unit bundle", headers, fp)
        with build_opener(RejectRedirects()).open(request, timeout=25) as response:
            if not 200 <= response.status < 300:
                raise RuntimeError(f"Platform rejected bundle: HTTP {response.status}")
            data=response.read(4096 * 1024 + 1)
        if len(data) > 4096 * 1024:
            raise ValueError("Platform acknowledgement too large")
        parsed=json.loads(data)
        if not isinstance(parsed, dict):
            raise ValueError("Platform acknowledgement must be a JSON object")
        return parsed

    def publish(self, workspace: SurrealWorkspace, outbox_id: str, *, explicit: bool = False) -> dict:
        if not explicit:
            raise PermissionError("Publication requires explicit --apply approval")
        row=workspace.get_outbox(outbox_id)
        if row is None:
            raise KeyError("Unknown staged unit")
        if row["state"] == "acknowledged":
            return {"outbox_id": outbox_id, "state": "acknowledged", "idempotent": True}
        if row["state"] != "pending":
            raise ValueError("Only pending outbox items may be published")
        bundle=row["payload"]
        if bundle.get("contract") != UNIT_CONTRACT:
            raise ValueError("Unsupported unit contract")
        payload=json.dumps({"bundle_hash": row["bundle_hash"], "bundle": bundle},ensure_ascii=False).encode("utf-8")
        headers={"Content-Type":"application/json", "X-Unit-Contract":UNIT_CONTRACT,
            "Idempotency-Key": outbox_id, "X-Unit-Bundle-SHA256": row["bundle_hash"]}
        if self.target.token:
            headers["Authorization"]="Bearer " + self.target.token
        if self.target.subject:
            headers["X-Propria-Subject"]=self.target.subject
        request=Request(self.target.url,data=payload,headers=headers,method="POST")
        receipt=self.sender(request)
        if not isinstance(receipt,dict):
            raise ValueError("Platform must return a JSON acknowledgement object")
        return workspace.acknowledge_outbox(outbox_id,receipt)
