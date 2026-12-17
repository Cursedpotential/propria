"""Translate current Studio membership into a directory, a bounded preview or a direct transfer."""
from pathlib import PurePosixPath

from anyio import from_thread
from fastapi import HTTPException

from server.studio.vault_delivery import member_redirect, verify_head


def preview_fields(move, item, role):
    from server.api.sms_routes import _is_original_backup
    from server.studio.cell_vault import CellVault

    backup = bool(item.get("association_ids")) and _is_original_backup(item["path"].lstrip("/"))
    return {"role": "sms_backup_xml" if backup else role, "sms_backup": backup,
            "source_ref": CellVault.uri(dict(item, library=move["library"]))}


class PackageDelivery:
    def __init__(self, workspace, unit):
        from propria_containerkit.preview import PinnedPreviewUnavailable
        from server.studio.cell_vault import CellVault

        self.workspace = workspace
        self.cell = unit.get("owner_container_id") or unit["container_id"]
        self.package = unit["unit_id"]
        self.vault = CellVault(workspace, self.cell)
        try:
            self.move = self.vault.require_completed(self.package)
        except PinnedPreviewUnavailable as exc:
            raise HTTPException(exc.status, str(exc)) from exc
        self.root = PurePosixPath(self.move["manifest"]["path"]).parent.parent
        self.index = {item["path"]: item for item in self.move["members"]
                      if item["association_ids"] and item["role"] in ("original", "dependency")}

    def item(self, member):
        path = member["path"]
        if (member.get("record_pointer") or not path or "\\" in path
                or any(p in ("", ".", "..") for p in path.split("/"))):
            raise HTTPException(409, "The selection is not a whole Package file")
        item = self.index.get(f"{self.root}/{path}")
        if not item:
            raise HTTPException(409, "This file is outside the current Package")
        return item

    def tree(self, visible):
        from propria_containerkit.preview import kind_of

        rows, operations = [], []
        for member in visible["payload"]["members"]:
            item = self.item(member)
            path = member["path"]
            operations.append(item["operation"])
            rows.append({
                "path": path, "member": path, "entry": "", "kind": kind_of(path),
                **preview_fields(self.move, item, member.get("role")),
                "version": item["commit"], "size": item["size"],
                "vault_package": self.package, "sha256": item["sha256"],
            })
        if operations:
            from_thread.run(verify_head, self.move, operations)
        return {"entries": rows, "unreadable": [], "truncated": bool(visible.get("truncated")),
                "excluded_bad_copies": visible["excluded_bad_copies"]}

    def open(self, member, version, entry, *, page=None, messages=False):
        from propria_containerkit.preview import TEXT_PAGE, kind_of

        item = self.item(member)
        if version and version != item["commit"]:
            raise HTTPException(409, "File revision changed. Reopen the Package.")
        if entry:
            raise HTTPException(409, "Open the original archive to read this entry")
        if page is None:
            return from_thread.run(member_redirect, self.move, item["operation"])
        if messages:
            from server.api.sms_routes import _saved_page
            from server.studio.sms_source import resolve

            key = self.vault.home["prefix"] + item["path"].split("/", 2)[2]
            pin = resolve(self.workspace, self.cell, package=self.package, key=key)
            if pin.version != item["commit"] or pin.proof["operation"] != self.move["operation"]:
                raise HTTPException(409, "Backup changed. Reopen the Package.")
            return from_thread.run(_saved_page, pin, page)
        name = member["path"]
        kind = kind_of(name)
        if kind not in ("text", "html", "table") or (kind == "table" and
                not name.lower().endswith((".csv", ".tsv"))):
            raise HTTPException(415, "Open the original file for this format")
        size = item["size"]
        pages = max(1, (size + TEXT_PAGE - 1) // TEXT_PAGE)
        page = min(page, pages)
        start = (page - 1) * TEXT_PAGE
        # Workbench reads this exact range from the file host. No bytes cross the metadata server.
        return {"kind": kind, "name": name, "size": size, "page": page, "pages": pages,
                "version": item["commit"], "byte_start": start, "byte_end": min(start + TEXT_PAGE, size)}


def delivery_for(workspace, unit):
    """External proposals have no adopted membership and retain their own preview contract."""
    if not unit.get("owner_container_id") and not any(
        (m.get("moved_from") or {}).get("plan_id") for m in unit.get("payload", {}).get("members", [])
    ):
        return None
    return PackageDelivery(workspace, unit)
