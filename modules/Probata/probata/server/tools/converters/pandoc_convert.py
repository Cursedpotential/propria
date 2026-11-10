"""convert.pandoc — pandoc as a shared atomic tool (capability ``convert.document``).

Byline: Claude Code · Fable 5.2 · 2026-11-10

Owner, 2026-11-10 15:06: "A tool like pandoc should not be limited to one part of the application. It's a tool. It
could [be] shared across the entire application." Any module, workflow, agent or MCP converts a document through this
one tool. The first user is the Geo Data report (Markdown to PDF), but nothing here knows about reports.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from server.tools.converters._settings import find_binary, output_path, run_program, settings
from server.tools.registry import register

# Output format -> file suffix when the caller gives no out_path.
_SUFFIX = {
    "pdf": ".pdf",
    "html": ".html",
    "html5": ".html",
    "docx": ".docx",
    "odt": ".odt",
    "typst": ".typ",
    "latex": ".tex",
    "markdown": ".md",
    "gfm": ".md",
    "commonmark": ".md",
    "plain": ".txt",
    "rst": ".rst",
    "epub": ".epub",
    "json": ".json",
}


def _flag_value(value: Any) -> str:
    """A pandoc variable or metadata value as command-line text (a dict becomes k=v pairs for Typst-style options)."""
    if isinstance(value, dict):
        return ", ".join(f"{k}: {v}" for k, v in value.items())
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


@register(
    id="convert.pandoc",
    capability="convert.document",
    provenance="pandoc (jgm/pandoc), run as a subprocess; PDF output through the engine named in options.pdf_engine",
    side_effect="derived_write",
    tool_version="pandoc-3.13",
)
def convert_with_pandoc(payload: dict[str, Any]) -> dict[str, Any]:
    """Convert one document from any format pandoc reads to any format it writes (Markdown, HTML, DOCX, PDF, Typst, more).

    Inputs: payload['path'] (the source file), payload['to'] (output format, e.g. 'pdf', 'html', 'docx', 'typst'),
    optional payload['out_path'], and optional payload['options'] overriding server/tools/converters/defaults.json:
    'from' (input format; default reads Markdown with tables and a metadata block), 'pdf_engine' (default 'typst'),
    'standalone', 'toc', 'template' (a template file), 'metadata' and 'variables' (key/value), 'resource_path',
    'extra_args' (a list of further pandoc arguments), 'timeout_s', 'binary'.
    Output: {out_path, bytes, to, from, pdf_engine, command, pandoc_version}. A Markdown file's top metadata block
    (title, author, subject, keywords, date) is written into the output's document properties by pandoc itself.
    Side effects: writes the one output file; runs pandoc (and, for PDF, its engine) as a subprocess; no network.
    Pick it for any format-to-format conversion. Pick convert.typst-pdf when you already have Typst source and want
    only the compile step; pick pdf.set-metadata and pdf.attach-files afterwards for custom PDF fields and attachments.
    """
    source = Path(str(payload["path"]))
    if not source.is_file():
        raise FileNotFoundError(source)
    target = str(payload["to"]).lower()
    opts = settings("pandoc", payload.get("options"))
    binary = find_binary(str(opts["binary"]))
    out = output_path(payload, source, _SUFFIX.get(target, f".{target}"))

    args = [binary, str(source), "--from", str(opts["from"]), "--output", str(out)]
    # For PDF, pandoc picks the writer from the engine; naming 'pdf' as a writer is an error.
    if target != "pdf":
        args += ["--to", target]
    else:
        args += ["--pdf-engine", str(opts["pdf_engine"])]
    if opts.get("standalone"):
        args.append("--standalone")
    if opts.get("toc"):
        args.append("--toc")
    if opts.get("template"):
        args += ["--template", str(opts["template"])]
    if opts.get("resource_path"):
        args += ["--resource-path", str(opts["resource_path"])]
    for key, value in (opts.get("metadata") or {}).items():
        args += ["--metadata", f"{key}={_flag_value(value)}"]
    for key, value in (opts.get("variables") or {}).items():
        args += ["--variable", f"{key}={_flag_value(value)}"]
    args += [str(a) for a in (opts.get("extra_args") or [])]

    run_program(args, int(opts["timeout_s"]))
    version = run_program([binary, "--version"], 30).stdout.splitlines()[0].strip()
    return {
        "out_path": str(out),
        "bytes": out.stat().st_size,
        "to": target,
        "from": opts["from"],
        "pdf_engine": opts["pdf_engine"] if target == "pdf" else None,
        "command": args,
        "pandoc_version": version,
    }
