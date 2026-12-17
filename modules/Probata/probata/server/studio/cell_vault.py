"""One verified read boundary for the library mounted as the Cell vault."""
import hashlib
import json
import os
import stat
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from propria_containerkit.listing import home_for
from propria_containerkit.membership import MembershipStore
from propria_containerkit.preview import PinnedPreviewUnavailable


class CellVault:
    """Resolve server-side placement pins, never client paths or provider roots."""

    def __init__(self, workspace, cell):
        self.cell = cell
        self.home = home_for(workspace, cell)
        store = MembershipStore(workspace)
        self.revision = store._revision(cell)["revision"]
        self.members = {m["association_id"]: m.get("package_id")
                        for m in store.bundle(cell, self.revision)["included_associations"]}
        self.copies = {}
        for file in Path(os.environ["PROPRIA_CELL_RECEIPTS"]).glob("*.jsonl"):
            with file.open(encoding="utf8") as rows:
                for line in rows:
                    if not line.endswith("\n"):
                        continue
                    row = json.loads(line)
                    if row["cell"] != cell or row["event"] != "verified copy":
                        continue
                    source = row["source"]
                    self.copies[self.identity(source)] = row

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
