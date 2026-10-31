"""Inventory a container's bucket objects and archive entries without downloading archives whole.

Inputs: a read-only ObjectStore, a root and a prefix or archive key. Outputs: listed objects with
their exact B2 versions, archive entries (path, size, CRC32) and the mapping between entries and
extracted files with every disagreement named. Effects: signed GET/HEAD reads only. A zip is read
through its central directory with ranged GETs; a tar or tar.gz is streamed once, in windows.
"""

from __future__ import annotations

import zlib
from collections.abc import AsyncIterator

import httpx

from ..archive_members import list_members
from ..object_store import ObjectStore
from .container_models import ContainerRoot

PAGE = 500
ZERO_BLOCK = bytes(512)


class TarFormatError(ValueError):
    """The stream is not a readable tar (bad checksum, truncated gzip or truncated entry)."""


async def list_objects(
    store: ObjectStore, root: ContainerRoot, prefix: str
) -> AsyncIterator[list[dict]]:
    """Yield every object under a root-relative prefix, newest version, one page at a time.

    Inputs: store, root, folder prefix ending in ``/``. Output: pages of {path, size, version_id,
    etag, last_modified} with root-relative paths. Effects: one signed ListObjectVersions per page.
    Folder markers (keys ending in ``/``) are skipped; there is no cap on how many pages follow.
    """
    key_marker = version_marker = None
    while True:
        page = await store.list_versions(
            root.key(prefix),
            delimiter=None,
            key_marker=key_marker,
            version_id_marker=version_marker,
            max_keys=PAGE,
        )
        items = [
            {
                "path": v.key[len(root.prefix) :],
                "size": v.size,
                "version_id": v.version_id,
                "etag": v.etag,
                "last_modified": v.last_modified,
            }
            for v in page.versions
            if not v.key.endswith("/") and v.key.startswith(root.prefix)
        ]
        if items:
            yield items
        if not page.next_key_marker and not page.next_version_marker:
            return
        key_marker, version_marker = page.next_key_marker, page.next_version_marker


def zip_entries(
    store: ObjectStore, key: str, size: int, version_id: str | None, client: httpx.Client
) -> list[dict]:
    """Read a zip's entries from its central directory by ranged GET, never the whole archive.

    Inputs: store, archive key, pinned size and version, a synchronous client. Output: entries
    [{path, size, crc32}] in archive order, directories omitted. Effects: a few ranged reads.
    """
    return [
        {"path": m.member_path, "size": m.byte_size, "crc32": m.crc32}
        for m in list_members(store, key, size, client, version_id=version_id)
    ]


def _octal(field: bytes) -> int:
    """Parse a tar numeric field: octal text, or base-256 when the high bit of the first byte is
    set."""
    if field and field[0] & 0x80:
        return int.from_bytes(bytes([field[0] & 0x7F]) + field[1:], "big")
    text = field.split(b"\0", 1)[0].strip()
    return int(text, 8) if text else 0


def _text(raw: bytes) -> str:
    """Decode a NUL-terminated tar string as UTF-8."""
    return raw.split(b"\0", 1)[0].decode("utf-8", "replace")


