"""File handlers for the read-only preview: archive browsing and structured views of common vault file types.

> _Byline: Claude Code · Opus 5.5 · 2026-11-04 (owner request 20:04 EST: "We'll need different file handlers")._

Every handler reads a bounded slice through the read-only vault mount (or one archive entry, streamed) and returns
JSON-ready data; nothing is extracted to disk and no source is changed. What each type gets:

* archives: ``.zip`` (central directory), ``.tar``/``.tgz``/``.tar.gz``/``.tar.bz2``/``.tar.xz`` (streamed front to back;
  a TAR has no index, so a large one is listed only up to MAX_TAR_LIST bytes), ``.gz``/``.bz2``/``.xz`` single files
  (one entry, the decompressed file);
* ``table``: CSV/TSV (dialect sniffed) and XLSX (first sheet, read from its XML without a spreadsheet library);
* ``email``: ``.eml`` headers, text body (HTML body as a sandboxed fallback) and the attachment list;
* ``sqlite``: tables, columns, row counts and the first rows, opened read-only and immutable (a plain file only);
* ``document``: ``.docx`` paragraph text.
"""
from __future__ import annotations

import bz2
import csv
import email
import email.policy
import gzip
import io
import lzma
import re
import sqlite3
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import IO, Iterator
from xml.etree import ElementTree

MAX_TAR_LIST = 2 * 1024 ** 3       # bytes of a TAR (compressed size) that may be streamed to list or open an entry
MAX_STRUCTURED = 25 * 1024 ** 2    # bytes read for a table, email or document preview
TABLE_ROWS = 500
SQLITE_ROWS = 50
CELL_CHARS = 500

TAR_SUFFIXES = (".tar", ".tgz", ".tar.gz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz")
SINGLE_SUFFIXES = {".gz": gzip.open, ".bz2": bz2.open, ".xz": lzma.open}


def archive_type(name: str) -> str | None:
    """'zip', 'tar' or 'single' (one compressed file) for an archive name, else None."""
    low = name.lower()
    if low.endswith(".zip"):
        return "zip"
    if low.endswith(TAR_SUFFIXES):
        return "tar"
    if PurePosixPath(low).suffix in SINGLE_SUFFIXES:
        return "single"
    return None


def _single_name(name: str) -> str:
    return PurePosixPath(name).stem or "file"


def list_archive(local: Path | IO[bytes], name: str, *, limit: int, offset: int = 0,
                 size: int | None = None) -> tuple[list[tuple[str, int | None]], bool]:
    """List archive files without extraction. ZIP offsets count central directory slots, including directories."""
    kind = archive_type(name)
    if kind == "zip":
        out = []
        with zipfile.ZipFile(local) as archive:
            entries = archive.infolist()
            for info in entries[offset:offset + limit]:
                if not info.is_dir():
                    out.append((info.filename, info.file_size))
        return out, offset + limit < len(entries)
    if offset:
        raise ValueError("Only ZIP listings support pagination")
    if kind == "tar":
        length = local.stat().st_size if isinstance(local, Path) else size
        if length is None or length > MAX_TAR_LIST:
            raise ValueError("TAR archive exceeds the supported inspection size"
                             if length is None else
                             f"TAR archive is {length / 1024 ** 3:.1f} GB; a TAR has no index, "
                             f"so it is listed only up to {MAX_TAR_LIST // 1024 ** 3} GB")
        out = []
        with _open_tar(local) as archive:
            for info in archive:
                if len(out) >= limit:
                    return out, True
                if info.isfile():
                    out.append((info.name, info.size))
        return out, False
    if kind == "single":
        return [(_single_name(name), None)], False
    raise ValueError("Not an archive: " + name)


def _open_tar(source: Path | IO[bytes]):
    if isinstance(source, Path):
        return tarfile.open(source, mode="r|*")
    return tarfile.open(fileobj=source, mode="r|*", bufsize=1024 * 1024)


def open_entry(local: Path | IO[bytes], name: str, entry: str, *, size: int | None = None) -> IO[bytes]:
    """Open one archive entry as a forward-only byte stream (the archive is never extracted)."""
    if ".." in entry.split("/") or entry.startswith("/") or "\\" in entry:
        raise PermissionError("Unsafe archive entry name")
    kind = archive_type(name)
    if kind == "zip":
        archive = zipfile.ZipFile(local)
        try:
            return _Closing(archive.open(archive.getinfo(entry)), archive)
        except KeyError:
            archive.close()
            raise
    if kind == "tar":
        length = local.stat().st_size if isinstance(local, Path) else size
        if length is None or length > MAX_TAR_LIST:
            raise ValueError("TAR archive too large to open an entry from")
        archive = _open_tar(local)
        for info in archive:
            if info.name == entry and info.isfile():
                handle = archive.extractfile(info)
                if handle is not None:
                    return _Closing(handle, archive)
        archive.close()
        raise KeyError(entry)
    if kind == "single":
        if entry != _single_name(name):
            raise KeyError(entry)
        return SINGLE_SUFFIXES[PurePosixPath(name.lower()).suffix](local, "rb")
    raise PermissionError("Entries can only be read from an archive member")


def entry_size(local: Path | IO[bytes], name: str, entry: str, *, size: int | None = None) -> int | None:
    """The uncompressed size of an entry when the archive records it."""
    if archive_type(name) == "zip":
        with zipfile.ZipFile(local) as archive:
            return archive.getinfo(entry).file_size
    if archive_type(name) == "tar":
        try:
            for listed, length in list_archive(local, name, limit=1_000_000, size=size)[0]:
                if listed == entry:
                    return length
        finally:
            if not isinstance(local, Path):
                local.seek(0)
    return None


