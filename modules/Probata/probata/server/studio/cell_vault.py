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
            self._check_move(receipt, expected)
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise PinnedPreviewUnavailable("Package move does not match the current vault inventory", 409) from exc
        return receipt

    def _check_move(self, receipt, expected):
        if (receipt["contract"] != "studio.vault-move/v1"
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
                removal = self.latest[op]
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
        if revision not in self._snapshots:
            _, entries, packages = self._membership.snapshot(self.cell, revision)
            self._snapshots[revision] = (entries, packages)
        old_entries, old_packages = self._snapshots[revision]
        current_entries, current_packages = self._snapshots[self.revision]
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
