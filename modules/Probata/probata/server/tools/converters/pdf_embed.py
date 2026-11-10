"""pdf.set-metadata and pdf.attach-files — write properties and attachments into an existing PDF (pikepdf).

Byline: Claude Code · Fable 5.2 · 2026-11-10

Owner, 2026-11-10 15:01: "exported as a PDF so that it remains parsable and has all of the metadata baked into the
PDF." Two atomic tools, usable on any PDF from any module: one writes the document properties and custom fields, the
other attaches files (the Markdown source, the rows as CSV or JSON) inside the PDF. Neither knows what a report is.
pikepdf is imported inside each call, as everywhere in this registry, so discovery stays safe in an image without it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from server.tools.converters._settings import output_path, settings
from server.tools.registry import register

# Standard document properties a caller may set, and where each goes in the XMP packet.
_XMP = {
    "Title": "dc:title",
    "Author": "dc:creator",
    "Subject": "dc:description",
    "Keywords": "pdf:Keywords",
    "Creator": "xmp:CreatorTool",
    "Producer": "pdf:Producer",
}


def _key(name: str) -> str:
    """A custom field name as a PDF name: letters, digits and underscores only."""
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in name.strip())
    return cleaned or "field"


@register(
    id="pdf.set-metadata",
    capability="pdf.metadata",
    accept=lambda hint, size: hint.lower().endswith(".pdf"),
    provenance="pikepdf (pikepdf/pikepdf): document information dictionary and XMP packet",
    side_effect="derived_write",
    tool_version="pikepdf-10",
)
def set_pdf_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    """Write document properties and any custom key/value fields into a PDF, in both places readers look.

    Inputs: payload['path'] (the PDF), optional payload['out_path'] (default: rewrite in place), payload['info']
    (standard properties: Title, Author, Subject, Keywords, Creator, Producer) and payload['custom'] (any other
    key/value facts, e.g. source hash, scope, row count). Optional payload['options'] overriding the 'pdf' section of
    server/tools/converters/defaults.json: 'creator', 'custom_namespace', 'custom_prefix'.
    Output: {out_path, bytes, info, custom, modified}. Every field is written to the document information dictionary
    (custom ones under their own names) and to the XMP packet (custom ones in the configured namespace).
    Side effects: writes the one PDF. Values are stored as text; nothing else in the file changes.
    Pick it to stamp facts into a PDF. Pick pdf.attach-files to carry whole files (source text, data) inside it.
    """
    import pikepdf

    source = Path(str(payload["path"]))
    if not source.is_file():
        raise FileNotFoundError(source)
    opts = settings("pdf", payload.get("options"))
    out = output_path(payload, source, ".pdf")
    info = {str(k): str(v) for k, v in (payload.get("info") or {}).items() if v is not None}
    info.setdefault("Creator", str(opts["creator"]))
    custom = {_key(str(k)): str(v) for k, v in (payload.get("custom") or {}).items() if v is not None}
    unknown = sorted(set(info) - set(_XMP))
    if unknown:
        raise ValueError(f"unknown standard properties {unknown}; put anything else under 'custom'")

    with pikepdf.open(source, allow_overwriting_input=True) as pdf:
        for key, value in {**info, **custom}.items():
            pdf.docinfo[pikepdf.Name(f"/{key}")] = value
        with pdf.open_metadata(set_pikepdf_as_editor=False) as xmp:
            xmp.register_xml_namespace(str(opts["custom_namespace"]), str(opts["custom_prefix"]))
            for key, value in info.items():
                xmp[_XMP[key]] = [value] if key == "Author" else value
            for key, value in custom.items():
                xmp[f"{opts['custom_prefix']}:{key}"] = value
            xmp["xmp:MetadataDate"] = datetime.now(UTC).isoformat(timespec="seconds")
        pdf.save(out)
    return {
        "out_path": str(out),
        "bytes": out.stat().st_size,
        "info": info,
        "custom": custom,
        "modified": datetime.now(UTC).isoformat(timespec="seconds"),
    }


@register(
    id="pdf.attach-files",
    capability="pdf.attach",
    accept=lambda hint, size: hint.lower().endswith(".pdf"),
    provenance="pikepdf (pikepdf/pikepdf): embedded file attachments",
    side_effect="derived_write",
    tool_version="pikepdf-10",
)
def attach_files_to_pdf(payload: dict[str, Any]) -> dict[str, Any]:
    """Attach one or more files inside a PDF (its source text, its data as CSV or JSON), so a parser can read them directly.

    Inputs: payload['path'] (the PDF), optional payload['out_path'] (default: rewrite in place), and payload['files']:
    a list of {path, name?, description?, mime_type?}. 'name' is the attachment's file name inside the PDF (default: the
    file's own name); a name already attached is replaced.
    Output: {out_path, bytes, attached: [{name, bytes, description}], all_attachments}.
    Side effects: writes the one PDF; reads each listed file whole. Browser PDF viewers often do not list attachments;
    desktop readers and PDF libraries do.
    Pick it to carry machine-readable copies with a document. Pick pdf.set-metadata for short key/value facts.
    """
    import pikepdf

    source = Path(str(payload["path"]))
    if not source.is_file():
        raise FileNotFoundError(source)
    files = payload.get("files") or []
    if not files:
        raise ValueError("payload['files'] is empty: name at least one file to attach")
    out = output_path(payload, source, ".pdf")
    attached = []
    with pikepdf.open(source, allow_overwriting_input=True) as pdf:
        for item in files:
            path = Path(str(item["path"]))
            if not path.is_file():
                raise FileNotFoundError(path)
            name = str(item.get("name") or path.name)
            spec = pikepdf.AttachedFileSpec(
                pdf,
                path.read_bytes(),
                description=str(item.get("description") or ""),
                filename=name,
                mime_type=str(item.get("mime_type") or ""),
            )
            pdf.attachments[name] = spec
            attached.append(
                {"name": name, "bytes": path.stat().st_size, "description": str(item.get("description") or "")}
            )
        names = sorted(pdf.attachments.keys())
        pdf.save(out)
    return {"out_path": str(out), "bytes": out.stat().st_size, "attached": attached, "all_attachments": names}
