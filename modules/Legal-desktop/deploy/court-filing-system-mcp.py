"""Serve the original Court Filing System release through its private MCP gateway."""

import ast
import hashlib
import json
import os
from pathlib import Path
from inspect import Parameter, signature
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from urllib.parse import quote
from uuid import UUID, uuid4

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations, CallToolResult, TextContent
from pydantic import ConfigDict, ValidationError, create_model
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

RELEASE = Path("/release")
PLUGIN = "court-filing-system-1.1.0/plugins/court-filing-system"
PACKAGE = RELEASE / PLUGIN
DRAFTS = Path("/drafts")
LIBRARY_URL = os.environ["COURT_FILING_SYSTEM_LIBRARY_URL"].rstrip("/")
sys.path.insert(0, str(PACKAGE / "scripts"))

from court_packet import PacketError, official_field_value, render_scao_form, sha256_file

catalog = json.loads((PACKAGE / "catalog/forms.json").read_text(encoding="utf-8"))
mcp = FastMCP(
    "Court Filing System", stateless_http=True, json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["court-filing-system.int.mitechconsult.com"],
    ),
)


READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False)
PRIVATE = {"Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer"}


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
              meta={"openai/ui": {"availableDisplayModes": ["inline", "fullscreen"]},
                    "ui": {"prefersBorder": True, "csp": {"connectDomains": [], "resourceDomains": []}}})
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


def inspect_form(form_id: str) -> dict:
    """Check the current official PDF revision and return the exact field names and source hash."""
    with TemporaryDirectory() as temporary:
        _, receipt = acquire(form_id, Path(temporary))
    return receipt


def fill_form(form_id: str, source_sha256: str, fields: dict[str, str | bool]) -> dict:
    """Save owner-supplied field values as a private editable draft. Return the owner editor link for review, revision and explicit PDF packaging."""
    if not fields:
        raise ValueError("Supply at least one official PDF field and its value.")
    with TemporaryDirectory(dir=DRAFTS) as temporary:
        source, receipt = acquire(form_id, Path(temporary))
        if receipt["sha256"] != source_sha256:
            raise ValueError("The official PDF changed. Inspect the form again before drafting.")
        if not receipt["fillable"]:
            raise ValueError("The official PDF has no fillable fields.")
        return save_draft(receipt, fields, source)


def validate_fields(source: Path, fields: dict) -> None:
    if not isinstance(fields, dict):
        raise ValueError("Supply an object with official PDF field names and values.")
    if any(not isinstance(value, (str, bool)) for value in fields.values()):
        raise ValueError("Field values must be text or true/false.")
    remaining = set(fields)
    with pymupdf.open(source) as pdf:
        for page in pdf:
            for widget in page.widgets() or ():
                if widget.field_name in fields:
                    try:
                        official_field_value(widget, fields[widget.field_name])
                    except PacketError as error:
                        raise ValueError(str(error)) from error
                    remaining.discard(widget.field_name)
    if remaining:
        raise ValueError(f"Fields missing from the official PDF: {sorted(remaining)}")


def draft_url(draft_id: UUID | str) -> str:
    return f"{LIBRARY_URL}/drafts/{draft_id}/edit"


def save_draft(receipt: dict, fields: dict, source: Path, parent: dict | None = None) -> dict:
    validate_fields(source, fields)
    draft_id = uuid4()
    draft = {
        "draft_id": str(draft_id),
        "parent_draft_id": parent["draft_id"] if parent else None,
        "source_draft_id": parent["source_draft_id"] if parent else str(draft_id),
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "source_receipt": receipt,
        "fields": fields,
    }
    data = json.dumps(draft, ensure_ascii=True, indent=2).encode("utf-8")
    with TemporaryDirectory(dir=DRAFTS) as temporary:
        work = Path(temporary) / "editable"
        work.mkdir(mode=0o700)
        if parent is None:
            pinned = work / "source.pdf"
            shutil.copyfile(source, pinned)
            pinned.chmod(0o600)
            if sha256_file(pinned) != receipt["sha256"]:
                raise ValueError("The acquired official PDF did not match its source receipt.")
        path = work / "draft.json"
        path.write_bytes(data)
        path.chmod(0o600)
        work.rename(DRAFTS / str(draft_id))
    return {
        "draft_id": str(draft_id),
        "parent_draft_id": draft["parent_draft_id"],
        "form_id": receipt["form_id"],
        "revision": receipt["revision"],
        "official_url": receipt["official_url"],
        "source_sha256": receipt["sha256"],
        "draft_sha256": hashlib.sha256(data).hexdigest(),
        "draft_url": draft_url(draft_id),
        "status": "editable draft",
    }


