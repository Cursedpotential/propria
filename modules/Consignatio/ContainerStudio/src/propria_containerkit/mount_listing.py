"""The file list Container Studio's detectors work from: a read-only walk of the mounted vault folder.

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-16 (task nosi; the brief and builder-common name Opus 5.5, the model that
> actually ran was Sonnet 5.5)._

Matt, 2026-11-16 ~13:09: "the workflow is scan a directory, identify by signatures incrementally ... then it reads through
to validate the file itself, figure out how many messages, who it's from, makes a suggestion that it should be a package
... it was looking up Superindex when the agent decided to index every conversation and parse every conversation into
individual messages, but we're not doing that, so that call itself is just entirely unnecessary."

So no catalog query decides what a detector sees. ``VaultListing`` lists the files of one authorized scan root by walking
its mount folder (the same folder ``POST /api/scans`` reads), and returns the row shape the SMS, Takeout and reassembly
code already consumed: ``{key, size, modtime, sha1, md5, object_version_id}``. ``key`` is the root's B2 key prefix plus the
path under the mount, so ``b2://bucket/key`` URIs and container and package IDs stay what they were. A mount cannot say a
file's SHA-1, MD5 or B2 version, so those are None; adoption pins them from the shared search through ``pins.py``.

Looking for a file or copies *elsewhere* (a Takeout part, a file an export's index expects) goes to the platform's one
search module (``WorkbenchSearchClient`` -> ``/v1/search``, names), never to a database. The search returns at most
100 rows per call and is a substring match, so a lookup that returns the cap is reported ``truncated`` by its caller.

Read-only: nothing is written and no file is opened for its bytes here.
"""
from __future__ import annotations

import os
import re
import stat as statmod
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from .catalog import WorkbenchSearchClient, search_client
from .inventory import inventory_from_records
from .quality import QUALITY_FIELDS, copy_quality_policy, exclusion_summary
from .models import InventoryRow

from .locations import primary_storage_bucket, primary_storage_scheme  # the one bucket declaration (TASK-263)
SEARCH_CAP = 100  # the search module's per-call maximum (GET /v1/search, limit <= 100)

# Names Matt's SMS Backup & Restore flow produces: the backups (``sms-<stamp>*.xml``, ``calls-<stamp>*.xml``) and the
# export app's own resource files (sms.js, *.css, *.xsl), which are flagged, never packaged. A backup's one dependent
# folder, ``attachments/`` beside it, is matched by ``ATTACHMENTS`` and kept only beside a backup (``sms_backups``).
# There is no ``.derived/`` folder (Matt 2026-11-17 05:49). ``<file>-drive-comments.html`` files are not listed here:
# those files are undecided (docs/OWNER-RULES.md:256). Claude Code · Fable 5.2 · 2026-11-19.
SMS_BACKUP_PATH = re.compile(
    r"(^|/)(sms|calls)-[0-9]{8,}[^/]*\.xml$"
    r"|(^|/)(sms|calls)(_[a-z0-9]+)*\.(js|css|xsl)$"
)
SMS_XML = re.compile(r"(^|/)(sms|calls)-[0-9]{8,}[^/]*\.xml$")
# A file anywhere under an ``attachments/`` folder; group 1 is the folder the ``attachments/`` folder sits in.
ATTACHMENTS = re.compile(r"^(.*/)?attachments/.+$")


def sms_backup_path(relative: str) -> bool:
    """True when a path under the vault is an SMS Backup & Restore file or an export-app resource file beside it."""
    return bool(SMS_BACKUP_PATH.search(relative.lower()))


def takeout_part_path(relative: str) -> bool:
    """True when a path's file name starts with ``takeout-`` (a Google Takeout part)."""
    return PurePosixPath(relative.lower()).name.startswith("takeout-")


def _modtime(seconds: float) -> str:
    """An ISO-8601 UTC time for a file's modification time."""
    return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat()


