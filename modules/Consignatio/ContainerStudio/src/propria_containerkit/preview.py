"""Read-only file tree and preview for a package or a container: stream from the vault mount, never copy to disk.

Every path is checked twice: it must be a member of the package (or an entry inside a member ZIP),
and its location must resolve under an authorized scan root. ZIP entries are read from the central
directory and streamed one entry at a time; the archive is never extracted.

> _Byline: record-range entries (``conversations.json#json:/[3]``) previewed as that record, and
> ``list_archives`` on the tree so a record-range package shows its whole ZIP: Claude Code · Opus 5.5 · 2026-11-12_

> _Byline: Claude Code · Opus 5.5 · 2026-11-13 (conversation titles on record entries)_
"""
from __future__ import annotations

import mimetypes
import re
import tarfile
import zipfile
from contextlib import nullcontext
from pathlib import Path, PurePosixPath
from typing import IO, Iterator, Literal, Mapping
from urllib.request import url2pathname
from urllib.parse import unquote, urlparse

from .handlers import (archive_type, docx_text, email_preview, entry_size, iter_chunks, list_archive,
                       open_entry, read_capped, sqlite_preview, table_preview)

TEXT_PAGE = 100_000            # bytes of text per preview page
MAX_ZIP_LIST = 20_000          # central-directory entries listed per archive
MAX_ZIP_ENTRY = 64 * 1024 ** 2  # a single ZIP entry streamed for preview
MAX_RAW = 512 * 1024 ** 2      # a plain file streamed for preview (video, PDF, audio)


class PreviewWindowUnavailable(ValueError):
    """A requested byte window is unsupported by this file's preview handler."""


class PinnedPreviewUnavailable(RuntimeError):
    """The saved placed object could not be verified or read."""

    def __init__(self, message: str, status: int, *, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.status = status
        self.headers = headers


KINDS = {
    "text": {".txt", ".log", ".md", ".markdown", ".json", ".jsonl", ".ndjson", ".xml", ".yaml", ".yml",
             ".vcf", ".ics", ".srt", ".vtt", ".ini", ".cfg", ".py", ".js", ".ts", ".sql", ".mbox", ".rtf"},
    "html": {".html", ".htm", ".mhtml"},
    "image": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".avif", ".tif", ".tiff"},
    "pdf": {".pdf"},
    "audio": {".mp3", ".m4a", ".wav", ".ogg", ".oga", ".aac", ".amr", ".flac", ".opus", ".caf"},
    "video": {".mp4", ".mov", ".webm", ".mkv", ".3gp", ".avi", ".m4v"},
    "table": {".csv", ".tsv", ".xlsx"},
    "email": {".eml"},
    "sqlite": {".sqlite", ".sqlite3", ".db"},
    "document": {".docx"},
}


def kind_of(name: str) -> str:
    """Name the preview kind of a file: text, html, image, pdf, audio, video, table, email, sqlite, document,
    archive (ZIP, TAR, TGZ, GZ, BZ2, XZ) or other."""
    if archive_type(name):
        return "archive"
    if PurePosixPath(name.lower()).name in {"readme", "license", "sha256sums", "sha1sums", "md5sums"}:
        return "text"
    ext = PurePosixPath(name.lower()).suffix
    for kind, exts in KINDS.items():
        if ext in exts:
            return kind
    return "other"


def prefix_base(roots: Mapping[str, Path], root_id: str) -> Path | None:
    """The mount folder a configured B2 key prefix maps to: the root itself, or the folder its per-subfolder roots share.

    A scan root given as ``/mnt/b2-vault-v1/*`` becomes one root per subfolder (``vault-v1/<folder>``); the
    key prefix is still keyed ``vault-v1``. Their common parent is the vault mount, which also holds
    files that sit directly in vault/v1 (Takeout parts among them). None when nothing matches.
    """
    if root_id in roots:
        return roots[root_id]
    parents = {path.parent for key, path in roots.items() if key.startswith(root_id + "/")}
    return parents.pop() if len(parents) == 1 else None


