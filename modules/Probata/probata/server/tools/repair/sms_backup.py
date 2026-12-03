"""Recover a pinned SMS backup into its native Cell bucket without staging payloads."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from typing import BinaryIO

from starlette.concurrency import run_in_threadpool


class RepairCollision(ValueError):
    """A repaired object already exists with a different or missing source identity."""


class RepairFailure(RuntimeError):
    """The pinned source could not be repaired and published."""


def _identity(bucket: str, key: str, version: str) -> bytes:
    fingerprint = hashlib.sha256(json.dumps([bucket, key, version]).encode()).hexdigest()
    return f"v1-{fingerprint}".encode("ascii")


def lint_backup(source: BinaryIO) -> dict:
    """Say whether an SMS backup is well-formed XML, reading it once from start to end without keeping it in memory.

    Input: the backup as a binary stream. Output: ``{ok: True, root, claimed_count, records: {sms, mms}}``, or
    ``{ok: False, error: {message, line, column}, records_before_error}`` at the first place a strict XML parser
    stops. Nothing is repaired and nothing is written (Matt 2026-12-03 15:51-16:09: lint the file once, repair only
    on demand). Strict means lxml without recovery, the same libxml2 parser xmllint uses, with huge values allowed
    because a picture is one attribute of many megabytes.
    """
    from lxml import etree

    counts = {"sms": 0, "mms": 0}
    root = None
    depth = 0
    try:
        for event, element in etree.iterparse(source, events=("start", "end"), recover=False, huge_tree=True,
                                              resolve_entities=False, no_network=True):
            if event == "start":
                if root is None:
                    root = element
                depth += 1
                continue
            depth -= 1
            if depth == 1:
                if element.tag in counts:
                    counts[element.tag] += 1
                element.clear()
                while element.getprevious() is not None:
                    del root[0]
    except etree.XMLSyntaxError as exc:
        line, column = exc.position
        return {"ok": False, "error": {"message": exc.msg, "line": line, "column": column},
                "records_before_error": counts}
    if root is None:
        return {"ok": False, "error": {"message": "The file has no XML root element", "line": 0, "column": 0},
                "records_before_error": counts}
    return {"ok": True, "root": root.tag, "claimed_count": root.get("count"), "records": counts}


def write_recovered_backup(source: BinaryIO, output: BinaryIO, identity: bytes) -> None:
    """Write the complete recovered XML and its source-version identity, one top-level record at a time."""
    from lxml import etree

    parser = etree.iterparse(
        source, events=("start", "end", "comment", "pi"),
        recover=True, huge_tree=True, resolve_entities=False, no_network=True,
    )
    with etree.xmlfile(output, encoding="utf-8") as writer, ExitStack() as document:
        writer.write_declaration()
        writer.write(etree.ProcessingInstruction("propria-sms-repair", identity.decode("ascii")))
        root = None
        depth = 0
        root_text_written = False
        for event, element in parser:
            if event == "start":
                if root is None:
                    if element.tag != "smses":
                        raise RepairFailure("The backup has no SMS XML root")
                    root = element
                    document.enter_context(writer.element(element.tag, element.attrib, nsmap=element.nsmap))
                depth += 1
                continue
            if event == "end":
                depth -= 1
                if depth == 0:
                    if not root_text_written and element.text:
                        writer.write(element.text)
                    document.close()
                    continue
            if event in {"comment", "pi"} and depth == 0:
                if event != "pi" or element.target != "propria-sms-repair":
                    writer.write(element)
            elif depth == 1 and element.getparent() is root:
                if not root_text_written:
                    if root.text:
                        writer.write(root.text)
                    root_text_written = True
                writer.write(element)
                element.clear()
                while element.getprevious() is not None:
                    del root[0]
        if root is None:
            raise RepairFailure("The backup has no recoverable XML document")


def _verified_repair(b2, bucket: str, key: str, identity: bytes, written: int | None = None) -> tuple[str, int] | None:
    from botocore.exceptions import ClientError

    try:
        head = b2.head_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        if exc.response["ResponseMetadata"]["HTTPStatusCode"] == 404:
            return None
        raise
    version, size = head.get("VersionId"), head["ContentLength"]
    if not version or not size:
        raise RepairCollision("The repaired object has no verifiable B2 version and size")
    if written is not None and size != written:
        raise RepairFailure("B2 readback does not match the uploaded repaired XML size")
    marker = b"<?propria-sms-repair " + identity + b"?>"
    # The writer emits the identity directly after the XML declaration.
    prefix = b2.get_object(Bucket=bucket, Key=key, VersionId=version, Range="bytes=0-255")
    with closing(prefix["Body"]) as body:
        lines = body.read(256).splitlines()
    if prefix.get("VersionId") != version or len(lines) < 2 or not lines[1].startswith(marker):
        raise RepairCollision("The repaired XML belongs to a different source version or has no repair provenance")
    return version, size


async def _publish(
    b2, bucket: str, original_key: str, original_version: str, original_size: int,
    upload_url: str, auth: tuple[str, str], identity: bytes,
) -> tuple[int, int]:
    import httpx
    from lxml import etree

    def produce(output: BinaryIO) -> None:
        with output:
            original = b2.get_object(Bucket=bucket, Key=original_key, VersionId=original_version)
            with closing(original["Body"]) as source:
                if original.get("VersionId") != original_version or original["ContentLength"] != original_size:
                    raise RepairFailure("The B2 read differs from the saved Studio source pin")
                try:
                    write_recovered_backup(source, output, identity)
                except etree.LxmlError as exc:
                    raise RepairFailure("lxml could not recover a complete SMS XML stream") from exc

    read_fd, write_fd = os.pipe()
    written = 0
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        producer = executor.submit(produce, os.fdopen(write_fd, "wb"))
        with os.fdopen(read_fd, "rb") as stream:
            async def chunks():
                nonlocal written
                while chunk := await run_in_threadpool(stream.read, 1024 * 1024):
                    written += len(chunk)
                    yield chunk
                # A failed recovery prevents HTTP from sending its terminating chunk.
                await asyncio.wrap_future(producer)

            async with httpx.AsyncClient(auth=auth, timeout=None) as client:
                response = await client.put(upload_url, content=chunks(), headers={"Content-Type": "application/xml"})
    finally:
        # Closing the pipe releases a producer blocked on output if the upload was cancelled.
        executor.shutdown(wait=False)
    return response.status_code, written


async def ensure_repaired_backup(
    b2, *, bucket: str, original_key: str, original_version: str, original_size: int,
    repaired_key: str, upload_url: str, auth: tuple[str, str],
) -> tuple[str, int]:
    """Reuse or create a durable repair while the caller holds the destination lock."""
    identity = _identity(bucket, original_key, original_version)
    existing = await run_in_threadpool(_verified_repair, b2, bucket, repaired_key, identity)
    if existing is not None:
        return existing
    status, written = await _publish(b2, bucket, original_key, original_version, original_size, upload_url, auth, identity)
    if status != 201:
        raise RepairFailure(f"The Cell bucket rejected the repaired XML upload with HTTP {status}")
    verified = await run_in_threadpool(_verified_repair, b2, bucket, repaired_key, identity, written)
    if verified is None:
        raise RepairFailure("The repaired XML was not visible in B2 after native publication")
    return verified
