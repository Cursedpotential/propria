"""Read a companion from the exact Studio ZIP processed into a native message."""

from __future__ import annotations

import mimetypes
import stat
import zipfile
from contextlib import ExitStack
from pathlib import PurePosixPath
from urllib.parse import quote, unquote, urlsplit

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from server.api.sms_drive_attachments import CHUNK_SIZE, _byte_range


def _canonical_path(path: str) -> bool:
    return bool(path) and not any(c in path for c in ("\\", ":", "\x00")) and all(
        part not in ("", ".", "..") for part in path.split("/")
    )


def companion_path(row: dict, reference: dict) -> str | None:
    """Resolve the saved relative URI from the native index's own directory."""
    index, uri = row.get("source_member"), reference.get("uri")
    version, address = row.get("source_version"), row.get("source_location")
    if not (isinstance(index, str) and _canonical_path(index) and PurePosixPath(index).name == "index.html"
            and isinstance(uri, str) and _canonical_path(uri) and uri.startswith("attachments/")
            and reference.get("safe_relative") is True and not reference.get("source_reported_missing")
            and isinstance(version, str) and version not in ("", "null")
            and isinstance(address, str) and address.lower().endswith(".zip") and row.get("cell_id")):
        return None
    return str(PurePosixPath(index).parent / uri)


def companion_mime(member: str) -> str:
    return mimetypes.guess_type(member)[0] or "application/octet-stream"


async def native_zip_attachment(placement, row: dict, member: str, range_header: str | None) -> StreamingResponse:
    """Find the matching Studio publication, then open its verified provider version."""
    after = ""
    while True:
        status = await placement.placement_status(container_id=row["cell_id"], after=after)
        for entry in status["files"]:
            location = entry["location"]
            if not (entry["placed"] and entry["package_id"] and location["version"] == row["source_version"]):
                continue
            scheme = location.get("storage_scheme") or "b2"
            if f"{scheme}:{location['bucket']}/{location['key']}" == row["source_location"]:
                return await run_in_threadpool(_open_companion, placement.workspace, entry, member, range_header)
        after = status.get("next_cursor")
        if not after:
            raise HTTPException(404, "The native attachment's exact ZIP placement was not found")


def _open_companion(workspace, entry: dict, member: str, range_header: str | None) -> StreamingResponse:
    from propria_containerkit.pins import primary_uri
    from propria_containerkit.preview import MAX_ZIP_ENTRY, PinnedPreviewUnavailable

    from server.studio.placed_preview import placed_preview_reader

    package = workspace.get_package(entry["package_id"])
    if not package:
        raise HTTPException(404, "The native attachment's Package was not found")
    members = [item for item in (package.get("payload") or {}).get("members", [])
               if unquote(urlsplit(item.get("uri") or "").path).removeprefix("/") == entry["expected_destination"]
               and not item.get("record_pointer")
               and (item.get("moved_from") or {}).get("plan_id") == entry["plan_id"]]
    if len(members) != 1:
        raise HTTPException(404, "The native attachment's ZIP is not a unique placed Package member")

    location = entry["location"]
    reader = placed_preview_reader(workspace, location["bucket"])
    try:
        with ExitStack() as resources:
            size, source, version, uri = resources.enter_context(reader(package, members[0]))
            if (version != location["version"] or size != location["size"]
                    or uri != primary_uri(location["bucket"], location["key"],
                                          scheme=location.get("storage_scheme") or "b2")):
                raise HTTPException(409, "The native attachment's ZIP placement changed")
            archive = resources.enter_context(zipfile.ZipFile(source))
            entries = [item for item in archive.infolist() if item.filename == member]
            if len(entries) != 1:
                raise HTTPException(404, "The native attachment was not found as a unique ZIP member")
            info = entries[0]
            mode = stat.S_IFMT(info.external_attr >> 16)
            if info.is_dir() or mode not in (0, stat.S_IFREG):
                raise HTTPException(404, "The native attachment ZIP member is not a regular file")
            if info.file_size > MAX_ZIP_ENTRY:
                raise HTTPException(413, "The native attachment exceeds the Studio ZIP entry limit")
            start, stop, partial = _byte_range(range_header, info.file_size)
            stream = resources.enter_context(archive.open(info))
            stream.seek(start)
            content_type = companion_mime(member)
            inline = content_type.startswith(("image/", "audio/", "video/")) and content_type != "image/svg+xml"
            disposition = "inline" if inline else "attachment"
            name = quote(PurePosixPath(member).name, safe="")
            headers = {
                "Content-Disposition": f"{disposition}; filename*=UTF-8''{name}",
                "Content-Length": str(stop - start),
                "Accept-Ranges": "bytes",
                "Cache-Control": "private, max-age=300",
                "X-Content-Type-Options": "nosniff",
                "X-Source-Version-Id": version,
            }
            if partial:
                headers["Content-Range"] = f"bytes {start}-{stop - 1}/{info.file_size}"

            def chunks():
                remaining = stop - start
                while remaining:
                    data = stream.read(min(remaining, CHUNK_SIZE))
                    if not data:
                        raise OSError("Native attachment ended before its ZIP member size")
                    remaining -= len(data)
                    yield data

            cleanup = resources.pop_all()
            return StreamingResponse(chunks(), status_code=206 if partial else 200, media_type=content_type,
                                     headers=headers, background=BackgroundTask(cleanup.close))
    except PinnedPreviewUnavailable as exc:
        raise HTTPException(exc.status, str(exc), headers=exc.headers) from exc
    except (OSError, EOFError, zipfile.BadZipFile, NotImplementedError, RuntimeError) as exc:
        raise HTTPException(502, "Studio could not read the native attachment ZIP") from exc
