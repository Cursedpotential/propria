"""Resolve a saved SBV source or attachment to one completed, current Cell move."""
from pathlib import PurePosixPath
from typing import Any, NamedTuple

from fastapi import HTTPException

HOLDER_BY_CELL = {"sms": "matt", "katrina_data": "katrina"}


class PinnedBackup(NamedTuple):
    proof: dict[str, Any]
    original: tuple[str, str] | None = None

    @property
    def inside(self):
        return self.proof["path"].split("/", 2)[2]

    @property
    def key(self):
        return self.proof["key"]

    @property
    def size(self):
        return self.proof["size"]

    @property
    def cell_id(self):
        return self.proof["cell"]

    @property
    def version(self):
        return self.proof["commit"]

    @property
    def store(self):
        return {"scheme": "seafile", "bucket": self.proof["library"], "pin": self.proof}

    @property
    def address(self):
        return "seafile:" + self.proof["library"] + "/" + self.key


def resolve(workspace, cell, *, package=None, key=None, attachment=None, vault=None, revision=None,
            archive_member_operation=None):
    """Use the approved membership and one exact receipt. Never probe an old provider."""
    from propria_containerkit.preview import PinnedPreviewUnavailable
    from server.studio.cell_vault import CellVault

    head = vault.head if vault is not None else workspace.get_created_container(cell)
    holder = HOLDER_BY_CELL.get(head["label"]) if head else None
    if not holder:
        raise HTTPException(409, "Unknown device holder")
    if vault is None:
        vault = CellVault(workspace, cell, head=head)
    if attachment:
        parts = attachment.split("/")
        if len(parts) < 3 or parts[1] != "attachments" or any(p in ("", ".", "..") for p in parts):
            raise HTTPException(404, "Invalid attachment path")
        package_folder = parts[0]
    elif key and not package:
        package_folder = PurePosixPath(key).parent.name
    if attachment or (key and not package):
        folder = "/" + vault.home["folder"] + "/" + package_folder + "/"
        matches = [pid for pid, move in vault.moves.items()
                   if move.get("manifest", {}).get("path") == folder + ".PACK/manifest.json"]
        if len(matches) != 1:
            raise HTTPException(409, "Attachment awaiting Package move")
        package, = matches
    try:
        move = vault.require_completed(package)
    except PinnedPreviewUnavailable as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    if archive_member_operation is not None:
        from server.studio.vault_archive import archive_processing_lineage

        if not package or key or attachment or revision is None or holder != "matt":
            raise HTTPException(409, "An approved Matt archive member and exact version are required")
        selected = [m for m in move["members"] if m.get("operation") == archive_member_operation
                    and (m["commit"], m["sha256"]) == revision]
        if len(selected) != 1:
            raise HTTPException(409, "No unique verified archive derivative at the approved version")
        source, = selected
        try:
            lineage = archive_processing_lineage(move, source)
            original, = [m for m in move["members"] if m["operation"] == lineage["original"]["operation"]]
            if not all(vault.members.get(a) == package for a in original["association_ids"]):
                raise ValueError("Archive original membership changed")
            if vault.verified[original["operation"]]["source"] != lineage["original"]["provider_source"]:
                raise ValueError("Archive original provider pin changed")
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(409, "Verified archive member lineage differs from its retained original") from exc
        return PinnedBackup({
            **{k: move[k] for k in ("cell", "package", "membership_revision", "operation", "library")},
            **{k: source[k] for k in ("path", "commit", "size", "sha256")},
            "member_operation": source["operation"], "manifest_sha256": move["manifest"]["sha256"],
            "key": vault.home["prefix"] + source["path"].split("/", 2)[2], "holder": holder,
            "archive_lineage": lineage,
        })
    sources = [m for m in move["members"] if m.get("role") == "original" and m.get("association_ids")]
    if key:
        sources = [m for m in sources if vault.home["prefix"] + m["path"].split("/", 2)[2] == key]
    if revision is not None:
        sources = [m for m in sources if (m["commit"], m["sha256"]) == revision]
    if len(sources) != 1:
        raise HTTPException(409, "No unique original in this Package")
    source, = sources
    if not all(vault.members.get(a) == package for a in source["association_ids"]):
        raise HTTPException(409, "Source membership changed")
    if PurePosixPath(source["path"]).parent != PurePosixPath(move["manifest"]["path"]).parent.parent:
        raise HTTPException(409, "Expected the backup at its Package root")
    # The verified source pin establishes lineage only. Never open this address.
    prior = vault.verified[source["operation"]].get("source") or {}
    original = None
    if (prior.get("sha256") == source["sha256"] and prior.get("size") == source["size"]
            and all(prior.get(k) for k in ("storage_scheme", "bucket", "key", "version"))):
        original = (f"{prior['storage_scheme']}:{prior['bucket']}/{prior['key']}", prior["version"])
    return PinnedBackup({
        **{k: move[k] for k in ("cell", "package", "membership_revision", "operation", "library")},
        **{k: source[k] for k in ("path", "commit", "size", "sha256")},
        "member_operation": source["operation"], "manifest_sha256": move["manifest"]["sha256"],
        "key": vault.home["prefix"] + source["path"].split("/", 2)[2], "holder": holder,
    }, original)
