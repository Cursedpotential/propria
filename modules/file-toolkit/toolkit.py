"""Private MCP adapter for the existing Propria repair engines."""

from __future__ import annotations

import base64
import csv
import hmac
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, get_args
from uuid import uuid4

from lxml import etree
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations

from server.tools.repair import tools as repair
from server.tools.repair.json_repair_text import repair_json_document
from server.tools.repair.pdf import sha256_file


app = FastMCP("file-toolkit", stateless_http=True, json_response=True)
WORKSPACE = Path(os.environ.get("FILE_TOOLKIT_WORKSPACE", Path(__file__).resolve().parent))
INPUTS = WORKSPACE / "inputs"
ARTIFACTS = WORKSPACE / "artifacts"
READ_SIZE = 64 * 1024
ReadOperation = Literal[
    "detect", "pdf_inspect", "xml_lint", "xml_preview", "json_inspect", "json_records_preview",
    "ndjson_preview", "csv_preview", "html_preview",
]
RepairOperation = Literal["pdf_repair", "xml_record_salvage", "json_repair", "ndjson_repair", "csv_repair"]
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
DERIVES = ToolAnnotations(destructiveHint=False, idempotentHint=False, openWorldHint=False)
ARTIFACT_TYPES = {
    "pdf_repair": (".pdf", "application/pdf"),
    "xml_record_salvage": (".xml", "application/xml"),
    "json_repair": (".json", "application/json"),
    "ndjson_repair": (".jsonl", "application/x-ndjson"),
    "csv_repair": (".csv", "text/csv"),
}
PREVIEW_FORMATS = {
    "xml_preview": "xml",
    "json_records_preview": "json",
    "ndjson_preview": "ndjson",
    "csv_preview": "csv",
    "html_preview": "html",
}


def _source(name: str) -> Path:
    if not name or name in {".", ".."} or any(char in name for char in "/\\:\x00"):
        raise ToolError("Supply one staged input name.")
    path = INPUTS / name
    if path.is_symlink() or not path.is_file():
        raise ToolError("Staged input is unavailable.")
    return path


def _xml_lint(path: Path) -> dict:
    elements = 0
    try:
        for _, element in etree.iterparse(str(path), resolve_entities=False, no_network=True):
            elements += 1
            element.clear()
            parent = element.getparent()
            if parent is not None:
                while element.getprevious() is not None:
                    del parent[0]
    except etree.XMLSyntaxError as error:
        line, column = error.position
        return {"well_formed": False, "line": line, "column": column}
    return {"well_formed": True, "elements": elements}


def _inspect(operation: ReadOperation, name: str) -> dict:
    try:
        path = _source(name)
        payload = {"path": str(path)}
        if operation == "pdf_inspect":
            result = repair.pdf_inspect(payload)
            keys = ("status", "size", "pages", "sha256", "encrypted", "has_eof", "linearized")
            return {**{key: result[key] for key in keys}, "warnings": len(result["warnings"])}
        if operation == "xml_lint":
            return _xml_lint(path)
        if operation in PREVIEW_FORMATS:
            result = repair.preview({**payload, "format": PREVIEW_FORMATS[operation], "sample_limit": 10})
            return {"report": result["report"], "sample_count": len(result["samples"])}
        if operation == "json_inspect":
            result = repair_json_document(payload)
            return {
                "was_valid": result["was_valid"],
                "repair_count": result["repair_count"],
                "decoding_events": len(result["decoding_events"]),
                "stats": result["stats"],
            }
        return repair.detect_source(payload)
    except ToolError:
        raise
    except Exception as error:
        raise ToolError(f"Inspection failed ({type(error).__name__}).") from None


@app.tool(annotations=READ_ONLY)
def repair_catalog() -> dict:
    """Discover callable operations, installed libraries and the checks applied to candidate outputs."""
    capabilities = repair.capabilities({})
    return {
        "inspect": list(get_args(ReadOperation)),
        "derive": list(get_args(RepairOperation)),
        "input": "Operator-staged filename in the toolkit inputs directory",
        "receipt_readback": "repair_read_artifact",
        "libraries": capabilities["libraries"],
        "canonical_engine_catalog": capabilities["engines"],
        "candidate_output_checks": {
            "pdf_repair": "QPDF structural reopen and matching page count",
            "xml_record_salvage": "Strict XML parse and at least one recovered record",
            "json_repair": "Strict single-document JSON parse",
            "ndjson_repair": "Strict JSON parse per line and recovered record count",
            "csv_repair": "Strict CSV parse, uniform column width and recovered row count",
        },
        "availability_notes": {
            "html": "Record preview available. The canonical writer emits an XML wrapper, so a document repair is unavailable.",
            "markdown": "No general-purpose Markdown formatter, linter or converter is exposed by this toolkit.",
            "verification": "Installed library and engine readiness is discovery. Each completed candidate has its own readback receipt.",
        },
    }


