"""convert.typst-pdf — the Typst compiler as a shared atomic tool (capability ``convert.typst``).

Byline: Claude Code · Fable 5.2 · 2026-11-10

Typst is the PDF engine pandoc drives for Markdown-to-PDF (``convert.pandoc``). This tool is the compile step on its
own, for callers that already hold Typst source (a template filled by hand, or pandoc's ``to: typst`` output edited
before compiling). One tool, one job.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from server.tools.converters._settings import find_binary, output_path, run_program, settings
from server.tools.registry import register


@register(
    id="convert.typst-pdf",
    capability="convert.typst",
    accept=lambda hint, size: hint.lower().endswith(".typ"),
    provenance="typst (typst/typst), run as a subprocess",
    side_effect="derived_write",
    tool_version="typst-0.15.1",
)
def compile_typst_to_pdf(payload: dict[str, Any]) -> dict[str, Any]:
    """Compile one Typst source file (.typ) into a PDF.

    Inputs: payload['path'] (the .typ file), optional payload['out_path'], and optional payload['options'] overriding
    server/tools/converters/defaults.json: 'pdf_standard' (e.g. 'a-3b' for an archival PDF that may carry attachments),
    'font_paths' (extra font folders), 'inputs' (key/value pairs the document reads with sys.inputs), 'root' (the
    folder the document may read files from), 'timeout_s', 'binary'.
    Output: {out_path, bytes, pdf_standard, command, typst_version}.
    Side effects: writes the one PDF; runs typst as a subprocess; reads only files under the document's root.
    Pick it when you have Typst source. Pick convert.pandoc to go from Markdown, HTML or DOCX to PDF in one call.
    """
    source = Path(str(payload["path"]))
    if not source.is_file():
        raise FileNotFoundError(source)
    opts = settings("typst", payload.get("options"))
    binary = find_binary(str(opts["binary"]))
    out = output_path(payload, source, ".pdf")

    args = [binary, "compile", str(source), str(out)]
    if opts.get("pdf_standard"):
        args += ["--pdf-standard", str(opts["pdf_standard"])]
    if opts.get("root"):
        args += ["--root", str(opts["root"])]
    for folder in opts.get("font_paths") or []:
        args += ["--font-path", str(folder)]
    for key, value in (opts.get("inputs") or {}).items():
        args += ["--input", f"{key}={value}"]

    run_program(args, int(opts["timeout_s"]))
    version = run_program([binary, "--version"], 30).stdout.strip()
    return {
        "out_path": str(out),
        "bytes": out.stat().st_size,
        "pdf_standard": opts.get("pdf_standard"),
        "command": args,
        "typst_version": version,
    }