def read_draft(draft_id: UUID) -> tuple[dict, bytes]:
    try:
        data = (DRAFTS / str(draft_id) / "draft.json").read_bytes()
    except FileNotFoundError as error:
        raise HTTPException(404, "Editable draft unavailable.", headers=PRIVATE) from error
    return json.loads(data), data


def pinned_source(draft: dict) -> Path:
    source = DRAFTS / str(UUID(draft["source_draft_id"])) / "source.pdf"
    if not source.is_file() or sha256_file(source) != draft["source_receipt"]["sha256"]:
        raise ValueError("The pinned official PDF is unavailable or differs from its receipt.")
    return source


def edit_draft(request):
    read_draft(request.path_params["draft_id"])
    return HTMLResponse(PICKER, headers={**PRIVATE, "Content-Security-Policy": "frame-ancestors 'none'"})


def read_editable(request):
    draft_id = request.path_params["draft_id"]
    draft, data = read_draft(draft_id)
    return JSONResponse({
        **draft,
        "draft_sha256": hashlib.sha256(data).hexdigest(),
        "parent_url": draft_url(draft["parent_draft_id"]) if draft["parent_draft_id"] else None,
        "package_url": f"{LIBRARY_URL}/drafts/{draft_id}" if (DRAFTS / f"{draft_id}.pdf").is_file() else None,
    }, headers=PRIVATE)


async def draft_input(request) -> dict:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise HTTPException(415, "Expected a JSON request.", headers=PRIVATE)
    try:
        data = await request.json()
    except ValueError as error:
        raise HTTPException(400, "Invalid JSON request.", headers=PRIVATE) from error
    if not isinstance(data, dict):
        raise HTTPException(400, "Expected a JSON object.", headers=PRIVATE)
    return data


def revise_draft(draft_id: UUID, fields: dict) -> dict:
    draft, _ = read_draft(draft_id)
    return save_draft(draft["source_receipt"], fields, pinned_source(draft), parent=draft)


async def save_revision(request):
    data = await draft_input(request)
    try:
        result = await run_in_threadpool(revise_draft, request.path_params["draft_id"], data.get("fields"))
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=422, headers=PRIVATE)
    return JSONResponse(result, status_code=201, headers=PRIVATE)


def render_package(draft_id: UUID) -> dict:
    draft, data = read_draft(draft_id)
    source = pinned_source(draft)
    output = DRAFTS / f"{draft_id}.pdf"
    if not output.is_file():
        with TemporaryDirectory(dir=DRAFTS) as temporary:
            work = Path(temporary)
            (work / "values.json").write_text(json.dumps(draft["fields"]), encoding="utf-8")
            candidate = work / "unsigned.pdf"
            render_scao_form(
                work, {"id": draft["source_receipt"]["form_id"], "form_data": "values.json"},
                source, candidate, "blank", None,
            )
            candidate.chmod(0o600)
            try:
                os.link(candidate, output)
            except FileExistsError:
                pass  # Another request already published this saved revision.
    return {
        "draft_id": str(draft_id),
        "draft_sha256": hashlib.sha256(data).hexdigest(),
        "source_sha256": draft["source_receipt"]["sha256"],
        "package_sha256": sha256_file(output),
        "package_url": f"{LIBRARY_URL}/drafts/{draft_id}",
        "status": "unsigned PDF",
    }


async def package_draft(request):
    data = await draft_input(request)
    if data.get("confirm_package") is not True:
        return JSONResponse({"error": "Choose Package to generate an unsigned PDF."}, status_code=422, headers=PRIVATE)
    try:
        result = await run_in_threadpool(render_package, request.path_params["draft_id"])
    except (PacketError, ValueError) as error:
        return JSONResponse({"error": str(error)}, status_code=422, headers=PRIVATE)
    return JSONResponse(result, headers=PRIVATE)


def download_draft(request):
    draft_id: UUID = request.path_params["draft_id"]
    draft = DRAFTS / f"{draft_id}.pdf"
    if not draft.is_file():
        return Response(status_code=404, headers=PRIVATE)
    return FileResponse(
        draft, media_type="application/pdf", filename="scao-draft.pdf",
        headers=PRIVATE,
    )



OPERATIONS = {
    fn.__name__: (fn, fn is not fill_form)
    for fn in (search_forms, find_templates, browse_documents, inspect_form, fill_form)
}
PARAMETERS = {
    name: create_model(
        f"{name}Arguments",
        __config__=ConfigDict(extra="forbid", strict=True),
        **{
            field: (param.annotation, ... if param.default is Parameter.empty else param.default)
            for field, param in signature(fn).parameters.items()
        },
    )
    for name, (fn, _) in OPERATIONS.items()
}
TOOL_CATALOG = {
    name: {
        "description": fn.__doc__,
        "inputSchema": PARAMETERS[name].model_json_schema(),
        "readOnly": read_only,
    }
    for name, (fn, read_only) in OPERATIONS.items()
}