@app.tool(annotations=READ_ONLY)
def repair_inspect(operation: ReadOperation, input_name: str) -> dict:
    """Run a selected file inspection and return structural results plus source identity."""
    try:
        path = _source(input_name)
        source_sha256 = sha256_file(path)
        result = _inspect(operation, input_name)
        if sha256_file(path) != source_sha256:
            raise ToolError("Staged input changed during inspection.")
        return {**result, "source_sha256": source_sha256}
    except ToolError:
        raise
    except Exception as error:
        raise ToolError(f"Inspection failed ({type(error).__name__}).") from None


@app.tool(annotations=READ_ONLY)
def pdf_inspect(input_name: str) -> dict:
    """Check a staged PDF's QPDF structural health and return its source hash."""
    return repair_inspect("pdf_inspect", input_name)


@app.tool(annotations=READ_ONLY)
def xml_lint(input_name: str) -> dict:
    """Strictly check a staged XML document and return the first error position or element count."""
    return repair_inspect("xml_lint", input_name)


def _reject_non_json_number(value: str) -> None:
    raise ValueError(f"Non-JSON numeric constant: {value}")


def _read_tabular_output(path: Path, fmt: str) -> int:
    with path.open(encoding="utf-8", newline="") as handle:
        if fmt == "ndjson":
            records = 0
            for line in handle:
                json.loads(line, parse_constant=_reject_non_json_number)
                records += 1
            return records
        rows = csv.reader(handle, strict=True)
        header = next(rows, [])
        if not header:
            raise ToolError("The derived CSV did not contain a readable header.")
        records = 0
        for row in rows:
            if len(row) != len(header):
                raise ToolError("The derived CSV contains a row that differs from its header width.")
            records += 1
        return records


def _derive(operation: RepairOperation, source: Path, output: Path, artifact_root: Path) -> dict:
    payload = {
        "path": str(source),
        "dest": str(output),
        "artifact_root": str(artifact_root),
        "_execution_mode": "manual",
        "approved": True,
    }
    if operation == "pdf_repair":
        result = repair.pdf_derived(payload)
        if not result["ok"]:
            raise ToolError("The PDF engine could not reconstruct the source.")
        health = repair.pdf_inspect({"path": str(output)})
        if health["status"] != "healthy" or health["pages"] != result["pages_before"]:
            raise ToolError("The derived PDF did not pass structural readback.")
        return {"method": result["method"], "pages": health["pages"], "events": len(result["reconstructions"])}
    if operation == "xml_record_salvage":
        result = repair.write_derived({**payload, "format": "xml"})
        verified = _xml_lint(output)
        if not verified["well_formed"] or result["report"]["chunks_ok"] == 0:
            raise ToolError("The XML engine recovered no verifiable record document.")
        return {"method": "canonical XML record salvage", "potentially_lossy": True, "report": result["report"], **verified}
    if operation in {"ndjson_repair", "csv_repair"}:
        fmt = "ndjson" if operation == "ndjson_repair" else "csv"
        report = repair.write_derived({**payload, "format": fmt})["report"]
        records = _read_tabular_output(output, fmt)
        if records == 0 or records != report["chunks_ok"]:
            raise ToolError("Derived rows did not match the canonical engine's recovered record count.")
        return {"method": f"canonical {fmt} rewrite", "potentially_lossy": True, "records": records, "report": report}
    result = repair_json_document(payload)
    output.write_text(result["repaired_json"], encoding="utf-8")
    with output.open(encoding="utf-8") as handle:
        json.load(handle, parse_constant=_reject_non_json_number)
    return {
        "method": result["stats"]["method"],
        "library_version": result["stats"]["library_version"],
        "repair_count": result["repair_count"],
        "decoding_events": len(result["decoding_events"]),
    }


