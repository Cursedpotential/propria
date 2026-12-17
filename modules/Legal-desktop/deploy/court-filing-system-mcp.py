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
from mcp.types import ToolAnnotations, CallToolResult, TextContent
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


READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False)


@mcp.tool(annotations=READ)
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


from html.parser import HTMLParser
from base64 import b64encode
from functools import lru_cache
import time
import pymupdf
from starlette.responses import HTMLResponse, JSONResponse

URI = "ui://court-filing-system/documents-v1.html"
workflows = json.loads((PACKAGE / "catalog/workflows.json").read_bytes())
library_files = {}
for category, pattern in (
    ("skill", "skills/*/SKILL.md"), ("command", "commands/*.md"),
    ("reference", "references/*"), ("ledger", "assets/*.csv"),
    ("agent", "agents/*.md"), ("schema", "schemas/*.json"),
):
    for path in sorted(PACKAGE.glob(pattern)):
        if path.is_file() and path.suffix in {".md", ".json", ".csv", ".html"}:
            name = path.parent.name if category == "skill" else path.name
            library_files[category, name] = path


def asset_url(path):
    return f"{LIBRARY_URL}/{PLUGIN}/{quote(path.relative_to(PACKAGE).as_posix())}"


def guide_text(kind, key):
    if kind == "workflow" and key in workflows["workflows"]:
        row = workflows["workflows"][key]
        lines = [row["title"], ", ".join(row["jurisdictions"]),
                 "Release review date " + row["reviewed_on"], workflows["policy"]]
        for req in row["requirements"]:
            subject = req.get("form_id") or req["relationship"].replace("_", " ").title()
            basis = req["basis_type"].replace("_", " ")
            details = [subject, req["classification"], basis, req.get("condition"),
                       req["reason"], req["authority"], req["authority_url"]]
            lines.append(" · ".join(str(value) for value in details if value))
        lines.append(row.get("notes", ""))
        return "\n\n".join(filter(None, lines))
    path = library_files.get((kind, key))
    if not path:
        raise ValueError("Select a guide from the installed release.")
    text = path.read_bytes().decode("utf-8-sig")
    if path.suffix == ".html":
        parser = TemplateText()
        parser.feed(text)
        return "\n".join(parser.parts)
    return text


DOCUMENTS = {
    "forms": [dict(id=key, title=row["title"], url=row["official_url"],
                   revision=row["revision"]) for key, row in catalog["forms"].items()],
    "templates": [dict(id=row["filename"], title=row["title"].title(), url=row["url"])
                  for row in find_templates()],
    "guides": [
        dict(kind="workflow", id=key, title=row["title"],
             url=asset_url(PACKAGE / "catalog/workflows.json"),
             revision=row["reviewed_on"], motion=row["motion"],
             forms=[r["form_id"] for r in row["requirements"] if r.get("form_id")])
        for key, row in workflows["workflows"].items()
    ] + [
        dict(kind=kind, id=key, title=Path(key).stem.replace("-", " ").title(),
             url=asset_url(path)) for (kind, key), path in library_files.items()
    ],
}
PICKER = Path(__file__).with_name("documents.html").read_text(encoding="utf-8").replace(
    "__COURT_DATA__", json.dumps(DOCUMENTS).replace("<", "\\u003c")
)


@mcp.resource(URI, name="Michigan Court Documents", mime_type="text/html;profile=mcp-app",
              meta={"ui": {"prefersBorder": True, "csp": {"connectDomains": [], "resourceDomains": []}}})
def picker() -> str:
    return PICKER


class TemplateText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())


@lru_cache(maxsize=6)
def blank_pdf(form_id, window):
    # Only blank public originals stay in RAM between page requests.
    with TemporaryDirectory() as temporary:
        path, receipt = acquire(form_id, Path(temporary))
        return path.read_bytes(), receipt["sha256"]