class _Closing(io.RawIOBase):
    """A stream that also closes its archive."""

    def __init__(self, inner: IO[bytes], owner):
        self.inner, self.owner = inner, owner

    def readable(self) -> bool:
        return True

    def read(self, size: int = -1) -> bytes:
        return self.inner.read(size)

    def readinto(self, buffer) -> int:
        data = self.inner.read(len(buffer))
        buffer[:len(data)] = data
        return len(data)

    def close(self) -> None:
        try:
            self.inner.close()
        finally:
            self.owner.close()
            super().close()


def _clip(value) -> str | None:
    if value is None:
        return None
    text = value.hex() if isinstance(value, bytes) else str(value)
    return text if len(text) <= CELL_CHARS else text[:CELL_CHARS] + "…"


def table_preview(data: bytes, name: str) -> dict:
    """First rows of a CSV/TSV (dialect sniffed) or of an XLSX's first sheet. Output: {columns, rows, truncated, sheet?}."""
    if name.lower().endswith(".xlsx"):
        return _xlsx(data)
    text = data.decode("utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:20_000], delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel_tab if name.lower().endswith(".tsv") else csv.excel
    rows = []
    for row in csv.reader(io.StringIO(text), dialect):
        rows.append([_clip(cell) for cell in row])
        if len(rows) > TABLE_ROWS:
            break
    return {"columns": rows[0] if rows else [], "rows": rows[1:TABLE_ROWS + 1], "truncated": len(rows) > TABLE_ROWS}


NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _xlsx(data: bytes) -> dict:
    with zipfile.ZipFile(io.BytesIO(data)) as book:
        names = book.namelist()
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            root = ElementTree.fromstring(book.read("xl/sharedStrings.xml"))
            shared = ["".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")) for si in root.findall("m:si", NS)]
        sheets = ElementTree.fromstring(book.read("xl/workbook.xml")).findall(".//m:sheet", NS)
        sheet_names = [s.get("name") for s in sheets]
        first = sorted(n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
        if not first:
            return {"columns": [], "rows": [], "truncated": False, "sheets": sheet_names}
        rows = []
        for row in ElementTree.fromstring(book.read(first[0])).iter(f"{{{NS['m']}}}row"):
            cells: dict[int, str | None] = {}
            for cell in row.findall("m:c", NS):
                ref = re.match(r"([A-Z]+)", cell.get("r", "A"))
                col = 0
                for ch in ref.group(1) if ref else "A":
                    col = col * 26 + ord(ch) - 64
                value = cell.find("m:v", NS)
                inline = cell.find("m:is/m:t", NS)
                text = inline.text if inline is not None else (value.text if value is not None else None)
                if cell.get("t") == "s" and text is not None and text.isdigit() and int(text) < len(shared):
                    text = shared[int(text)]
                cells[col] = _clip(text)
            width = max(cells) if cells else 0
            rows.append([cells.get(i) for i in range(1, width + 1)])
            if len(rows) > TABLE_ROWS:
                break
    return {"columns": rows[0] if rows else [], "rows": rows[1:TABLE_ROWS + 1], "truncated": len(rows) > TABLE_ROWS,
            "sheets": sheet_names, "sheet": sheet_names[0] if sheet_names else None}


def email_preview(data: bytes) -> dict:
    """Headers, text body (or sandboxable HTML body) and attachment list of one RFC 822 message."""
    message = email.message_from_bytes(data, policy=email.policy.default)
    headers = {key: str(message.get(key)) for key in ("From", "To", "Cc", "Date", "Subject", "Message-ID") if message.get(key)}
    body = message.get_body(preferencelist=("plain",))
    html = message.get_body(preferencelist=("html",))
    attachments = [{"name": part.get_filename(), "type": part.get_content_type(),
                    "size": len(part.get_payload(decode=True) or b"")} for part in message.iter_attachments()]
    return {"headers": headers, "text": body.get_content() if body is not None else "",
            "html": html.get_content() if html is not None and body is None else None, "attachments": attachments}


def sqlite_preview(local: Path) -> dict:
    """Tables, columns, row counts and first rows of a SQLite file, opened read-only and immutable."""
    uri = local.resolve().as_uri() + "?mode=ro&immutable=1"
    con = sqlite3.connect(uri, uri=True)
    try:
        tables = []
        names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        for name in names[:200]:
            quoted = '"' + name.replace('"', '""') + '"'
            columns = [r[1] for r in con.execute(f"PRAGMA table_info({quoted})")]
            count = con.execute(f"SELECT count(*) FROM {quoted}").fetchone()[0]
            rows = [[_clip(v) for v in row] for row in con.execute(f"SELECT * FROM {quoted} LIMIT {SQLITE_ROWS}")]
            tables.append({"name": name, "columns": columns, "count": count, "rows": rows})
        return {"tables": tables, "table_count": len(names)}
    finally:
        con.close()


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_text(data: bytes) -> str:
    """The paragraph text of a .docx (word/document.xml), one paragraph per line."""
    with zipfile.ZipFile(io.BytesIO(data)) as doc:
        root = ElementTree.fromstring(doc.read("word/document.xml"))
    lines = []
    for para in root.iter(W + "p"):
        lines.append("".join(node.text or "" for node in para.iter() if node.tag in (W + "t",)).rstrip())
    return "\n".join(lines)


def read_capped(stream: IO[bytes], cap: int = MAX_STRUCTURED) -> bytes:
    """Read at most ``cap`` bytes; raise ValueError when the file is larger."""
    data = stream.read(cap + 1)
    if len(data) > cap:
        raise ValueError(f"Too large to preview, over {cap // 1024 ** 2} MB")
    return data


def iter_chunks(stream: IO[bytes], size: int = 256 * 1024) -> Iterator[bytes]:
    try:
        while chunk := stream.read(size):
            yield chunk
    finally:
        stream.close()
