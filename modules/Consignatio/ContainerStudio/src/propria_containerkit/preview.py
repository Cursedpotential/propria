"""Read-only package file tree and preview: stream from the vault mount, never copy to server disk.

Every path is checked twice: it must be a member of the package (or an entry inside a member ZIP),
and its location must resolve under an authorized scan root. ZIP entries are read from the central
directory and streamed one entry at a time; the archive is never extracted.
"""
from __future__ import annotations

import mimetypes
import zipfile
from pathlib import Path, PurePosixPath
from typing import Iterator, Mapping
from urllib.request import url2pathname
from urllib.parse import unquote, urlparse

TEXT_PAGE = 100_000            # bytes of text per preview page
MAX_ZIP_LIST = 20_000          # central-directory entries listed per archive
MAX_ZIP_ENTRY = 64 * 1024 ** 2  # a single ZIP entry streamed for preview
MAX_RAW = 512 * 1024 ** 2      # a plain file streamed for preview (video, PDF, audio)

KINDS = {
    "text": {".txt", ".log", ".md", ".markdown", ".json", ".jsonl", ".csv", ".tsv", ".xml", ".yaml", ".yml",
             ".vcf", ".ics", ".srt", ".vtt", ".ini", ".cfg", ".py", ".js", ".ts", ".sql", ".mbox", ".eml"},
    "html": {".html", ".htm"},
    "image": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".avif", ".tif", ".tiff"},
    "pdf": {".pdf"},
    "audio": {".mp3", ".m4a", ".wav", ".ogg", ".oga", ".aac", ".amr", ".flac", ".opus", ".caf"},
    "video": {".mp4", ".mov", ".webm", ".mkv", ".3gp", ".avi", ".m4v"},
    "archive": {".zip"},
}


def kind_of(name: str) -> str:
    """Name the preview kind of a file from its extension: text, html, image, pdf, audio, video, archive, other."""
    ext = PurePosixPath(name.lower()).suffix
    for kind, exts in KINDS.items():
        if ext in exts:
            return kind
    return "other"


def prefix_base(roots: Mapping[str, Path], root_id: str) -> Path | None:
    """The mount folder a Superindex prefix maps to: the root itself, or the folder its per-subfolder roots share.

    A scan root given as ``/mnt/b2-vault-v1/*`` becomes one root per subfolder (``vault-v1/<folder>``); the
    Superindex prefix is still keyed ``vault-v1``. Their common parent is the vault mount, which also holds
    files that sit directly in vault/v1 (Takeout parts among them). None when nothing matches.
    """
    if root_id in roots:
        return roots[root_id]
    parents = {path.parent for key, path in roots.items() if key.startswith(root_id + "/")}
    return parents.pop() if len(parents) == 1 else None


def locate(uri: str, roots: Mapping[str, Path], prefixes: Mapping[str, str]) -> Path:
    """Map a member URI (file:// on the vault mount, or b2://bucket/<si key>) to a path under an authorized root.

    Raises PermissionError when the URI is of another kind or resolves outside every root.
    """
    parsed = urlparse(uri)
    path: Path | None = None
    bases = list(roots.values())
    if parsed.scheme == "file":
        # url2pathname drops the leading slash of a Windows drive path (/C:/x -> C:\x); on POSIX it only unquotes.
        path = Path(url2pathname(parsed.path))
    elif parsed.scheme == "b2":
        key = unquote(parsed.path).lstrip("/")
        for root_id, prefix in prefixes.items():
            base = prefix_base(roots, root_id) if key.startswith(prefix) else None
            if base is not None:
                path = base.joinpath(*key[len(prefix):].split("/"))
                bases.append(base)
                break
    if path is None:
        raise PermissionError("This file is not on an authorized vault mount: " + uri)
    resolved = path.resolve()
    if not any(resolved == base or resolved.is_relative_to(base) for base in bases):
        raise PermissionError("This file resolves outside the authorized roots")
    return resolved


def _members(package: dict) -> list[dict]:
    return list((package.get("payload") or {}).get("members") or [])