class TarStreamReader:
    """Parse a tar or tar.gz fed in windows and report each regular file with its CRC32.

    Inputs: byte windows via ``feed``. Output: entries {path, size, crc32} as each file's body
    ends. Effects: none beyond memory of one 512-byte block plus the current long name; the body
    of a file is hashed as it passes and never kept. Handles ustar prefixes, GNU long names and
    pax ``path``/``size`` records, which cover what common archivers write.
    """

    def __init__(self, compressed: bool) -> None:
        """Start a reader for a plain tar or a gzip-wrapped one."""
        self._gz = zlib.decompressobj(16 + zlib.MAX_WBITS) if compressed else None
        self._compressed = compressed
        self._buf = bytearray()
        self._phase = "header"
        self._remaining = 0
        self._pad = 0
        self._meta = bytearray()
        self._meta_kind = b""
        self._name_override: str | None = None
        self._size_override: int | None = None
        self._path = ""
        self._crc = 0
        self._size = 0
        self.skipped = 0

    def feed(self, data: bytes) -> list[dict]:
        """Add one window and return the entries it completed."""
        if self._gz is not None:
            data = self._decompress(data)
        self._buf += data
        return self._parse()

    def _decompress(self, data: bytes) -> bytes:
        """Inflate a window, restarting for concatenated gzip members."""
        assert self._gz is not None
        out = bytearray()
        while data:
            try:
                out += self._gz.decompress(data)
            except zlib.error as exc:
                raise TarFormatError(f"gzip stream is corrupt: {exc}") from None
            if self._gz.eof and self._gz.unused_data:
                data = self._gz.unused_data
                self._gz = zlib.decompressobj(16 + zlib.MAX_WBITS)
            else:
                break
        return bytes(out)

    def finish(self) -> None:
        """Check the stream ended cleanly; raises TarFormatError if it was cut short."""
        if self._gz is not None and not self._gz.eof:
            raise TarFormatError("gzip stream ended early")
        if self._phase != "header" or any(self._buf.strip(b"\0")):
            raise TarFormatError("tar ended inside an entry")

    def _parse(self) -> list[dict]:
        """Advance the header/body/padding state machine over the buffered bytes."""
        done: list[dict] = []
        while True:
            if self._phase == "header":
                if len(self._buf) < 512:
                    return done
                block = bytes(self._buf[:512])
                del self._buf[:512]
                if block == ZERO_BLOCK:
                    continue
                self._open(block)
            elif self._phase in {"meta", "data"}:
                take = min(self._remaining, len(self._buf))
                if take:
                    chunk = bytes(self._buf[:take])
                    del self._buf[:take]
                    self._remaining -= take
                    if self._phase == "meta":
                        self._meta += chunk
                    else:
                        self._crc = zlib.crc32(chunk, self._crc)
                if self._remaining:
                    return done
                self._phase = "pad"
            elif self._phase == "pad":
                if len(self._buf) < self._pad:
                    return done
                del self._buf[: self._pad]
                self._phase = "header"
                if self._meta_kind:
                    self._apply_meta()
                else:
                    done.append({"path": self._path, "size": self._size, "crc32": self._crc})

    def _open(self, block: bytes) -> None:
        """Read one header block and set up the phase for its body."""
        expected = _octal(block[148:156])
        actual = sum(block[:148]) + 8 * 32 + sum(block[156:])
        if actual != expected:
            raise TarFormatError("tar header checksum mismatch")
        kind = block[156:157]
        size = _octal(block[124:136])
        self._pad = (512 - size % 512) % 512
        if kind in {b"L", b"K", b"x", b"g"}:
            self._phase, self._meta_kind, self._remaining, self._meta = (
                "meta",
                kind,
                size,
                bytearray(),
            )
            return
        self._meta_kind = b""
        name = _text(block[0:100])
        if block[257:262] == b"ustar" and _text(block[345:500]):
            name = _text(block[345:500]) + "/" + name
        if self._name_override is not None:
            name, self._name_override = self._name_override, None
        if self._size_override is not None:
            size, self._size_override = self._size_override, None
            self._pad = (512 - size % 512) % 512
        if kind in {b"0", b"\0", b"7"}:
            self._phase, self._remaining = "data", size
            self._path, self._size, self._crc = name, size, 0
        else:
            # Directories, links and devices carry no content to inventory; a body is skipped.
            self.skipped += 1
            self._phase, self._remaining = "data", size
            self._path, self._size, self._crc = "", size, 0
            self._meta_kind = b"skip"

    def _apply_meta(self) -> None:
        """Apply a finished extension header to the entry that follows it."""
        kind, body = self._meta_kind, bytes(self._meta)
        self._meta_kind = b""
        if kind == b"skip":
            return
        if kind == b"L":
            self._name_override = _text(body)
        elif kind == b"x":
            for record in body.split(b"\n"):
                _, _, rest = record.partition(b" ")
                name, _, value = rest.partition(b"=")
                if name == b"path":
                    self._name_override = value.decode("utf-8", "replace")
                elif name == b"size" and value.isdigit():
                    self._size_override = int(value)


