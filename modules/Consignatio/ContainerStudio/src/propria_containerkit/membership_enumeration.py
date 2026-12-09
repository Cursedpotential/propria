"""Freeze an explicit authorized directory listing for selection, without reading file content."""
from __future__ import annotations

import os
import stat
from pathlib import Path

from .membership import MembershipError, MembershipStore, fingerprint, serialized
from .workspace import digest_id, utcnow


class MembershipEnumeration(MembershipStore):
    """Store bounded listing pages in existing Studio observations and metadata."""

    @staticmethod
    def entry(enumeration_id: str, path: str, uri: str, kind: str, size: int, *,
              version: str | None = None, metadata: dict | None = None) -> tuple[str, dict]:
        """Build a saved enumeration entry at the named source version, when available."""
        oid = digest_id("enumeration-entry", enumeration_id, path)
        return oid, {"unit_id": oid, "enumeration_id": enumeration_id, "container_id": None,
                     "package_id": None, "uri": uri, "path": path,
                     "role": "support", "kind": kind, "selectable": kind == "file",
                     "payload": {"uri": uri, "path": path, "kind": kind, "size": size,
                                 "version_id": version, "metadata": metadata or {}}}

    @serialized
    def prepare_apply(self, request: dict, *, actor: str, prepare) -> dict:
        """Freeze an Apply selection and any new exact observations in one workspace transaction."""
        eid = digest_id("prepare-apply", actor, request["request_key"])
        digest = fingerprint(request)

        def replay(saved: dict) -> dict:
            if saved.get("fingerprint") != digest:
                raise MembershipError("idempotency_key_reused", "Request key already names another selection")
            return saved["prepared"]

        old = self.ws._read("cs_meta", eid)
        if old:
            return replay(old)

        prepared, entries = prepare(eid)
        header = {"unit_id": eid, "kind": "apply_selection", "fingerprint": digest,
                  "scope": request, "prepared": prepared, "completed_at": utcnow()}
        rows = [{"rid": self.ws._rid("cs_occurrence", oid), "doc": row} for oid, row in entries]
        try:
            self.ws._query("""BEGIN TRANSACTION;
                CREATE $selection CONTENT $header;
                FOR $row IN $rows { CREATE $row.rid CONTENT $row.doc; };
                COMMIT TRANSACTION;""",
                {"selection": self.ws._rid("cs_meta", eid), "header": header, "rows": rows})
        except Exception:
            old = self.ws._read("cs_meta", eid)
            if old is None:
                raise
            return replay(old)
        saved = self.ws._read("cs_meta", eid)
        if saved is None:
            raise MembershipError("selection_not_saved", "Could not confirm the saved Apply selection; retry the request",
                                  503)
        return replay(saved)

    @serialized
    def enumerate(self, request: dict, folder: Path, *, actor: str, hide=None) -> dict:
        """List a declared direct/recursive scope completely, recording every inaccessible entry.

Input folder must already pass the app's authorized-root resolver. Output: stable
enumeration header and first page. Effects: metadata only; no content reads or movement.
Optional ``include`` (paths relative to ``folder``; ``selection.enumerate_expansion``, 2026-11-21): only entries
equal to or under one of them are recorded, and only folders on the way to them are entered, so a package made
from a selection lists exactly its files with paths relative to one folder.
Optional ``hide`` (folder-relative file paths -> (excluded paths, counts); ``quality.CopyQualityGate``): files Unity
marks excluded are never recorded, and the header counts them in ``excluded_bad_copies`` (Matt 2026-11-24 16:05).
"""
        key = request.get("request_key")
        if not key or not actor:
            raise MembershipError("invalid_command", "Request key and actor required", 422)
        eid = digest_id("enumeration", actor, key)
        digest = fingerprint(request)
        old = self.ws._read("cs_meta", eid)
        if old:
            if old.get("fingerprint") != digest:
                raise MembershipError("idempotency_key_reused", "Request key already names another scope")
            if old.get("state") == "listing":
                raise MembershipError("enumeration_interrupted", "Listing was interrupted; request a new enumeration")
            return self.page_enumeration(eid)
        header = {"unit_id": eid, "kind": "membership_enumeration", "fingerprint": digest,
                  "scope": request, "state": "listing", "started_at": utcnow(),
                  "observation_basis": "live_directory_listing_not_atomic_snapshot"}
        self.ws._write("cs_meta", eid, header)
        include = [p.strip("/") for p in request.get("include") or [] if p.strip("/")]

        def wanted(relative: str) -> tuple[bool, bool]:
            """(record this entry, enter it if a folder) under ``include``; everything when no include is given."""
            if not include:
                return True, True
            inside = any(relative == p or relative.startswith(p + "/") for p in include)
            return inside, inside or any(p.startswith(relative + "/") for p in include)

        stack, pending, errors, count = [folder], [], [], 0
        excluded = {"checked": 0, "excluded": 0, "by_quality": {}, "with_good_copy": 0} if hide else None

        def flush() -> None:
            """Write the pending rows, minus the files ``hide`` marks excluded."""
            nonlocal pending, count
            files = [row["path"] for _oid, row in pending if row["kind"] == "file"]
            if hide is not None and files:
                gone, summary = hide(files)
                for field in ("checked", "excluded", "with_good_copy"):
                    excluded[field] += summary.get(field, 0)
                for quality, n in summary.get("by_quality", {}).items():
                    excluded["by_quality"][quality] = excluded["by_quality"].get(quality, 0) + n
                if summary.get("error"):
                    excluded["error"] = summary["error"]
                kept = [(oid, row) for oid, row in pending if not (row["kind"] == "file" and row["path"] in gone)]
                count -= len(pending) - len(kept)
                pending = kept
            if pending:
                self.ws._write_many("cs_occurrence", pending)
            pending = []
        while stack:
            directory = stack.pop()
            try:
                if directory.is_symlink() or not directory.resolve().is_relative_to(folder):
                    errors.append({"path": directory.relative_to(folder).as_posix(), "code": "scope_changed"})
                    continue
                with os.scandir(directory) as children:
                    for entry in children:
                        path = Path(entry.path)
                        relative = path.relative_to(folder).as_posix()
                        if not request.get("include_hidden", False) and any(part.startswith(".") for part in path.relative_to(folder).parts):
                            continue
                        record, enter = wanted(relative)
                        if not record:
                            # Outside ``include``: never stat'ed, so an unrelated sibling cannot mark the listing partial.
                            if enter and entry.is_dir(follow_symlinks=False):
                                stack.append(path)
                            continue
                        try:
                            info = entry.stat(follow_symlinks=False)
                        except OSError as exc:
                            errors.append({"path": relative, "code": "stat_failed", "message": str(exc)})
                            continue
                        if (not request.get("include_hidden", False) and
                                getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 2)):
                            continue
                        kind = ("symlink" if stat.S_ISLNK(info.st_mode) else
                                "directory" if stat.S_ISDIR(info.st_mode) else "file")
                        pending.append(self.entry(eid, relative, path.as_uri(), kind, info.st_size,
                                                  metadata={"modified_ns": info.st_mtime_ns}))
                        count += 1
                        if len(pending) >= 500:
                            flush()
                        if kind == "directory" and request["scope"] == "recursive":
                            stack.append(path)
            except OSError as exc:
                errors.append({"path": directory.relative_to(folder).as_posix(),
                               "code": "listing_failed", "message": str(exc)})
        flush()
        header.update(state="complete" if not errors else "partial", entry_count=count,
                      excluded_bad_copies=excluded,
                      coverage="complete" if not errors else "partial", findings=errors, completed_at=utcnow())
        self.ws._write("cs_meta", eid, header)
        return self.page_enumeration(eid)

    def page_enumeration(self, enumeration_id: str, after: str = "", limit: int = 250) -> dict:
        """Read a stable page of a saved listing; no later file becomes implicitly selected."""
        header = self.ws._read("cs_meta", enumeration_id)
        if not header or header.get("kind") != "membership_enumeration":
            raise MembershipError("enumeration_not_found", "Unknown enumeration", 404)
        if not 1 <= limit <= 1000:
            raise MembershipError("invalid_page_size", "Page size must be 1–1000", 422)
        prefix = enumeration_id + ":"
        if after and not after.startswith(prefix):
            raise MembershipError("cursor_scope_mismatch", "Cursor belongs to another enumeration")
        rows = self.ws._query("SELECT * FROM cs_occurrence WHERE enumeration_id = $enumeration "
                              "AND unit_id > $after ORDER BY unit_id LIMIT $limit;",
                              {"enumeration": enumeration_id, "after": after[len(prefix):] if after else "",
                               "limit": limit + 1})
        entries = [self.ws._strip(row) for row in rows[:limit]]
        return {"enumeration_id": enumeration_id, "scope": header["scope"], "state": header["state"],
                "coverage": header.get("coverage", "incomplete"), "count": header.get("entry_count", 0),
                "observation_basis": header["observation_basis"], "findings": header.get("findings", []),
                "excluded_bad_copies": header.get("excluded_bad_copies"),
                "entries": entries, "source_files_modified": False,
                "next_cursor": prefix + entries[-1]["unit_id"] if len(rows) > limit else None}
