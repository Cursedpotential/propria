"""Read authorized vault files before discovery, using the existing read-only file handlers."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Literal, Mapping

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse

from .preview import PreviewWindowUnavailable, preview_raw, preview_text, unit_tree


def vault_preview_router(roots: Mapping[str, Path], gate: Callable | None = None) -> APIRouter:
    """Build file browsing routes for the host's authorized source roots.

    Inputs: root IDs and mounted directories, and ``gate`` (returns the app's ``quality.CopyQualityGate``): a file
    Unity marks excluded (scrambled, zero-filled, empty) is refused with 409, so Container Studio never opens a bad
    copy (Matt 2026-11-24 16:05); a failed lookup answers 502. Output: a router under /api/vault.
    Reads source bytes only; no working catalog or discovery record is required or written.
    Choose this for files selected in the vault rather than members of a discovered package.
    """
    router = APIRouter(prefix="/api/vault")
    authorized = {key: value.resolve() for key, value in roots.items()}

    def selected_file(root: str, path: str) -> tuple[dict, str]:
        """Resolve one existing file inside its selected root and describe it to shared handlers."""
        from .api import resolve_scoped

        try:
            _root_id, _subpath, local = resolve_scoped(authorized, root, path)
            # The tree's member path is reused with the same root ID on subsequent requests.
            # Keep it relative to that ID, including legacy nested-root aliases.
            member = "/".join(part for part in path.replace("\\", "/").split("/")
                              if part not in ("", "."))
            if not local.is_file():
                raise HTTPException(404, detail="File not found: " + (member or root))
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        refuse_bad_copy(_root_id, _subpath)
        return {"payload": {"members": [{"path": member, "uri": local.as_uri()}]}}, member

    def refuse_bad_copy(root_id: str, path: str) -> None:
        """409 when Unity marks this file excluded by the copy-quality policy; 502 when the lookup fails."""
        from .quality import CopyQualityUnavailable

        if gate is None:
            return
        try:
            row = gate().excluded_path(root_id, path)
        except CopyQualityUnavailable as exc:
            raise HTTPException(502, detail=str(exc)) from None
        if row is not None:
            raise HTTPException(409, detail=f"This copy is {row['copy_quality']}; Container Studio keeps bad copies "
                                            "out (copy_quality.yaml)" + (" and a good copy exists" if
                                                                          row.get("good_copy_sha1") else ""))

    @router.get("/tree")
    def vault_tree(root: str, path: str):
        """List one selected vault file and its archive entries, with preview kinds and sizes.

        Inputs: authorized root ID and relative file path. Output: the shared file-tree shape,
        including unreadable entries and truncation. Reads only; no discovery or database access.
        """
        unit, _member = selected_file(root, path)
        return unit_tree(unit, authorized, {})

    @router.get("/preview")
    def vault_preview(root: str, path: str, entry: str = "", page: int = Query(1, ge=1, le=100000),
                      view: Literal["head", "tail"] | None = None):
        """Preview a vault file or archive entry using the existing text and structured handlers.

        Inputs: root, relative path, optional archive entry, page, or text view=head|tail.
        Output: preview JSON; text includes exact byte bounds, partial and decoding metadata.
        Head/Tail reads at most 100000 bytes; unsupported windows return 422.
        Checks root containment before reading; never writes or requires a discovered package.
        """
        unit, member = selected_file(root, path)
        try:
            return preview_text(unit, member, entry, page, authorized, {}, view=view)
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except PreviewWindowUnavailable as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc

    @router.get("/raw")
    def vault_raw(root: str, path: str, entry: str = ""):
        """Stream one authorized vault file or archive entry with existing preview size limits.

        Inputs: root, relative path and optional archive entry. Output: raw bytes; plain files
        support range requests. Reads only, with sandbox and nosniff response protections.
        """
        unit, member = selected_file(root, path)
        try:
            local, stream, media, size = preview_raw(unit, member, entry, authorized, {})
        except PermissionError as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(404, detail="File not found: " + str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(413, detail=str(exc)) from exc
        headers = {
            "Content-Security-Policy": "default-src 'none'; img-src 'self' data:; "
            "media-src 'self'; style-src 'unsafe-inline'; sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        }
        if local is not None:
            return FileResponse(local, media_type=media, headers=headers,
                                content_disposition_type="inline")
        if size is not None:
            headers["Content-Length"] = str(size)
        return StreamingResponse(stream, media_type=media, headers=headers)

    return router