class VaultListing:
    """List one scan root's folder from the mount and look elsewhere through the shared search.

    Inputs: the mount ``folder`` (already resolved against the authorized roots), the B2 ``key_prefix`` that folder
    stands for (ends with ``/``), the bucket, and optionally a ``search`` client (default ``WorkbenchSearchClient``).
    Output: rows keyed ``key_prefix + path under folder``. Effects: directory reads and one ``lstat`` per matching file
    (parallel, because each stat on the B2 mount is a round trip); symlinks are skipped, never followed; nothing is
    written. Pick it over a catalog reader for every detector input: it is the directory scan Matt described.
    """

    def __init__(self, folder: Path, *, key_prefix: str, bucket: str | None = None,
                 search: WorkbenchSearchClient | None = None, quality=None):
        if key_prefix and not key_prefix.endswith("/"):
            raise ValueError("key_prefix must end with /")
        self.folder = Path(folder)
        self.key_prefix, self.bucket = key_prefix, bucket or primary_storage_bucket()
        self._search = search
        # The host's copy-quality lookup (keys -> rows; the API passes its memoized one, 2026-11-25); None: the search
        # client's ``quality``.
        self._quality = quality
        # Counts of the bad copies the last listing left out (Matt 2026-11-24 16:05); None when not checked.
        self.excluded: dict[str, Any] | None = None

    @property
    def search(self) -> WorkbenchSearchClient:
        """The platform's one search module client, created on first use."""
        if self._search is None:
            self._search = search_client()
        return self._search

    def rows(self, match: Callable[[str], bool] | None = None, *, limit: int | None = None) -> list[dict[str, Any]]:
        """Every file under the folder whose relative path satisfies ``match`` (all files when None), as rows.

        Output: [{key, size, modtime, sha1, md5, object_version_id}] sorted by key; hashes and version are None (a
        mount knows neither). ``limit`` raises RuntimeError when reached, so a listing is never silently partial.
        Effects: one directory walk and one lstat per match; no bytes are read.
        """
        wanted: list[tuple[str, Path]] = []
        for directory, _folders, files in os.walk(self.folder, followlinks=False):
            base = Path(directory)
            for name in files:
                relative = (base / name).relative_to(self.folder).as_posix()
                if match is None or match(relative):
                    wanted.append((relative, base / name))

        def lstat(item: tuple[str, Path]):
            try:
                return item[0], item[1].lstat()
            except OSError:
                return item[0], None

        out = []
        with ThreadPoolExecutor(max_workers=16) as pool:
            for relative, info in pool.map(lstat, wanted):
                if info is None or statmod.S_ISLNK(info.st_mode):
                    continue
                out.append({"key": self.key_prefix + relative, "size": info.st_size,
                            "modtime": _modtime(info.st_mtime), "sha1": None, "md5": None,
                            "object_version_id": None})
        out.sort(key=lambda row: row["key"])
        if limit is not None and len(out) >= limit:
            raise RuntimeError(f"More than {limit} files under {self.key_prefix}; raise the limit")
        return self._without_bad(out)

    def _without_bad(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The rows minus the files Unity marks excluded by the copy-quality policy (scrambled, zero-filled, empty;
        registry ``copy_quality.yaml``). Matt 2026-11-24 16:05: Container Studio never pulls them up. Each kept row
        carries its ``copy_quality`` fields; ``self.excluded`` holds the counts. A search client without a quality
        lookup (a test double) skips this; a failing lookup raises, so no listing is ever half-checked."""
        if not rows or primary_storage_scheme() != "b2":
            return rows
        if self._quality is not None:
            found = self._quality([r["key"] for r in rows])
        else:
            lookup = getattr(self.search, "quality", None)
            if lookup is None:
                return rows
            found = lookup([r["key"] for r in rows], self.bucket)
        policy = copy_quality_policy()
        bad = {k: v for k, v in found.items() if policy.is_excluded(v.get("copy_quality"))}
        self.excluded = exclusion_summary(bad, len(rows))
        kept = []
        for row in rows:
            if row["key"] in bad:
                continue
            kept.append({**row, **{k: (found.get(row["key"]) or {}).get(k) for k in QUALITY_FIELDS}})
        return kept

    def records(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Map rows to inventory records: path relative to the prefix and the primary object-store URI."""
        scheme = primary_storage_scheme()
        return [{"uri": f"{scheme}://{self.bucket}/{r['key']}", "path": r["key"][len(self.key_prefix):],
                 "size": r.get("size"), "sha256": None, "version_id": r.get("object_version_id"), "kind": "file",
                 "metadata": {"source": "mount_scan", "provider": scheme, "bucket": self.bucket, "key": r["key"],
                              "sha1": r.get("sha1"), "md5": r.get("md5"), "modtime": r.get("modtime"),
                              **{k: r[k] for k in QUALITY_FIELDS if r.get(k) is not None}}}
                for r in rows]

    def scan(self, *, limit: int = 2_000_000) -> list[InventoryRow]:
        """Every file under the folder as inventory rows, for the reassembly and selected-AI-chat routes."""
        return list(inventory_from_records(self.records(self.rows(limit=limit + 1))))

    def takeout_parts(self, *, limit: int = 20_000) -> list[dict[str, Any]]:
        """Every file under the folder whose name starts with ``takeout-``; RuntimeError at ``limit`` (never silently partial)."""
        return self.rows(takeout_part_path, limit=limit)

    def sms_backups(self, *, limit: int = 50_000) -> list[dict[str, Any]]:
        """Every SMS Backup & Restore file under the folder, with the ``attachments/`` folder beside each backup.

        Output: rows as ``rows`` gives them: the backups and resource files, plus every file of
        an ``attachments/`` folder that sits in the same folder as an ``sms-*``/``calls-*`` XML (the backup's one
        dependent folder, Matt 2026-11-16 02:02; no ``.derived/``, 2026-11-17). An ``attachments/`` folder with no
        backup beside it is left out, and nothing inside an extracted Takeout folder is listed (a Takeout stays
        whole; its files are the Takeout candidate's). Raises RuntimeError when ``limit`` rows are reached, so the listing is never
        silently partial. Effects: one directory walk; no bytes are read. Claude Code · Opus · 2026-11-17; Drive
        comments exports no longer listed, Claude Code · Fable 5.2 · 2026-11-19.
        """
        def in_takeout(relative: str) -> bool:
            """True inside an extracted Takeout tree (a folder named Takeout...), which stays whole (2026-11-17)."""
            return any(part.startswith("takeout") for part in relative.split("/")[:-1])

        rows = [row for row in self.rows(lambda relative: sms_backup_path(relative)
                                         or bool(ATTACHMENTS.match(relative.lower())))
                if not in_takeout(row["key"][len(self.key_prefix):].lower())]
        prefix = len(self.key_prefix)
        folders = {row["key"][prefix:].lower().rsplit("/", 1)[0] + "/" if "/" in row["key"][prefix:] else ""
                   for row in rows if SMS_XML.search(row["key"][prefix:].lower())}
        out = []
        for row in rows:
            relative = row["key"][prefix:].lower()
            if sms_backup_path(relative) or any(relative.startswith(f + "attachments/") for f in folders):
                out.append(row)
        if len(out) >= limit:
            raise RuntimeError(f"{len(out)} SMS backup rows reach the limit of {limit}; the listing would be partial")
        return out

    def _names(self, words: str, limit: int) -> list[dict[str, Any]]:
        """One names search; rows as {key, size, object_version_id, sha1, copy_quality, quality_basis,
        good_copy_sha1} with the B2 key (or the full path off this bucket). Copy quality is None when unchecked or
        when the search module predates it (2026-11-24)."""
        out = []
        policy = copy_quality_policy()
        for item in self.search.search(words, "names", min(limit, SEARCH_CAP), "file_system"):
            if policy.is_excluded(item.get("copy_quality")):
                continue  # a bad copy is never offered (Matt 2026-11-24 16:05)
            path = str(item.get("path") or "")
            head = f"b2:{self.bucket}/"
            out.append({"key": path[len(head):] if path.startswith(head) else path, "size": item.get("size"),
                        "object_version_id": None, "sha1": item.get("sha1"),
                        **{k: item.get(k) for k in QUALITY_FIELDS}})
        return out

    def find_name(self, name: str, *, limit: int = 20) -> list[dict[str, Any]]:
        """Every indexed file named exactly ``name`` (case-insensitive), by the shared search; at most ``limit``."""
        if not name or "/" in name:
            raise ValueError("a bare file name is required")
        return [r for r in self._names(name, SEARCH_CAP) if PurePosixPath(r["key"]).name.lower() == name.lower()][:limit]

    def find_name_prefix(self, prefix: str, *, limit: int = SEARCH_CAP) -> list[dict[str, Any]]:
        """Every indexed file whose name starts with ``prefix`` (case-insensitive), by the shared search.

        At most ``min(limit, 100)`` rows come back (the search module's cap); a caller that receives that many must
        report the answer ``truncated``.
        """
        if not prefix or "/" in prefix:
            raise ValueError("a bare file name prefix is required")
        return [r for r in self._names(prefix, limit)
                if PurePosixPath(r["key"]).name.lower().startswith(prefix.lower())]