def map_entries(entries: list[dict], files: dict[str, int]) -> tuple[list[dict], dict[str, dict]]:
    """Map archive entries onto extracted files and name every disagreement.

    Inputs: entries [{path, size, crc32}] and the extracted files as {path relative to the
    extracted folder: size}. Output: (entry results with extracted_as and mismatch, member flags
    keyed by relative path with archive_entry and mismatch). Effects: none. An archive that
    wraps everything in one top folder is matched with or without that folder, whichever matches
    more files. CRC32 of the extracted bytes is not recomputed here; B2 stores none, and only a
    full read of every file could, so the CRC recorded is the archive's own.
    """
    tops = {e["path"].split("/", 1)[0] for e in entries if "/" in e["path"]}
    top = (
        next(iter(tops)) + "/" if len(tops) == 1 and all("/" in e["path"] for e in entries) else ""
    )

    def strip(path: str, drop: str) -> str:
        return path[len(drop) :] if drop and path.startswith(drop) else path

    def hits(drop: str) -> int:
        return sum(1 for e in entries if strip(e["path"], drop) in files)

    drop = top if top and hits(top) > hits("") else ""
    results, flags, seen = [], {}, set()
    for entry in entries:
        relative = strip(entry["path"], drop)
        result = {**entry, "extracted_as": None, "mismatch": None, "mismatch_detail": None}
        if relative in seen:
            result.update(
                mismatch="duplicate_entry", mismatch_detail="path appears twice in the archive"
            )
        elif relative not in files:
            result.update(
                mismatch="entry_not_extracted", mismatch_detail="no extracted file at this path"
            )
        else:
            seen.add(relative)
            result["extracted_as"] = relative
            if files[relative] != entry["size"]:
                detail = (
                    f"archive entry {entry['size']} bytes, extracted file {files[relative]} bytes"
                )
                result.update(mismatch="size_mismatch", mismatch_detail=detail)
                flags[relative] = {
                    "archive_entry": entry["path"],
                    "mismatch": "size_mismatch",
                    "mismatch_detail": detail,
                }
            else:
                flags[relative] = {
                    "archive_entry": entry["path"],
                    "mismatch": None,
                    "mismatch_detail": None,
                }
        results.append(result)
    for relative in files:
        if relative not in flags:
            flags[relative] = {
                "archive_entry": None,
                "mismatch": "extracted_not_in_archive",
                "mismatch_detail": "no archive entry maps to this file",
            }
    return results, flags


def archive_kind(key: str) -> str | None:
    """Return ``zip``, ``tar``, ``tar.gz`` or None (an archive format this step cannot read)."""
    lowered = key.lower()
    if lowered.endswith(".zip"):
        return "zip"
    if lowered.endswith((".tar.gz", ".tgz")):
        return "tar.gz"
    if lowered.endswith(".tar"):
        return "tar"
    return None


async def tar_entries(
    store: ObjectStore, key: str, version_id: str | None, compressed: bool, beat
) -> list[dict]:
    """Stream a tar or tar.gz once and return its regular entries with CRC32.

    Inputs: store, key, pinned version, whether gzip-wrapped, a heartbeat callable. Output:
    entries [{path, size, crc32}]. Effects: one streamed GET in bounded windows; ``beat`` is
    called per window so a long archive keeps its Activity alive. Raises TarFormatError.
    """
    reader = TarStreamReader(compressed)
    entries: list[dict] = []
    read = 0
    async for window in store.stream(key, version_id=version_id):
        entries += reader.feed(window)
        read += len(window)
        beat(read, len(entries))
    reader.finish()
    return entries


__all__ = [
    "TarFormatError",
    "TarStreamReader",
    "archive_kind",
    "list_objects",
    "map_entries",
    "tar_entries",
    "zip_entries",
]