def package_tree(package: dict, roots: Mapping[str, Path], prefixes: Mapping[str, str]) -> dict:
    """List a package's files as they sit in the container, ZIP entries included, with kind and size.

    Output: ``{entries: [{path, member, entry, kind, size, version}], truncated, unreadable}``. ``path`` is the
    display path (an archive's entries appear under ``<archive>/``); ``member`` and ``entry`` are what
    /preview takes. Read-only: stats and central-directory reads only.
    """
    entries: list[dict] = []
    seen: set[tuple[str, str]] = set()
    unreadable: list[dict] = []
    truncated = False
    expand: dict[str, str] = {}
    for m in _members(package):
        member = m.get("path") or ""
        pointer = m.get("record_pointer") or ""
        meta = m.get("metadata") or {}
        if pointer.startswith("zip:/"):
            entry = pointer[len("zip:/"):]
            if (member, entry) not in seen:
                seen.add((member, entry))
                entries.append({"path": f"{member}/{entry}", "member": member, "entry": entry, "kind": kind_of(entry),
                                "size": meta.get("size"), "version": None})
            continue
        if (member, "") in seen:
            continue
        seen.add((member, ""))
        size, version = None, None
        try:
            local = locate(m.get("uri", ""), roots, prefixes)
            size = local.stat().st_size
        except (PermissionError, OSError) as exc:
            unreadable.append({"member": member, "detail": str(exc)})
            local = None
        if m.get("uri", "").startswith("b2://"):
            version = meta.get("version_id")
        entries.append({"path": member, "member": member, "entry": "", "kind": kind_of(member), "size": size,
                        "version": version})
        if kind_of(member) == "archive" and local is not None:
            expand[member] = str(local)
    for member, local in expand.items():
        if any(e["member"] == member and e["entry"] for e in entries):
            continue  # the package already names its entries
        try:
            with zipfile.ZipFile(local) as archive:
                for i, info in enumerate(archive.infolist()):
                    if i >= MAX_ZIP_LIST:
                        truncated = True
                        break
                    if info.is_dir():
                        continue
                    entries.append({"path": f"{member}/{info.filename}", "member": member, "entry": info.filename,
                                    "kind": kind_of(info.filename), "size": info.file_size, "version": None})
        except (OSError, zipfile.BadZipFile, ValueError) as exc:
            unreadable.append({"member": member, "detail": "ZIP not listable: " + str(exc)})
    entries.sort(key=lambda e: e["path"].lower())
    return {"entries": entries, "truncated": truncated, "unreadable": unreadable}


def _check(package: dict, member: str, entry: str, roots, prefixes) -> tuple[dict, Path]:
    match = [m for m in _members(package) if m.get("path") == member]
    if not match:
        raise PermissionError("Not a file of this package: " + member)
    if entry:
        if ".." in entry.split("/") or entry.startswith("/") or "\\" in entry:
            raise PermissionError("Unsafe ZIP entry name")
        if kind_of(member) != "archive":
            raise PermissionError("Entries can only be read from a ZIP member")
    plain = [m for m in match if not (m.get("record_pointer") or "").startswith("zip:/")] or match
    return plain[0], locate(plain[0].get("uri", ""), roots, prefixes)


def preview_text(package: dict, member: str, entry: str, page: int, roots, prefixes) -> dict:
    """Return one page of a text-like file (text, markdown, JSON, CSV, HTML source) as UTF-8 text.

    Output: ``{kind, text, page, pages, size}``. The page is ``TEXT_PAGE`` bytes; a page boundary may
    split a line. Read-only.
    """
    _m, local = _check(package, member, entry, roots, prefixes)
    name = entry or member
    page = max(1, page)
    if entry:
        with zipfile.ZipFile(local) as archive:
            info = archive.getinfo(entry)
            size = info.file_size
            with archive.open(info) as raw:
                start = (page - 1) * TEXT_PAGE
                if start > MAX_ZIP_ENTRY:
                    raise ValueError("Page is past the preview limit for a ZIP entry")
                raw.read(start)
                data = raw.read(TEXT_PAGE)
    else:
        size = local.stat().st_size
        with open(local, "rb") as fh:
            fh.seek((page - 1) * TEXT_PAGE)
            data = fh.read(TEXT_PAGE)
    pages = max(1, -(-size // TEXT_PAGE))
    return {"kind": kind_of(name), "text": data.decode("utf-8", errors="replace"), "page": page, "pages": pages,
            "size": size, "name": name}


def preview_raw(package: dict, member: str, entry: str, roots, prefixes) -> tuple[Path | None, Iterator[bytes] | None, str, int]:
    """Open a file or one ZIP entry for streaming: (local path for range-capable serving, or a byte iterator, media type, size).

    Raises ValueError with the size when the file is over the preview cap.
    """
    _m, local = _check(package, member, entry, roots, prefixes)
    name = entry or member
    media = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if not entry:
        size = local.stat().st_size
        if size > MAX_RAW:
            raise ValueError(f"Too large to preview, {size / 1024 ** 2:.0f} MB")
        return local, None, media, size
    archive = zipfile.ZipFile(local)
    info = archive.getinfo(entry)
    if info.file_size > MAX_ZIP_ENTRY:
        archive.close()
        raise ValueError(f"Too large to preview, {info.file_size / 1024 ** 2:.0f} MB")

    def stream() -> Iterator[bytes]:
        try:
            with archive.open(info) as raw:
                while chunk := raw.read(256 * 1024):
                    yield chunk
        finally:
            archive.close()
    return None, stream(), media, info.file_size