@app.tool(annotations=DERIVES)
def repair_derive(operation: RepairOperation, input_name: str, source_sha256: str, approved: bool) -> dict:
    """With explicit user approval, derive a separately verified artifact from the exact staged source hash."""
    if not approved:
        raise ToolError("Derivation requires explicit user approval.")
    try:
        source = _source(input_name)
        if sha256_file(source) != source_sha256:
            raise ToolError("Staged input does not match the inspected source hash.")
        ARTIFACTS.mkdir(mode=0o700, exist_ok=True)
        artifact_id = uuid4().hex
        with TemporaryDirectory(dir=ARTIFACTS) as pending:
            pending_dir = Path(pending)
            ready = pending_dir / "artifact"
            ready.mkdir(mode=0o700)
            extension, media_type = ARTIFACT_TYPES[operation]
            output = ready / ("derived" + extension)
            result = _derive(operation, source, output, ready)
            if sha256_file(source) != source_sha256:
                raise ToolError("Staged input changed during repair.")
            receipt = {
                "artifact_id": artifact_id,
                "input_name": input_name,
                "source_sha256": source_sha256,
                "operation": operation,
                "output_name": output.name,
                "output_media_type": media_type,
                "output_sha256": sha256_file(output),
                "output_bytes": output.stat().st_size,
                "verification": result,
            }
            (ready / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
            ready.rename(ARTIFACTS / artifact_id)
        return receipt
    except ToolError:
        raise
    except Exception as error:
        raise ToolError(f"Derivation failed ({type(error).__name__}).") from None


@app.tool(annotations=DERIVES)
def pdf_repair(input_name: str, source_sha256: str, approved: bool) -> dict:
    """With explicit user approval, reconstruct a staged PDF and return the derived artifact receipt."""
    return repair_derive("pdf_repair", input_name, source_sha256, approved)


@app.tool(annotations=DERIVES)
def xml_record_salvage(input_name: str, source_sha256: str, approved: bool) -> dict:
    """With explicit user approval, salvage XML records into a new, potentially lossy document."""
    return repair_derive("xml_record_salvage", input_name, source_sha256, approved)


@app.tool(annotations=READ_ONLY)
def repair_read_artifact(artifact_id: str, offset: int | None = None) -> dict:
    """Read a completed receipt and optionally up to 64 KiB of artifact bytes as base64 from a byte offset."""
    if re.fullmatch(r"[a-f0-9]{32}", artifact_id) is None:
        raise ToolError("Supply the artifact ID from a completed repair receipt.")
    try:
        directory = ARTIFACTS / artifact_id
        receipt = json.loads((directory / "receipt.json").read_text(encoding="utf-8"))
        extension, _ = ARTIFACT_TYPES[receipt["operation"]]
        output = directory / ("derived" + extension)
        if offset is None:
            if sha256_file(output) != receipt["output_sha256"]:
                raise ToolError("Artifact bytes no longer match the receipt.")
            return receipt
        if not 0 <= offset <= receipt["output_bytes"]:
            raise ToolError("Read offset is outside the artifact.")
        with output.open("rb") as handle:
            handle.seek(offset)
            data = handle.read(READ_SIZE)
        end = offset + len(data)
        return {
            **receipt,
            "offset": offset,
            "next_offset": end if end < receipt["output_bytes"] else None,
            "base64": base64.b64encode(data).decode("ascii"),
        }
    except ToolError:
        raise
    except Exception as error:
        raise ToolError(f"Artifact readback failed ({type(error).__name__}).") from None


def run_http(port: str) -> None:
    import uvicorn
    from starlette.responses import PlainTextResponse

    path = os.environ.get("FILE_TOOLKIT_TOKEN_FILE")
    if not path:
        raise SystemExit("Configure a private file-toolkit bearer token file.")
    token = Path(path).read_bytes().strip()
    if len(token) < 32:
        raise SystemExit("Configure a private file-toolkit bearer token of at least 32 bytes.")
    sdk = app.streamable_http_app()

    async def authenticate(scope, receive, send):
        if scope["type"] == "http":
            value = dict(scope.get("headers", [])).get(b"authorization", b"")
            if not hmac.compare_digest(value, b"Bearer " + token):
                denied = PlainTextResponse("Unauthorized", status_code=401, headers={"WWW-Authenticate": "Bearer"})
                await denied(scope, receive, send)
                return
        await sdk(scope, receive, send)

    uvicorn.run(authenticate, host="127.0.0.1", port=int(port), log_level="warning", access_log=False)


if __name__ == "__main__":
    if port := os.environ.get("PORT"):
        run_http(port)
    else:
        app.run()