def load_page(kind: str, id: str, page: int = 1) -> dict:
    """UI helper for page images in the picker. For searches and opening the picker use search_forms. A preview never submits or modifies a filing."""
    if kind in {"workflow", "skill", "command", "agent", "reference", "ledger", "schema"}:
        text = guide_text(kind, id)
        pages = max(1, (len(text) + 8999) // 9000)
        if not 1 <= page <= pages:
            raise ValueError("Page outside guide.")
        return {"pages": pages, "text": text[9000*(page-1):9000*page],
                "sha256": hashlib.sha256(text.encode()).hexdigest()}
    if kind == "template" and page == 1 and any(row["id"] == id for row in DOCUMENTS["templates"]):
        parser = TemplateText()
        parser.feed((PACKAGE / "assets" / id).read_text(encoding="utf-8"))
        return {"pages": 1, "text": "\n\n".join(parser.parts)}
    if kind != "form" or id not in catalog["forms"]:
        raise ValueError("Select a document from this catalog.")
    content, digest = blank_pdf(id, int(time.monotonic() // 300))
    with pymupdf.open(stream=content, filetype="pdf") as pdf:
        if not 1 <= page <= len(pdf):
            raise ValueError("Page outside document.")
        picture = pdf[page - 1].get_pixmap(dpi=112, alpha=False)
        return {"pages": len(pdf), "sha256": digest,
                "image": b64encode(picture.tobytes("jpeg", jpg_quality=84)).decode("ascii")}


@mcp.tool(annotations=READ, meta={"ui": {"visibility": ["app", "model"]}})
def browse_documents(kind: str, id: str, page: int = 1, part: int = 0) -> CallToolResult:
    """Read one page fragment by kind and ID from search_forms, including workflow, skill, reference, command, ledger, agent, schema, template or form."""
    data = load_page(kind, id, page)
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
    pieces = [payload[i:i + 48000] for i in range(0, len(payload), 48000)]
    if not 0 <= part < len(pieces):
        raise ValueError("Page fragment outside document")
    # Preserve JSON across ContextForge's text encoder and per-result limit.
    text = f"PAGE/{len(pieces)}/{data.get('sha256', 'template')}/" + pieces[part]
    return CallToolResult(content=[TextContent(type="text", text=text)])


def preview(request):
    try:
        result = load_page(request.query_params["kind"], request.query_params["id"],
                                  int(request.query_params.get("page", "1")))
        return JSONResponse(result, headers={"Cache-Control": "private, no-store"})
    except (KeyError, ValueError, subprocess.TimeoutExpired):
        return JSONResponse({"error": "Document unavailable. Open the original or try again."}, status_code=422)


def library(request):
    return HTMLResponse(PICKER, headers={"Cache-Control": "private, no-store"})


@mcp.tool(annotations=READ, meta={"ui": {"resourceUri": URI, "visibility": ["app", "model"]},
                                 "ui/resourceUri": URI, "openai/outputTemplate": URI})
def search_forms(query: str = "") -> dict:
    """Open the court document picker. Search forms, templates, workflows and guides by number, title or ID. Empty query opens the full library."""
    form_id = "".join(query.upper().split())
    words = re.findall(r"[^\W_]+", query.casefold())
    exact = catalog["forms"].get(form_id)
    if exact:
        matches = [exact]
    else:
        matches = [
            form for form in catalog["forms"].values()
            if all(word in f"{form['form_id']} {form['title']} official scao form".casefold() for word in words)
        ]
    guides = [row for row in DOCUMENTS["guides"] if all(
        word in " ".join([row["kind"], row["id"], row["title"], *row.get("forms", [])]).casefold()
        for word in words)]
    templates = [row for row in DOCUMENTS["templates"] if all(
        word in f"{row['id']} {row['title']} private editable template".casefold()
        for word in words)]
    # Multiple full index records can erase the end of the response at the gateway.
    forms = matches if exact else [
        {k: form[k] for k in ("form_id", "title", "revision", "official_url")}
        for form in matches[:25]
    ]
    return {"query": query, "catalog_as_of": catalog["as_of"], "total": len(matches),
            "forms": forms, "templates": templates,
            "guide_count": len(guides), "guides": guides[:20]}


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


@mcp.tool(annotations=READ)
def inspect_form(form_id: str) -> dict:
    """Check the current official PDF revision and return the exact field names and source hash."""
    with TemporaryDirectory() as temporary:
        _, receipt = acquire(form_id, Path(temporary))
    return receipt


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False))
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
        Route("/", library),
        Route("/preview", preview),
        Route("/drafts/{draft_id:uuid}", download_draft),
        Mount("/", app=mcp_app),
    ],
    lifespan=mcp_app.router.lifespan_context,
)
mcp_app.mount("/", StaticFiles(directory=RELEASE, html=True))
