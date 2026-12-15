"""Serve the original Court Filing System release through its private MCP gateway."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote
from uuid import UUID, uuid4

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.responses import FileResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

RELEASE = Path("/release")
PLUGIN = "court-filing-system-1.1.0/plugins/court-filing-system"
PACKAGE = RELEASE / PLUGIN
DRAFTS = Path("/drafts")
LIBRARY_URL = os.environ["COURT_FILING_SYSTEM_LIBRARY_URL"].rstrip("/")
sys.path.insert(0, str(PACKAGE / "scripts"))

from court_packet import PacketError, render_scao_form

catalog = json.loads((PACKAGE / "catalog/forms.json").read_text(encoding="utf-8"))
mcp = FastMCP(
    "Court Filing System", stateless_http=True, json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["court-filing-system.int.mitechconsult.com"],
    ),
)


@mcp.tool()
def search_forms(query: str) -> dict:
    """Search the Michigan SCAO catalog by exact form number or title words."""
    form_id = "".join(query.upper().split())
    words = re.findall(r"\w+", query.casefold())
    exact = catalog["forms"].get(form_id)
    if exact:
        matches = [exact]
    else:
        matches = [
            form for form in catalog["forms"].values()
            if words and all(word in form["title"].casefold() for word in words)
        ]
    return {"catalog_as_of": catalog["as_of"], "total": len(matches), "forms": matches[:25]}


@mcp.tool()
def find_templates(query: str = "") -> list[dict[str, str]]:
    """Find editable Court Filing System templates. An empty query lists all templates."""
    words = re.findall(r"\w+", query.casefold())
    results = []
    for path in sorted((PACKAGE / "assets").glob("*.html")):
        title = path.stem.split("_", 1)[-1].replace("_", " ")
        if all(word in f"{path.name} {title}" for word in words):
            results.append({
                "title": title,
                "filename": path.name,
                "url": f"{LIBRARY_URL}/{PLUGIN}/assets/{quote(path.name)}",
            })
    return results


def acquire(form_id: str, dest: Path) -> tuple[Path, dict]:
    form_id = "".join(form_id.upper().split())
    form = catalog["forms"].get(form_id)
    if not form:
        raise ValueError("Unknown form ID. Search the SCAO catalog first.")
    acquired = subprocess.run(
        [sys.executable, str(PACKAGE / "scripts/forms.py"), "acquire", form_id, str(dest)],
        capture_output=True,
        text=True,
        timeout=100,
    )
    if acquired.returncode:
        raise ValueError(acquired.stderr.strip() or "Official form acquisition failed.")
    receipt = json.loads((dest / f"{form_id}.source.json").read_text(encoding="utf-8"))
    return dest / form["filename"], receipt


@mcp.tool()
def inspect_form(form_id: str) -> dict:
    """Check the current official PDF revision and return the exact field names and source hash."""
    with TemporaryDirectory() as temporary:
        _, receipt = acquire(form_id, Path(temporary))
    return receipt


@mcp.tool()
def fill_form(form_id: str, source_sha256: str, fields: dict[str, str | bool]) -> dict:
    """Fill the inspected official PDF using explicitly supplied values and return a private draft link."""
    if not fields:
        raise ValueError("Supply at least one official PDF field and its value.")
    with TemporaryDirectory(dir=DRAFTS) as temporary:
        work = Path(temporary)
        source, receipt = acquire(form_id, work)
        if receipt["sha256"] != source_sha256:
            raise ValueError("The official PDF changed. Inspect the form again before filling.")
        if not receipt["fillable"]:
            raise ValueError("The official PDF has no fillable fields.")
        (work / "values.json").write_text(json.dumps(fields), encoding="utf-8")
        output = work / "draft.pdf"
        try:
            render_scao_form(
                work, {"id": receipt["form_id"], "form_data": "values.json"},
                source, output, "blank", None,
            )
        except PacketError as error:
            raise ValueError(str(error)) from error
        draft_id = uuid4()
        with output.open("rb") as draft:
            draft_sha256 = hashlib.file_digest(draft, "sha256").hexdigest()
        output.chmod(0o600)
        output.replace(DRAFTS / f"{draft_id}.pdf")
    return {
        "form_id": receipt["form_id"],
        "revision": receipt["revision"],
        "official_url": receipt["official_url"],
        "source_sha256": source_sha256,
        "draft_sha256": draft_sha256,
        "draft_url": f"{LIBRARY_URL}/drafts/{draft_id}",
        "status": "unsigned draft",
    }


def download_draft(request):
    draft_id: UUID = request.path_params["draft_id"]
    draft = DRAFTS / f"{draft_id}.pdf"
    if not draft.is_file():
        return Response(status_code=404)
    return FileResponse(
        draft, media_type="application/pdf", filename="scao-draft.pdf",
        headers={"Cache-Control": "private, no-store"},
    )


mcp_app = mcp.streamable_http_app()
app = Starlette(
    routes=[
        Route("/drafts/{draft_id:uuid}", download_draft),
        Mount("/", app=mcp_app),
    ],
    lifespan=mcp_app.router.lifespan_context,
)
mcp_app.mount("/", StaticFiles(directory=RELEASE, html=True))
