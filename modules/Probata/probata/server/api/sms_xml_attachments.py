"""Open MMS parts from the exact, already placed XML behind a saved run."""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
from collections import defaultdict
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx
from fastapi import HTTPException, Response
from lxml import etree
from starlette.concurrency import run_in_threadpool

from server.api.sms_drive_attachments import _byte_range
from server.studio.cell_vault import CellVault
from server.studio.sms_source import resolve
from server.studio.vault_delivery import member_redirect


def _placed_run(workspace, run):
    vault = CellVault(workspace, run["cell_id"])
    package = str(PurePosixPath(run["package_dir"]))
    matches = [
        pid for pid, move in vault.moves.items()
        if PurePosixPath(move["manifest"]["path"]).parent.parent.name == package
    ]
    if len(matches) != 1:
        raise HTTPException(409, "The SMS run has no unique placed Package")
    package_id, = matches
    pin = resolve(workspace, run["cell_id"], package=package_id, vault=vault)
    source = run["source_b2_address"], run["source_b2_version_id"]
    if (source not in ((pin.address, pin.version), pin.original) or pin.size != run["source_file_size"]
            or not pin.key.lower().endswith(".xml")):
        raise HTTPException(409, "The placed SMS original differs from the run")
    return vault.moves[package_id], pin


def _identity(attrs, addresses):
    return (attrs.get("date"), attrs.get("msg_box"), attrs.get("address"),
            tuple(sorted((a["type"], a["address"]) for a in addresses)))


def _read_parts(url, pin, rows, existing, wanted):
    # Require a unique RAW match within this run using native time, direction,
    # address and the complete address/type array. Publish no inferred matches.
    by_identity = defaultdict(list)
    for row in rows:
        by_identity[_identity(row, row.get("addrs") or [])].append(row["message"])
    saved = {(item["message"], item.get("sha256")) for item in existing}
    parts = []
    payload = None
    digest = hashlib.sha256()
    size = 0
    record = 0
    parser = etree.XMLPullParser(
        events=("end",), tag=("sms", "mms"), load_dtd=False,
        no_network=True, resolve_entities=False, huge_tree=True,
    )
    try:
        with httpx.stream("GET", url, timeout=120) as source:
            source.raise_for_status()
            for chunk in source.iter_bytes(65536):
                size += len(chunk)
                if size > pin.size:
                    raise HTTPException(409, "The SMS original exceeds its saved size")
                digest.update(chunk)
                parser.feed(chunk)
                for _, elem in parser.read_events():
                    root = elem.getparent()
                    if (root is None or root.tag != "smses" or root.getparent() is not None
                            or root.getroottree().docinfo.doctype):
                        raise HTTPException(409, "Expected a native SMS Backup & Restore XML")
                    record += 1
                    if elem.tag == "mms":
                        matches = by_identity.get(_identity(elem.attrib, [
                            a.attrib for a in elem.findall("./addrs/addr")
                        ]), [])
                        if len(matches) == 1:
                            message, = matches
                            for position, part in enumerate(elem.findall("./parts/part")):
                                mime, data = part.get("ct"), part.get("data")
                                if not mime or not data or data == "null" or mime in {"text/plain", "application/smil"}:
                                    continue
                                decoded = base64.b64decode("".join(data.split()), validate=True)
                                if not decoded:
                                    continue
                                sha256 = hashlib.sha256(decoded).hexdigest()
                                if (message, sha256) in saved:
                                    continue
                                index = len(existing) + len(parts) + 1
                                item = {"index": index, "message": message, "byte_count": len(decoded),
                                        "file_name": part.get("cl") or part.get("name") or "Attachment",
                                        "mime_type": mime, "path": f"xml:{record}:{position}"}
                                parts.append(item)
                                if index == wanted:
                                    payload = decoded
                    root.remove(elem)
            parser.close()
    except (httpx.HTTPError, etree.XMLSyntaxError, binascii.Error, KeyError) as exc:
        raise HTTPException(502, "Could not read the exact SMS original") from exc
    if size != pin.size or digest.hexdigest() != pin.proof["sha256"]:
        raise HTTPException(409, "The SMS original does not match its saved size and digest")
    return parts, payload


async def read_run_xml_parts(workspace, run, rows, existing, *, wanted=None):
    move, pin = await run_in_threadpool(_placed_run, workspace, run)
    redirect = await member_redirect(move, pin.proof["member_operation"])
    return await run_in_threadpool(_read_parts, redirect.headers["location"], pin, rows, existing, wanted)


async def indexed_part(studio, receipt, part):
    """Read only the base64 span verified against this exact XML revision."""
    move, pin = await run_in_threadpool(_placed_run, studio.workspace, receipt)
    item, = [m for m in move["members"] if m["operation"] == pin.proof["member_operation"]]
    from server.studio.vault_delivery import transfer_redirect

    if studio.revisions.address:
        redirect = transfer_redirect(await studio.revisions.path(move, item))
    else:
        redirect = await member_redirect(move, item["operation"])
    start = part["start"]
    end = start + part["encoded_size"] - 1
    if not 0 <= start <= end < pin.size:
        raise HTTPException(409, "Invalid XML attachment position")
    async with studio.vault_client().stream(
        "GET", redirect.headers["location"], headers={"Range": f"bytes={start}-{end}"},
    ) as response:
        if response.status_code != 206 or response.headers.get("content-range") != f"bytes {start}-{end}/{pin.size}":
            raise HTTPException(502, "Vault did not return the requested XML range")
        encoded = await response.aread()
    try:
        payload = base64.b64decode(encoded, validate=True)
    except binascii.Error as exc:
        raise HTTPException(409, "Invalid XML attachment") from exc
    if len(payload) != part["byte_count"] or hashlib.sha256(payload).hexdigest() != part["sha256"]:
        raise HTTPException(409, "The XML attachment changed")
    return payload


def xml_part_response(part, payload, range_header):
    mime = part["mime_type"].lower()
    mime = mime if re.fullmatch(r"[a-z0-9!#$&^_.+-]+/[a-z0-9!#$&^_.+-]+", mime) else "application/octet-stream"
    inline = mime.startswith(("image/", "audio/", "video/")) and mime != "image/svg+xml"
    disposition = "inline" if inline else "attachment"
    start, stop, partial = _byte_range(range_header, len(payload))
    headers = {
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(part['file_name'], safe='')}",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
        "Accept-Ranges": "bytes",
    }
    if partial:
        headers["Content-Range"] = f"bytes {start}-{stop - 1}/{len(payload)}"
    return Response(payload[start:stop], status_code=206 if partial else 200, media_type=mime, headers=headers)
