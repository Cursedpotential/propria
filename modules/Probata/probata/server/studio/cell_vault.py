"""One verified read boundary for the library mounted as the Cell vault."""
import hashlib
import json
import os
import re
import stat
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from propria_containerkit.listing import home_of, stored_home_folder
from propria_containerkit.membership import MembershipStore
from propria_containerkit.metadata_paths import PACKAGE_METADATA
from propria_containerkit.placement import package_folder_of
from propria_containerkit.preview import PinnedPreviewUnavailable


class CellVault:
    """Resolve server-side placement pins, never client paths or provider roots."""

    def __init__(self, workspace, cell, *, head=None, receipt_package=None):
        self.cell = cell
        self._membership = MembershipStore(workspace)
        self.head = head if head is not None else self._membership._head(cell)
        self.home = home_of(cell, stored_home_folder(self.head, cell))
        self.revision = self.head["membership_revision"]
        _, entries, packages = self._membership.snapshot(cell, self.revision)
        self._snapshots = {self.revision: (entries, packages)}
        self.included_associations = [m for m in entries if m["decision"] == "include"]
        self.members = {m["association_id"]: m.get("package_id") for m in self.included_associations}
        store = MembershipStore(workspace)
        self.store = store
        self.head = head if head is not None else store._head(cell)
        self.home = home_of(cell, stored_home_folder(self.head, cell))
        self.revision = self.head["membership_revision"]
        current = store.snapshot(cell, self.revision)
        self._snapshots = {self.revision: current}
        self._rollovers = {}
        _, entries, _ = current
        self.members = {m["association_id"]: m.get("package_id")
                        for m in entries if m["decision"] == "include"}
        self.copies = {}
        self.latest = {}
        self.moves = {}
        self.verified = {}
        ledger = Path(os.environ["PROPRIA_CELL_RECEIPTS"])
        files = ledger.glob("*.jsonl") if receipt_package is None else self._package_files(ledger, receipt_package)
        for file in files:
            with file.open(encoding="utf8") as rows:
                for line in rows:
                    if not line.endswith("\n"):
                        continue
                    row = json.loads(line)
                    if row["cell"] != cell:
                        continue
                    if row.get("contract") == "studio.vault-move/v1":
                        # The publisher appends all events for one Package to one journal.
                        self.moves[row["package"]] = row
                        continue
                    operation = row["operation"]
                    self.latest[operation] = row
                    if row["event"] == "verified copy":
                        self.verified[operation] = row
                        if row.get("source"):
                            self.copies[self.identity(row["source"])] = row

    def _package_files(self, ledger, package):
        """Follow the writer's package journal and only its verified operation receipts."""
        name = "move-" + hashlib.sha256((self.cell + "/" + package).encode()).hexdigest() + ".jsonl"
        journal = ledger / name
        if not journal.is_file():
            # The older ledger predates deterministic move journals.
            yield from ledger.glob("*.jsonl")
            return
        yield journal
        move = self.moves.get(package)
        if not move or move.get("event") != "completed move":
            raise PinnedPreviewUnavailable("Package move is incomplete", 409)
        for item in [move["manifest"], *move["members"]]:
            operation = item["operation"]
            if not isinstance(operation, str) or not re.fullmatch(r"[a-f0-9]{32}", operation):
                raise PinnedPreviewUnavailable("Invalid file receipt identity", 409)
            receipt = ledger / (operation + ".jsonl")
            if not receipt.is_file():
                raise PinnedPreviewUnavailable("Missing file receipt", 409)
            yield receipt

    def require_completed(self, package_id):
        """Read only ledger metadata. The storage worker verifies the actual bytes."""
        receipt = self.moves.get(package_id)
        expected = {a for a, pid in self.members.items() if pid == package_id}
        if not expected or not receipt or receipt.get("event") != "completed move":
            raise PinnedPreviewUnavailable("Package move is incomplete", 409)
        try:
            revision = receipt["membership_revision"]
            if revision != self.revision and not self._unrelated_package_rollover(receipt, package_id, expected):
                raise ValueError("Membership changed outside unrelated package revisions")
            self._check_move(receipt, expected, allow_removal_rollover=revision != self.revision)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise PinnedPreviewUnavailable("Package move does not match the current vault inventory", 409) from exc
        return receipt

    def _snapshot(self, revision):
        """Load an immutable membership snapshot once per revision during a bounded rollover check."""
        if revision not in self._snapshots:
            self._snapshots[revision] = self.store.snapshot(self.cell, revision)
        return self._snapshots[revision]

    @staticmethod
    def _entries_by_package(entries):
        grouped = {}
        for entry in entries:
            grouped.setdefault(entry.get("package_id"), []).append(entry)
        return {package: sorted(rows, key=lambda row: row["association_id"])
                for package, rows in grouped.items()}

    def _unrelated_package_rollover(self, receipt, package_id, expected):
        """Accept an older move across contiguous unrelated package additions or removals.

        Each transition must preserve every retained package definition and every one of its complete membership
        entries. The target package must exist unchanged in every intermediate revision, so remove-then-readd can
        never make a receipt current again. Memoized snapshots prevent per-package duplicate history reads.
        """
        source_revision = receipt["membership_revision"]
        cache_key = (package_id, source_revision, self.revision)
        if cache_key in self._rollovers:
            return self._rollovers[cache_key]
        if (type(source_revision) is not int or source_revision < 1 or source_revision >= self.revision):
            self._rollovers[cache_key] = False
            return False

        previous_header, previous_entries, previous_packages = self._snapshot(source_revision)
        if previous_header["revision"] != source_revision:
            self._rollovers[cache_key] = False
            return False
        if package_id not in previous_packages:
            self._rollovers[cache_key] = False
            return False
        previous_grouped = self._entries_by_package(previous_entries)
        baseline_entries = previous_grouped.get(package_id, [])
        if {entry["association_id"] for entry in baseline_entries if entry["decision"] == "include"} != expected:
            self._rollovers[cache_key] = False
            return False
        baseline_package = previous_packages[package_id]

        for revision in range(source_revision + 1, self.revision + 1):
            header, entries, packages = self._snapshot(revision)
            if (header["revision"] != revision
                    or header.get("parent_revision_id") != previous_header["unit_id"]):
                self._rollovers[cache_key] = False
                return False
            if package_id not in packages or packages[package_id] != baseline_package:
                self._rollovers[cache_key] = False
                return False
            added = set(packages) - set(previous_packages)
            removed = set(previous_packages) - set(packages)
            retained = set(packages) & set(previous_packages)
            if added and removed:
                self._rollovers[cache_key] = False
                return False
            if any(packages[pid] != previous_packages[pid] for pid in retained):
                self._rollovers[cache_key] = False
                return False

            grouped = self._entries_by_package(entries)
            # Unrelated membership changes cannot rewrite a retained or unowned association.
            # A new Package must also have its own distinct folder and association IDs.
            if added:
                folders = [package_folder_of(packages[pid]["definition"]).casefold() for pid in packages]
                prior_ids = {entry["association_id"] for entry in previous_entries}
                if len(folders) != len(set(folders)) or any(
                    entry["association_id"] in prior_ids for pid in added for entry in grouped.get(pid, [])
                ):
                    self._rollovers[cache_key] = False
                    return False
            for retained_package in retained:
                if grouped.get(retained_package, []) != previous_grouped.get(retained_package, []):
                    self._rollovers[cache_key] = False
                    return False
            if grouped.get(None, []) != previous_grouped.get(None, []):
                self._rollovers[cache_key] = False
                return False
            if any(grouped.get(pid, []) for pid in removed):
                self._rollovers[cache_key] = False
                return False
            previous_header, previous_entries, previous_packages, previous_grouped = header, entries, packages, grouped

        self._rollovers[cache_key] = True
        return True

    def _check_move(self, receipt, expected, *, allow_removal_rollover=False):
        if (receipt["contract"] != "studio.vault-move/v1"
                or (not allow_removal_rollover and receipt["membership_revision"] != self.revision)
                or not all(receipt[k] for k in ("library", "operation", "actor", "time", "commit"))):
            raise ValueError("Incomplete move")
        revision = receipt["membership_revision"]
        if type(revision) is not int or not 0 < revision <= self.revision:
            raise ValueError("Invalid move revision")
        if revision != self.revision:
            self._check_package_continuity(receipt["package"], revision, expected)
        manifest = receipt["manifest"]
        parts = manifest["path"].split("/")
        if (len(parts) != 5 or parts[:2] != ["", self.home["folder"]]
                or parts[2] in ("", ".", "..") or parts[3:] != [PACKAGE_METADATA, "manifest.json"]):
            raise ValueError("Wrong Package manifest")
        root = "/".join(parts[:3]) + "/"
        seen, paths, operations = set(), set(), set()
        for item in [manifest, *receipt["members"]]:
            op = item["operation"]
            verified = self.verified[op]
            path = item["path"]
            if (path in paths or op in operations or not path.startswith(root)
                    or any(p in ("", ".", "..") for p in path[1:].split("/"))
                    or verified["library"] != receipt["library"] or verified["package"] != receipt["package"]
                    or not verified["commit"] or verified["size"] < 0
                    or not re.fullmatch("[0-9a-f]{64}", verified["sha256"])
                    or any(verified[k] != item[k] for k in ("path", "size", "sha256", "commit"))):
                raise ValueError("Unverified Package member")
            paths.add(path)
            operations.add(op)
            ids = set(item.get("association_ids", []))
            if seen & ids or ids and item is manifest:
                raise ValueError("Duplicate or misplaced association")
            seen.update(ids)
            if verified.get("source"):
                source = verified["source"]
                removal = self.latest[op]
                if receipt.get("placement_mode") == "in_place":
                    if (source["storage_scheme"] != "seafile" or source["bucket"] != receipt["library"]
                            or "/" + source["key"] != path or source["version"] != item["commit"]
                            or verified.get("source_state") != "present" or removal != verified):
                        raise ValueError("In-place original is not verified at its exact source")
                    continue
                if receipt.get("placement_mode") == "copy_retained":
                    if (not source.get("retain_source") or source["storage_scheme"] != "gdrive"
                            or verified.get("source_state") != "present" or removal != verified
                            or source.get("provider_md5") and verified.get("source_md5") != source["provider_md5"]
                            or item.get("provider_source") != source):
                        raise ValueError("Retained source requires verified copy without removal")
                    continue
                if source.get("retain_source"):
                    raise ValueError("Retained original cannot be moved")
                if source.get("storage_scheme") == "seafile":
                    raise ValueError("Native source requires an in-place receipt")
                if (removal["event"] != "source removal verified" or removal["source_state"] != "absent"
                        or not removal["actor"] or not removal["time"]
                        or any(removal[k] != verified[k] for k in
                               ("source", "library", "package", "path", "size", "sha256", "commit"))):
                    raise ValueError("Source removal unconfirmed")
            elif ids or self.latest[op] != verified:
                raise ValueError("Original lacks provenance or generated file changed")
        if seen != expected or root + PACKAGE_METADATA + "/package.yaml" not in paths:
            raise ValueError("Package membership or metadata incomplete")
        if set(manifest["inventory_operations"]) != operations - {manifest["operation"]}:
            raise ValueError("Inventory mismatch")

    def _check_package_continuity(self, package, revision, expected):
        _, old_entries, old_packages = self._snapshot(revision)
        _, current_entries, current_packages = self._snapshot(self.revision)
        if old_packages[package] != current_packages[package]:
            raise ValueError("Package definition changed after move")

        old_members = {entry["association_id"]: entry for entry in old_entries
                       if entry.get("package_id") == package and entry["decision"] == "include"}
        current_members = {entry["association_id"]: entry for entry in current_entries
                           if entry.get("package_id") == package and entry["decision"] == "include"}
        if old_members.keys() != expected or old_members != current_members:
            raise ValueError("Package associations changed after move")

    @staticmethod
    def identity(source):
        return tuple(source[k] for k in ("storage_scheme", "bucket", "key", "version", "size"))

    def resolve(self, location, associations, package):
        if not any(a in self.members and self.members[a] == package for a in associations):
            raise PinnedPreviewUnavailable("Not a current member of this Cell", 409)
        row = self.copies.get(self.identity(location))
        if not row:
            raise PinnedPreviewUnavailable("This file has no verified Cell vault copy yet", 409)
        relative = location["key"].removeprefix(self.home["prefix"])
        path = "/" + self.home["folder"] + "/" + relative
        if (not location["key"].startswith(self.home["prefix"]) or row["path"] != path
                or any(part in {"", ".", ".."} for part in path[1:].split("/"))
                or row["size"] != location["size"]
                or location.get("sha256") and location["sha256"] != row["sha256"]):
            raise PinnedPreviewUnavailable("The vault receipt differs from the placement", 409)
        return row

    @staticmethod
    def uri(row):
        return "seafile://" + row["library"] + quote(row["path"])

    @staticmethod
    @contextmanager
    def open(row):
        # Walk with pinned directory descriptors. No symlink, parent or absolute lookup.
        parts = row["path"][1:].split("/")
        if not parts or any(p in ("", ".", "..") for p in parts):
            raise PinnedPreviewUnavailable("Invalid vault path", 409)
        flags = os.O_RDONLY | os.O_NOFOLLOW
        fd = os.open(os.environ["PROPRIA_CELL_VAULT"], flags | os.O_DIRECTORY)
        try:
            for part in parts[:-1]:
                child = os.open(part, flags | os.O_DIRECTORY, dir_fd=fd)
                os.close(fd)
                fd = child
            data = os.open(parts[-1], flags | os.O_NONBLOCK, dir_fd=fd)
        finally:
            os.close(fd)
        with os.fdopen(data, "rb") as stream:
            info = os.fstat(data)
            if (not stat.S_ISREG(info.st_mode) or info.st_size != row["size"]
                    or hashlib.file_digest(stream, "sha256").hexdigest() != row["sha256"]):
                raise PinnedPreviewUnavailable("The mounted file differs from its verified revision", 409)
            stream.seek(0)
            yield stream