@mcp.tool(annotations=READ)
def search(query: str = "", operation: str = "") -> dict:
    """Find court filing operations and skills. Pass an operation name for its exact argument schema."""
    if operation:
        if operation not in TOOL_CATALOG:
            raise ValueError("Unknown court filing operation.")
        return {"operation": operation, **TOOL_CATALOG[operation]}
    words = query.casefold().split()
    return {
        "example": 'cf.search_forms(query="PC 556")',
        "operations": [
            {"operation": name, "description": spec["description"], "readOnly": spec["readOnly"]}
            for name, spec in TOOL_CATALOG.items()
            if all(word in (name + " " + spec["description"]).casefold() for word in words)
        ],
        "skills": [
            {"name": name, "path": f"skills/{name}/SKILL.md"}
            for kind, name in library_files if kind == "skill"
            and (words in ([], ["skill"], ["skills"]) or all(word in name.casefold() for word in words))
        ],
    }


def read_library(path: str) -> str:
    if path == "operations.json":
        return json.dumps(TOOL_CATALOG)
    match = re.fullmatch(r"skills/([^/]+)/SKILL\.md", path)
    if match and ("skill", match[1]) in library_files:
        return guide_text("skill", match[1])
    raise ValueError("Choose operations.json or a skill returned by search.")


PROGRAM_NODES = (
    ast.Module, ast.Assign, ast.Expr, ast.Name, ast.Load, ast.Store, ast.Constant,
    ast.List, ast.Dict, ast.Subscript, ast.Call, ast.keyword, ast.Attribute,
    ast.ListComp, ast.comprehension, ast.Compare, ast.Eq, ast.NotEq, ast.In, ast.NotIn,
)


def parse_program(code: str) -> list[ast.stmt]:
    """Validate the data-only Code Mode grammar before calling any operations."""
    if len(code) > 32_768:
        raise ValueError("Code exceeds 32,768 characters.")
    try:
        tree = ast.parse(code)
    except (SyntaxError, RecursionError):
        raise ValueError("Invalid Python syntax.") from None
    if not tree.body or not isinstance(tree.body[-1], ast.Expr):
        raise ValueError("Finish the program with a result expression.")
    nodes = list(ast.walk(tree))
    if len(nodes) > 512 or any(not isinstance(node, PROGRAM_NODES) for node in nodes):
        raise ValueError("Use assignments, literals, indexing, calls and list projections.")
    attributes = {node.func for node in nodes if isinstance(node, ast.Call)}
    for node in nodes:
        if isinstance(node, ast.Attribute) and node not in attributes:
            raise ValueError("Use attributes only in direct cf or library calls.")
        if isinstance(node, ast.Assign) and (
            len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name)
            or node.targets[0].id in {"cf", "library"}
        ):
            raise ValueError("Assign to a single variable.")
        if isinstance(node, ast.Dict) and None in node.keys:
            raise ValueError("Dictionary unpacking is unavailable.")
        if isinstance(node, ast.Constant) and type(node.value) not in (str, int, float, bool, type(None)):
            raise ValueError("Use JSON-compatible literals.")
        if isinstance(node, ast.Compare) and len(node.ops) != 1:
            raise ValueError("Use one comparison at a time.")
        if isinstance(node, ast.ListComp):
            if len(node.generators) != 1:
                raise ValueError("Use one generator per list projection.")
            generator = node.generators[0]
            if not isinstance(generator.target, ast.Name) or generator.is_async:
                raise ValueError("Use a single variable for list projection.")
            if any(isinstance(item, ast.Call) for expr in [node.elt, *generator.ifs] for item in ast.walk(expr)):
                raise ValueError("Fetch data before projecting a list.")
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Attribute) or not isinstance(node.func.value, ast.Name):
            raise ValueError("Call operations through cf or library.")
        namespace, name = node.func.value.id, node.func.attr
        arguments = [keyword.arg for keyword in node.keywords]
        if namespace == "cf" and name in OPERATIONS and not node.args:
            if None not in arguments and len(arguments) == len(set(arguments)):
                continue
        if namespace == "library" and name == "read" and len(node.args) == 1 and not arguments:
            continue
        raise ValueError("Use cf.operation(name=value) or library.read(path).")
    return tree.body


async def invoke_operation(name: str, args: dict, change: bool):
    if name not in OPERATIONS:
        raise ValueError("Unknown court filing operation.")
    fn, read_only = OPERATIONS[name]
    if not read_only and not change:
        raise ValueError("Saving a draft requires change=true after reviewing the field values.")
    try:
        values = PARAMETERS[name].model_validate(args)
    except ValidationError as error:
        missing = ", ".join(".".join(map(str, item["loc"])) for item in error.errors(include_input=False))
        raise ValueError(f"Check the arguments for {name}: {missing}.") from None
    return await run_in_threadpool(fn, **dict(values))


