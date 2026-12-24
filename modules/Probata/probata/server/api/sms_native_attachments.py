"""Read a companion from the exact Studio ZIP processed into a native message."""

from __future__ import annotations

import hashlib
import mimetypes
import stat
import zipfile
from contextlib import ExitStack
from pathlib import PurePosixPath
from urllib.parse import quote, unquote, urlsplit

from fastapi import HTTPException
from fastapi.responses import RedirectResponse, StreamingResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from server.api.sms_drive_attachments import CHUNK_SIZE, _byte_range, _recovery_index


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


def _native_zip_packages(placement, row: dict) -> set[str]:
    """Find exact candidate packages from existing publication/recovery pins.

    The scoped placement status below still verifies current membership,
    placement and package state; this only avoids checking unrelated moves.
    """
    import json

    from server.studio.placement_locations import active_stores, recovered_locations, working_location

    membership = placement.store().membership
    publications, _ = membership.placement_records(row["cell_id"])
    recoveries = recovered_locations(membership, row["cell_id"])
    stores = active_stores(placement.env)
    _, current_entries, _ = membership.snapshot(row["cell_id"])
    current = {entry["association_id"]: entry.get("package_id") for entry in current_entries
               if entry["decision"] == "include"}
    matches = set()
    for publication in publications:
        for member in json.loads(publication["receipt_json"])["members"]:
            for association in member["association_ids"]:
                if current.get(association) != member["package_id"]:
                    continue
                location = working_location(member, association, recoveries, stores)
                if (location and location["version"] == row["source_version"]
                        and f"{location['storage_scheme']}:{location['bucket']}/{location['key']}" == row["source_location"]):
                    matches.add(member["package_id"])
    return matches


async def native_zip_attachment(placement, row: dict, member: str, range_header: str | None) -> StreamingResponse | RedirectResponse:
    """Find the matching Studio publication, then open its verified provider version."""
    if row["source_location"].startswith("seafile:"):
        from server.studio.sms_source import resolve
        from server.studio.vault_delivery import redirect, worker_info

        key = row["source_location"].partition("/")[2]
        pin = await run_in_threadpool(resolve, placement.workspace, row["cell_id"], key=key)
        if pin.address != row["source_location"] or pin.version != row["source_version"]:
            raise HTTPException(409, "The conversation ZIP revision changed")
        return redirect(await worker_info("attachment", pin.proof, relative="zip/" + member))
    packages = await run_in_threadpool(_native_zip_packages, placement, row)
    if not packages:
        raise HTTPException(404, "The native attachment's exact ZIP placement was not found")
    matches = []
    for package in sorted(packages):
        after = ""
        while True:
            status = await placement.placement_status(container_id=row["cell_id"], package_id=package, after=after)
            for entry in status["files"]:
                location = entry["location"]
                if not (entry["placed"] and entry["package_id"] == package and location["version"] == row["source_version"]):
                    continue
                scheme = location.get("storage_scheme") or "b2"
                if f"{scheme}:{location['bucket']}/{location['key']}" == row["source_location"]:
                    matches.append(entry)
            after = status.get("next_cursor")
            if not after:
                break
    if len(matches) != 1:
        raise HTTPException(409 if matches else 404, "The native attachment's exact ZIP placement was not unique" if matches
                            else "The native attachment's exact ZIP placement was not found")
    return await run_in_threadpool(_open_companion, placement.workspace, matches[0], member, range_header)


def _recovered_member(resources, archive, entry, member):
    """An explicitly indexed companion must belong to the identical exported conversation."""
    import httpx
    from casebible_index.gdrive_store import open_gdrive_pinned_file
    from casebible_index.object_store import configured_credentials
    from propria_containerkit.preview import MAX_ZIP_ENTRY

    binding = _recovery_index().get("native", {}).get(entry["package_id"], {})
    if binding.get("placed_version") != entry["location"]["version"] or member not in binding.get("members", []):
        raise HTTPException(404, "Attachment absent from the source export")
    client = resources.enter_context(httpx.Client(timeout=60))
    source = resources.enter_context(open_gdrive_pinned_file(
        configured_credentials("gdrive"), binding["version"], binding["size"], client
    ))
    original = resources.enter_context(zipfile.ZipFile(source))
    index = str(PurePosixPath(member).parent.parent / "index.html")
    for candidate in (archive, original):
        indexes = [f for f in candidate.infolist() if f.filename == index]
        if len(indexes) != 1 or indexes[0].file_size > MAX_ZIP_ENTRY:
            raise HTTPException(409, "Cannot verify the exported conversation")
        with candidate.open(indexes[0]) as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != binding["index_sha256"]:
                raise HTTPException(409, "The recovery conversation differs from the placed export")
    return original, binding["version"]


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
            if member not in archive.namelist():
                archive, version = _recovered_member(resources, archive, entry, member)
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