def mount_aliases(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Old mount folder -> the folder that now holds the same files (``CS_MOUNT_ALIASES_JSON``), longest first.

    Saved observations keep the URI they were found under (``file:///mnt/b2-vault-v1/...``). When a mount is retired
    and its files are reached through another one (OpenList, 2026-11-13), the alias maps the old prefix to the new
    folder so those rows still open; the URIs themselves are never rewritten. Byline: Claude Code · Opus 5.5 · 2026-11-13.
    """
    import json
    import os
    env = environ if environ is not None else os.environ
    try:
        obj = json.loads(env.get("CS_MOUNT_ALIASES_JSON") or "{}")
    except ValueError as exc:
        raise ValueError("CS_MOUNT_ALIASES_JSON must be an object of old folder to new folder") from exc
    pairs = {str(k).rstrip("/"): str(v).rstrip("/") for k, v in obj.items() if str(k).strip("/") and str(v).strip("/")}
    return dict(sorted(pairs.items(), key=lambda kv: len(kv[0]), reverse=True))


def aliased(path: str, aliases: Mapping[str, str] | None = None) -> str:
    """A local path with a retired mount prefix replaced by its alias (see ``mount_aliases``); unchanged otherwise."""
    for old, new in (aliases if aliases is not None else mount_aliases()).items():
        if path == old or path.startswith(old + "/"):
            return new + path[len(old):]
    return path


def locate(uri: str, roots: Mapping[str, Path], prefixes: Mapping[str, str]) -> Path:
    """Map a member URI (file:// on the vault mount, or b2://bucket/<si key>) to a path under an authorized root.

    A file:// URI under a retired mount is read through its alias (``CS_MOUNT_ALIASES_JSON``); a b2:// key under a
    retired prefix is read through its current prefix (``CS_RETIRED_KEY_PREFIXES_JSON``, ``locations.py``; Claude
    Code · Opus 5.5 · 2026-11-16, task S5). Raises PermissionError when the URI is of another kind or resolves outside
    every root.
    """
    from .locations import current_key, retired_key_prefixes, upload_storage_bucket, upload_storage_scheme

    parsed = urlparse(uri)
    path: Path | None = None
    bases = list(roots.values())
    if parsed.scheme == "file":
        # url2pathname drops the leading slash of a Windows drive path (/C:/x -> C:\x); on POSIX it only unquotes.
        path = Path(url2pathname(aliased(parsed.path)))
    elif parsed.scheme == "b2":
        key = current_key(unquote(parsed.path).lstrip("/"), retired_key_prefixes())
        for root_id, prefix in prefixes.items():
            base = prefix_base(roots, root_id) if key.startswith(prefix) else None
            if base is not None:
                path = base.joinpath(*key[len(prefix):].split("/"))
                bases.append(base)
                break
    elif (parsed.scheme == "linode" == upload_storage_scheme() and "linode" in roots
          and parsed.netloc == upload_storage_bucket() and not parsed.query and not parsed.fragment):
        parts = unquote(parsed.path.removeprefix("/")).split("/")
        if any(part in ("", ".", "..") for part in parts):
            raise PermissionError("The Linode key has an unsafe path")
        base = roots["linode"]
        path = base.joinpath(*parts)
        bases = [base]
    if path is None:
        raise PermissionError("This file is not on an authorized vault mount: " + uri)
    resolved = path.resolve()
    if not any(resolved == base or resolved.is_relative_to(base) for base in bases):
        raise PermissionError("This file resolves outside the authorized roots")
    return resolved


def _members(unit: dict) -> list[dict]:
    return list((unit.get("payload") or {}).get("members") or [])


def record_entry(entry: str) -> tuple[str, str] | None:
    """Split a record-range entry ``conversations.json#json:/[3]`` into (ZIP entry, ``json:/[3]``); None otherwise."""
    if "#json:/" not in entry:
        return None
    name, pointer = entry.split("#", 1)
    return name, pointer


def record_path(member: str, entry: str) -> str:
    """Display path of an entry; a record range reads ``<zip>/conversations.json record [3]`` so trees don't split it."""
    record = record_entry(entry)
    if not record:
        return f"{member}/{entry}"
    name, pointer = record
    label = pointer.split(":", 1)[1].strip("/").replace("/", " > ")
    return f"{member}/{name} record {label}"


def unit_tree(unit: dict, roots: Mapping[str, Path], prefixes: Mapping[str, str], *,
              list_archives: bool = False, placed_reader=None) -> dict:
    """List a package's or container's files as they sit, archive entries included, with kind and size.

    ``unit`` is a package, or a container shaped the same way (``payload.members``). Output:
    ``{entries: [{path, member, entry, kind, size, version, role?, source_ref?}], truncated, unreadable}``; a whole member carries its stored ``role`` and, when it lives in B2, its ``source_ref`` (the member's ``b2://`` URI). ``path`` is the display
    path (an archive's entries appear under ``<archive>/``); ``member`` and ``entry`` are what /preview takes.
    Sizes come from the catalog when it has them; only files without one are statted, and archives are opened to
    list their entries, both in parallel because every mount call is a B2 round trip. Containment is enforced
    when a file is previewed. Read-only: stats, ZIP central directories and TAR headers only.

    A record range inside a ZIP (``zip:/conversations.json#json:/[3]``) is listed as a ``text`` entry that /preview
    opens as that one record, with the conversation's ``title`` when the detector recorded one. A ChatGPT export ZIP
    is one package with one such entry per conversation (owner, 2026-11-13). With ``list_archives`` the archive it
    sits in is also listed with every entry, so a reviewer sees the whole ZIP (Matt's adoption review, 2026-11-12); without it, the tree is the package's own members.
    """
    from concurrent.futures import ThreadPoolExecutor

    entries: list[dict] = []
    seen: set[tuple[str, str]] = set()
    unreadable: list[dict] = []
    truncated = bool(unit.get("truncated"))
    archive_pages: list[dict] = []
    unpageable = truncated
    need_local: list[tuple[dict, dict]] = []
    members = _members(unit)
    whole_paths = {m.get("path") for m in members if not m.get("record_pointer")}
    for m in members:
        member = m.get("path") or ""
        pointer = m.get("record_pointer") or ""
        meta = m.get("metadata") or {}
        if pointer.startswith("zip:/"):
            entry = pointer[len("zip:/"):]
            if (member, entry) not in seen:
                seen.add((member, entry))
                row = {"path": record_path(member, entry), "member": member, "entry": entry,
                       "kind": "text" if record_entry(entry) else kind_of(entry),
                       "size": meta.get("size"), "version": None}
                if record_entry(entry) and meta.get("title"):
                    row["title"] = meta["title"]  # the conversation's own title (2026-11-13)
                entries.append(row)
            if not (list_archives and record_entry(entry)):
                continue
        if (member, "") in seen:
            continue
        seen.add((member, ""))
        row = {"path": member, "member": member, "entry": "", "kind": kind_of(member), "size": meta.get("size"),
               "version": meta.get("version_id") if m.get("uri", "").startswith("b2://") else None}
        # The member's role and its own B2 address, so the viewer can open an SMS Backup & Restore file through SBV
        # (Matt 2026-11-25 00:04 "yea use sbv"; 2026-11-23 08:22 SBV is the preview engine) instead of raw text.
        if m.get("role"):
            row["role"] = m["role"]
        if m.get("uri", "").startswith("b2://"):
            row["source_ref"] = m["uri"]
        entries.append(row)
        if is_placed(m, placed_reader) or row["size"] is None or row["kind"] == "archive":
            need_local.append((m, row))
    named = {e["member"] for e in entries if e["entry"] and not (list_archives and record_entry(e["entry"]))}

    def visit(item: tuple[dict, dict]):
        m, row = item
        try:
            if is_placed(m, placed_reader):
                with placed_reader(unit, m) as (size, stream, version, source_ref):
                    row["size"] = size
                    row["version"] = version
                    row["source_ref"] = source_ref
                    listed = (list_archive(stream, row["member"], limit=MAX_ZIP_LIST, size=size)
                              if row["kind"] == "archive" and row["member"] not in named else None)
                    return row, listed, None, None
            local = locate(m.get("uri", ""), roots, prefixes)
            if row["size"] is None:
                row["size"] = local.stat().st_size
        except (PermissionError, OSError, PinnedPreviewUnavailable, zipfile.BadZipFile,
                tarfile.TarError, EOFError, ValueError) as exc:
            return row, None, None, str(exc)
        if row["kind"] != "archive" or row["member"] in named:
            return row, None, None, None
        try:
            return row, list_archive(local, row["member"], limit=MAX_ZIP_LIST), local, None
        except (OSError, zipfile.BadZipFile, tarfile.TarError, EOFError, ValueError) as exc:
            return row, None, None, "Archive not listable: " + str(exc)

    with ThreadPoolExecutor(max_workers=16) as pool:
        for row, listed, _local, error in pool.map(visit, need_local):
            if error:
                unreadable.append({"member": row["member"], "detail": error})
                continue
            if listed is None:
                continue
            found, cut = listed
            truncated = truncated or cut
            if cut:
                if archive_type(row["member"]) == "zip" and row["member"] in whole_paths:
                    archive_pages.append({"member": row["member"], "next_offset": MAX_ZIP_LIST})
                else:
                    unpageable = True
            for entry, size in found:
                if (row["member"], entry) in seen:
                    continue
                entries.append({"path": f"{row['member']}/{entry}", "member": row["member"], "entry": entry,
                                "kind": kind_of(entry), "size": size, "version": None})
    entries.sort(key=lambda e: e["path"].lower())
    return {"entries": entries, "truncated": truncated, "unreadable": unreadable,
            "archive_pages": archive_pages, "unpageable": unpageable}


package_tree = unit_tree  # the name the package routes have used since 096766f9


def package_archive_page(unit: dict, member: str, offset: int, roots, prefixes, *, placed_reader=None) -> dict:
    """Read a bounded directory page from a whole ZIP included in the package, not from a record-only pointer."""
    if archive_type(member) != "zip":
        raise ValueError("This archive does not support paged listings")
    matching = [m for m in _members(unit) if m.get("path") == member]
    if not matching or not any(not m.get("record_pointer") for m in matching):
        raise PermissionError("The whole ZIP is not included in this package")
    selected = _checked_member(unit, member, "")
    if is_placed(selected, placed_reader):
        with placed_reader(unit, selected) as (size, stream, _version, _source_ref):
            found, cut = list_archive(stream, member, limit=MAX_ZIP_LIST, offset=offset, size=size)
    else:
        local = locate(selected.get("uri", ""), roots, prefixes)
        found, cut = list_archive(local, member, limit=MAX_ZIP_LIST, offset=offset)
    return {"entries": [{"path": f"{member}/{entry}", "member": member, "entry": entry,
                        "kind": kind_of(entry), "size": size, "version": None} for entry, size in found],
            "next_offset": offset + MAX_ZIP_LIST if cut else None}


def _checked_member(unit: dict, member: str, entry: str) -> dict:
    match = [m for m in _members(unit) if m.get("path") == member]
    if not match:
        raise PermissionError("Not a file of this package or container: " + member)
    if entry:
        if ".." in entry.split("/") or entry.startswith("/") or "\\" in entry:
            raise PermissionError("Unsafe archive entry name")
        if kind_of(member) != "archive":
            raise PermissionError("Entries can only be read from an archive member")
    plain = [m for m in match if not (m.get("record_pointer") or "").startswith("zip:/")] or match
    return plain[0]


def is_placed(member: dict, placed_reader) -> bool:
    return bool(placed_reader is not None and not member.get("record_pointer")
                and (member.get("moved_from") or {}).get("plan_id"))


def _check(unit: dict, member: str, entry: str, roots, prefixes) -> tuple[dict, Path]:
    match = _checked_member(unit, member, entry)
    return match, locate(match.get("uri", ""), roots, prefixes)


def _open(local: Path, member: str, entry: str):
    return open_entry(local, member, entry) if entry else open(local, "rb")


def preview_text(unit: dict, member: str, entry: str, page: int, roots, prefixes,
                 *, view: Literal["head", "tail"] | None = None, placed_reader=None) -> dict:
    """Return a preview of one file as JSON: a page of text, or a structured view for tables, email, SQLite, DOCX.

    Output always has ``{kind, name, size, page, pages, text}``; ``table`` (``{columns, rows, truncated}``),
    ``email`` (``{headers, text, html, attachments}``) or ``sqlite`` (``{tables}``) are added for those kinds; a
    DOCX comes back as paged paragraph text. Text pages are ``TEXT_PAGE`` bytes; a boundary may split a line.
    Optional ``view=head|tail`` overrides page for text/HTML: at most TEXT_PAGE bytes, with
    inclusive byte_start, exclusive byte_end, partial and UTF-8 decoding metadata. These
    use the exact placed B2 version when a host reader is supplied for a relocated whole file.
    Archive entries support head/page only; tail would require sequential decompression.
    Structured handlers keep their views.
    Raises PreviewWindowUnavailable for unsupported windows, ValueError for size limits.
    Read-only; no source writes or whole-file buffering for text windows.
    """
    match = _checked_member(unit, member, entry)
    name = entry or member
    kind = kind_of(name)
    pinned = is_placed(match, placed_reader) and kind != "sqlite"
    local = None if pinned else locate(match.get("uri", ""), roots, prefixes)
    record = record_entry(entry)
    if record and local is not None:
        return _record_preview(local, member, entry, record, page)
    if view is not None and view not in ("head", "tail"):
        raise PreviewWindowUnavailable("Text view must be head or tail")
    if view is not None and kind not in ("text", "html"):
        raise PreviewWindowUnavailable("Head/Tail is available for text and HTML files; use this file's existing preview")
    if view == "tail" and entry:
        raise PreviewWindowUnavailable("Tail is unavailable for archive entries: reading the end requires sequential "
                                       "decompression; use Head or page preview")
    page = max(1, page)
    if pinned:
        with placed_reader(unit, match) as (size, stream, _version, _source_ref):
            if record:
                return _record_preview(stream, member, entry, record, page)
            if entry:
                length = entry_size(stream, member, entry, size=size)
                return _format_preview(name, kind, length, page, view,
                                       lambda: open_entry(stream, member, entry, size=size), archive_entry=True)
            return _format_preview(name, kind, size, page, view, lambda: nullcontext(stream), archive_entry=False)

    assert local is not None
    size = (entry_size(local, member, entry) if entry else local.stat().st_size)
    if kind == "sqlite":
        if entry:
            raise ValueError("A SQLite database inside an archive needs extracting first; it is not previewed")
        return {"kind": kind, "name": name, "size": size, "page": 1, "pages": 1,
                "text": "", "sqlite": sqlite_preview(local)}

    return _format_preview(name, kind, size, page, view, lambda: _open(local, member, entry), archive_entry=bool(entry))


def _format_preview(name, kind, size, page, view, open_stream, *, archive_entry: bool) -> dict:
    """Format windows and structured previews over an already authorized source stream."""
    out: dict = {"kind": kind, "name": name, "size": size, "page": 1, "pages": 1, "text": ""}
    if kind in ("table", "email", "document"):
        with open_stream() as stream:
            data = read_capped(stream)
        if kind == "table":
            out["table"] = table_preview(data, name)
            return out
        if kind == "email":
            out["email"] = email_preview(data)
            out["text"] = out["email"]["text"]
            return out
        text = docx_text(data)
        encoded = text.encode("utf-8")
        out.update(pages=max(1, -(-len(encoded) // TEXT_PAGE)), page=page,
                   text=encoded[(page - 1) * TEXT_PAGE:page * TEXT_PAGE].decode("utf-8", errors="replace"))
        return out
    start = (page - 1) * TEXT_PAGE
    if view == "head":
        start, page = 0, 1
    elif view == "tail":
        start = max(0, size - TEXT_PAGE)
        page = max(1, -(-size // TEXT_PAGE))
    elif size is not None:
        start = min(start, size)
    with open_stream() as stream:
        if archive_entry:
            if start > MAX_ZIP_ENTRY:
                raise ValueError("Page is past the preview limit for an archive entry")
            remaining = start
            while remaining:
                skipped = stream.read(min(remaining, TEXT_PAGE))
                if not skipped:
                    break
                remaining -= len(skipped)
        else:
            stream.seek(start)
        data = stream.read(TEXT_PAGE)
    total = size if size is not None else start + len(data)
    try:
        text = data.decode("utf-8")
        decoding_errors = False
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
        decoding_errors = True
    out.update(page=page, pages=max(1, -(-total // TEXT_PAGE)), size=size,
               text=text, view=view or "page", byte_start=start, byte_end=start + len(data),
               partial=size is None or start > 0 or start + len(data) < size,
               encoding="utf-8", decoding_errors=decoding_errors,
               boundary_note="Byte windows may split lines or multibyte characters. "
               "Invalid or split UTF-8 sequences are displayed as replacement characters.")
    return out


def _record_preview(local: Path | IO[bytes], member: str, entry: str, record: tuple[str, str], page: int) -> dict:
    """One JSON record of a ZIP entry (``conversations.json#json:/[3]``), pretty-printed and paged like text.

    Reads the entry up to MAX_ZIP_ENTRY (ValueError past it), walks the pointer the way the turns route does
    (``package_turns.parse_pointer``) and returns ``{kind: text, name, size, page, pages, text, record_pointer}``.
    KeyError when the pointer does not resolve. Read-only.
    """
    import json

    from .package_turns import UnsupportedPackage, parse_pointer

    name, pointer = record
    try:
        _none, tokens = parse_pointer(pointer)
    except UnsupportedPackage as exc:
        raise KeyError(str(exc)) from exc
    size = entry_size(local, member, name)
    if size is not None and size > MAX_ZIP_ENTRY:
        raise ValueError(f"Too large to preview, {size / 1024 ** 2:.0f} MB")
    with open_entry(local, member, name) as stream:
        data = stream.read(MAX_ZIP_ENTRY + 1)
    if len(data) > MAX_ZIP_ENTRY:
        raise ValueError("Too large to preview")
    node = json.loads(data.decode("utf-8-sig"))
    for token in tokens:
        try:
            node = node[int(token)] if isinstance(node, list) else node[token]
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise KeyError(f"Record {pointer} is not in {name}") from exc
    encoded = json.dumps(node, indent=2, ensure_ascii=False).encode("utf-8")
    pages = max(1, -(-len(encoded) // TEXT_PAGE))
    page = min(max(1, page), pages)
    text = encoded[(page - 1) * TEXT_PAGE:page * TEXT_PAGE].decode("utf-8", errors="replace")
    return {"kind": "text", "name": entry, "size": len(encoded), "page": page, "pages": pages, "text": text,
            "record_pointer": pointer}


def preview_raw(unit: dict, member: str, entry: str, roots, prefixes) -> tuple[Path | None, Iterator[bytes] | None, str, int | None]:
    """Open a file or one archive entry for streaming: (local path for range-capable serving, or a byte iterator, media type, size).

    Raises ValueError with the size when the file is over the preview cap.
    """
    _m, local = _check(unit, member, entry, roots, prefixes)
    name = entry or member
    media = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if not entry:
        size = local.stat().st_size
        if size > MAX_RAW:
            raise ValueError(f"Too large to preview, {size / 1024 ** 2:.0f} MB")
        return local, None, media, size
    size = entry_size(local, member, entry)
    if size is not None and size > MAX_ZIP_ENTRY:
        raise ValueError(f"Too large to preview, {size / 1024 ** 2:.0f} MB")
    return None, iter_chunks(open_entry(local, member, entry)), media, size


def placed_raw(unit, member, entry, placed_reader, resources, range_header):
    """Stream the verified Package version or an entry in that version."""
    selected = _checked_member(unit, member, entry)
    if not is_placed(selected, placed_reader):
        return None
    size, source, version, _source_ref = resources.enter_context(placed_reader(unit, selected))
    media = mimetypes.guess_type(entry or member)[0] or "application/octet-stream"
    headers = {"X-Source-Version-Id": version}
    if entry:
        length = entry_size(source, member, entry, size=size)
        if length is not None:
            if length > MAX_ZIP_ENTRY:
                raise ValueError(f"Too large to preview, {length / 1024 ** 2:.0f} MB")
            headers["Content-Length"] = str(length)
        stream = resources.enter_context(open_entry(source, member, entry, size=size))
        return iter_chunks(stream), media, 200, headers
    if size > MAX_RAW:
        raise ValueError(f"Too large to preview, {size / 1024 ** 2:.0f} MB")
    start, stop = _range_bounds(range_header, size) if range_header else (0, size)
    headers.update({"Accept-Ranges": "bytes", "Content-Length": str(stop - start)})
    if range_header:
        headers["Content-Range"] = f"bytes {start}-{stop - 1}/{size}"

    def chunks():
        source.seek(start)
        remaining = stop - start
        while remaining:
            chunk = source.read(min(remaining, 1024 * 1024))
            if not chunk:
                raise OSError("Placed file ended before the recorded byte count")
            remaining -= len(chunk)
            yield chunk

    return chunks(), media, 206 if range_header else 200, headers


def _range_bounds(header: str, size: int) -> tuple[int, int]:
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", header.strip())
    if match:
        first, last = match.groups()
        if first:
            start = int(first)
            stop = min(int(last) + 1, size) if last else size
            if start < stop:
                return start, stop
        elif last and int(last) > 0 and size:
            return max(0, size - int(last)), size
    raise PinnedPreviewUnavailable("Byte range is unavailable", 416, headers={"Content-Range": f"bytes */{size}"})