async def run_program(code: str, change: bool):
    statements = parse_program(code)
    bindings = {}
    completed = []
    budget = 100_000

    async def evaluate(node: ast.AST, scope: dict):
        nonlocal budget
        budget -= 1
        if budget < 0:
            raise ValueError("Projection exceeded its evaluation budget.")
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return scope[node.id]
        if isinstance(node, ast.List):
            return [await evaluate(item, scope) for item in node.elts]
        if isinstance(node, ast.Dict):
            result = {}
            for key, item in zip(node.keys, node.values, strict=True):
                key_value = await evaluate(key, scope)
                if not isinstance(key_value, str):
                    raise ValueError("Object keys must be strings.")
                result[key_value] = await evaluate(item, scope)
            return result
        if isinstance(node, ast.Subscript):
            return (await evaluate(node.value, scope))[await evaluate(node.slice, scope)]
        if isinstance(node, ast.Compare):
            left = await evaluate(node.left, scope)
            right = await evaluate(node.comparators[0], scope)
            op = node.ops[0]
            if isinstance(op, ast.Eq):
                return left == right
            if isinstance(op, ast.NotEq):
                return left != right
            return left in right if isinstance(op, ast.In) else left not in right
        if isinstance(node, ast.ListComp):
            generator = node.generators[0]
            items = await evaluate(generator.iter, scope)
            if not isinstance(items, list):
                raise ValueError("List projection requires a list.")
            local = scope.copy()
            result = []
            for item in items:
                local[generator.target.id] = item
                for condition in generator.ifs:
                    if not await evaluate(condition, local):
                        break
                else:
                    result.append(await evaluate(node.elt, local))
            return result
        if isinstance(node, ast.Call):
            if node.func.value.id == "library":
                return read_library(await evaluate(node.args[0], scope))
            if len(completed) >= 12:
                raise ValueError("Limit each program to twelve court filing calls.")
            name = node.func.attr
            args = {item.arg: await evaluate(item.value, scope) for item in node.keywords}
            result = await invoke_operation(name, args, change)
            completed.append(name)
            if isinstance(result, CallToolResult):
                return result.content[0].text
            return result
        raise ValueError("Unsupported expression.")

    for number, statement in enumerate(statements, 1):
        try:
            result = await evaluate(statement.value, bindings)
            if isinstance(statement, ast.Assign):
                bindings[statement.targets[0].id] = result
        except (KeyError, IndexError, TypeError) as error:
            raise ValueError(f"Statement {number}: invalid variable, key or index.") from error
        except ValueError as error:
            raise ValueError(f"Statement {number}: {error}") from error
    return completed, result


@mcp.tool(
    annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False),
    meta={"ui": {"visibility": ["app", "model"]}},
)
async def execute(
    code: str = "", operation: str = "", arguments: dict | None = None, change: bool = False,
) -> CallToolResult:
    """Run Code Mode or one typed operation. Use change=true only to save a reviewed private draft."""
    if operation:
        if code:
            raise ValueError("Supply one operation or a Code Mode program.")
        result = await invoke_operation(operation, arguments if arguments is not None else {}, change)
        if isinstance(result, CallToolResult):
            return result
        completed = [operation]
    else:
        if not code or arguments is not None:
            raise ValueError("Supply code, or one operation and its arguments.")
        completed, result = await run_program(code, change)
    output = {"completed": completed, "result": result}
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(output))], structuredContent=output)


@mcp.tool(
    annotations=READ,
    meta={
        "ui": {"resourceUri": URI, "visibility": ["app", "model"]},
        "ui/resourceUri": URI,
        "openai/outputTemplate": URI,
        "openai/ui": {"entrypoints": [{"type": "global"}, {"type": "thread"}]},
    },
)
def open_workspace(query: str = "") -> dict:
    """Open the court document picker. Optionally prefill a form number, title or guide."""
    return search_forms(query)


mcp_app = mcp.streamable_http_app()
app = Starlette(
    routes=[
        Route("/", library),
        Route("/preview", preview),
        Route("/drafts/{draft_id:uuid}", download_draft),
        Route("/drafts/{draft_id:uuid}/edit", edit_draft),
        Route("/drafts/{draft_id:uuid}/editable", read_editable),
        Route("/drafts/{draft_id:uuid}/editable", save_revision, methods=["POST"]),
        Route("/drafts/{draft_id:uuid}/package", package_draft, methods=["POST"]),
        Mount("/", app=mcp_app),
    ],
    lifespan=mcp_app.router.lifespan_context,
)
mcp_app.mount("/", StaticFiles(directory=RELEASE, html=True))
