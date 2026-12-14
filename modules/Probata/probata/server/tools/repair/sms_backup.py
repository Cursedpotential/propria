"""Lint a pinned SMS backup and stream a recovered XML copy back to its Cell without staging XML on disk."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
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


def repaired_sibling(key: str) -> str:
    return key.removesuffix(".xml") + ".repaired.xml"


def verified_root_repair(record: dict, *, bucket: str, key: str, version: str, size: int) -> dict | None:
    """Return the current repaired pin only for a linted replacement of this exact Linode original."""
    if (not isinstance(record, dict) or record.get("storage_scheme") != "linode" or record.get("bucket") != bucket
            or record.get("original") != {"key": key, "version": version, "size": size}):
        return None
    repair = record.get("repaired")
    lint = record.get("lint_after")
    if not isinstance(repair, dict) or not isinstance(lint, dict):
        return None
    repaired_version = repair.get("version")
    repaired_size = repair.get("size")
    if (repair.get("key") != key or not isinstance(repaired_version, str) or repaired_version in ("", "null", version)
            or type(repaired_size) is not int or repaired_size <= 0
            or not re.fullmatch(r"[0-9a-f]{64}", repair.get("sha256") or "")
            or lint.get("ok") is not True or lint.get("b2_version_id") != repaired_version
            or lint.get("size") != repaired_size):
        return None
    return repair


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


def write_recovered_backup(source: BinaryIO, output: BinaryIO, identity: bytes) -> list[dict]:
    """Write the complete recovered XML and its source-version identity, one top-level record at a time.

    Output: what the recovering parser had to get past, one ``{line, column, message}`` per problem, in file order.
    """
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
    return [{"line": entry.line, "column": entry.column, "message": entry.message} for entry in parser.error_log]


async def _publish(
    store, bucket: str, original_key: str, original_version: str, original_size: int,
    upload_url: str, auth: tuple[str, str], identity: bytes, auth_headers: dict[str, str] | None,
) -> tuple[int, int, list[dict]]:
    import httpx
    from lxml import etree

    def produce(output: BinaryIO) -> list[dict]:
        with output:
            original = store.get_object(Bucket=bucket, Key=original_key, VersionId=original_version)
            with closing(original["Body"]) as source:
                if original.get("VersionId") != original_version or original["ContentLength"] != original_size:
                    raise RepairFailure("The object read differs from the saved Studio source pin")
                try:
                    return write_recovered_backup(source, output, identity)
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

            async with httpx.AsyncClient(auth=auth, headers=auth_headers, timeout=None) as client:
                response = await client.put(upload_url, content=chunks(), headers={"Content-Type": "application/xml"})
    finally:
        # Closing the pipe releases a producer blocked on output if the upload was cancelled.
        executor.shutdown(wait=False)
    return response.status_code, written, producer.result()


async def repair_beside(
    store, *, bucket: str, key: str, version: str, size: int, destination: str,
    upload_url: str, auth: tuple[str, str], auth_headers: dict[str, str] | None = None,
) -> dict:
    """Stream a versioned repair into a sibling file, preserving the placed original."""
    from botocore.exceptions import ClientError

    identity = _identity(bucket, key, version)

    def existing() -> dict | None:
        try:
            return store.head_object(Bucket=bucket, Key=destination)
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                raise
            return None

    def matches(repaired_version: str) -> bool:
        content = store.get_object(Bucket=bucket, Key=destination, VersionId=repaired_version, Range="bytes=0-511")
        with closing(content["Body"]) as source:
            return (content.get("VersionId") == repaired_version
                    and b"<?propria-sms-repair " + identity + b"?>" in source.read())

    head = await run_in_threadpool(existing)
    problems = None
    if head is None:
        status, written, problems = await _publish(store, bucket, key, version, size, upload_url, auth,
                                                   identity, auth_headers)
        if status not in (200, 201):
            raise RepairFailure(f"The Cell bucket rejected the repaired XML upload with HTTP {status}")
        head = await run_in_threadpool(existing)
        if head is None or head["ContentLength"] != written:
            raise RepairFailure("The object store did not confirm the repaired XML size")
    repaired_version = head.get("VersionId")
    if not repaired_version or repaired_version == "null" or not await run_in_threadpool(matches, repaired_version):
        raise RepairCollision(f"{destination} does not name a versioned repair of this original")
    return {"original": {"key": key, "version": version, "size": size},
            "repaired": {"key": destination, "version": repaired_version, "size": head["ContentLength"]},
            "problems": problems}


def publish_root_repair(store, bucket: str, original: dict, stage: dict) -> dict:
    """Verify a staged repair, keep the exact original as .bak and publish the repaired bytes at the root key."""
    from botocore.exceptions import ClientError

    def head_optional(key: str) -> dict | None:
        try:
            return store.head_object(Bucket=bucket, Key=key)
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                raise
            return None

    def pinned_body(pin: dict):
        obj = store.get_object(Bucket=bucket, Key=pin["key"], VersionId=pin["version"])
        if obj.get("VersionId") != pin["version"] or obj["ContentLength"] != pin["size"]:
            obj["Body"].close()
            raise RepairFailure("The file read differed from its exact object pin")
        return closing(obj["Body"])

    def checksum(pin: dict) -> str:
        digest = hashlib.sha256()
        read = 0
        with pinned_body(pin) as source:
            for chunk in source.iter_chunks(1024 * 1024):
                read += len(chunk)
                digest.update(chunk)
        if read != pin["size"]:
            raise RepairFailure("The object ended before its published size")
        return digest.hexdigest()

    def current_pin(key: str, head: dict | None) -> dict:
        if not head or head.get("VersionId") in (None, "null"):
            raise RepairFailure(f"{key} has no published version")
        return {"key": key, "version": head["VersionId"], "size": head["ContentLength"]}

    key, version = original["key"], original["version"]
    backup_key = key + ".bak"
    with pinned_body(stage) as source:
        lint = lint_backup(source)
    if not lint["ok"] or not sum(lint["records"].values()):
        raise RepairFailure("The staged repair did not pass strict XML lint with SMS records")
    repaired_checksum = checksum(stage)
    original_checksum = checksum(original)
    head = head_optional(backup_key)
    if head is None:
        source_meta = store.head_object(Bucket=bucket, Key=key, VersionId=version).get("Metadata", {})
        store.copy_object(Bucket=bucket, Key=backup_key, CopySource={"Bucket": bucket, "Key": key, "VersionId": version},
                          MetadataDirective="REPLACE", Metadata=source_meta | {"propria-original-version": version},
                          ContentType="application/xml")
        head = head_optional(backup_key)
    backup = current_pin(backup_key, head)
    if backup["size"] != original["size"] or checksum(backup) != original_checksum:
        raise RepairCollision(f"{backup_key} does not match the original's exact bytes")

    metadata = {"propria-original-version": version, "propria-repair-stage-version": stage["version"],
                "propria-repair-sha256": repaired_checksum}
    current = head_optional(key)
    if current and current.get("VersionId") == version:
        store.copy_object(Bucket=bucket, Key=key,
                          CopySource={"Bucket": bucket, "Key": stage["key"], "VersionId": stage["version"]},
                          MetadataDirective="REPLACE", Metadata=metadata, ContentType="application/xml")
        current = head_optional(key)
    if not current or any(current.get("Metadata", {}).get(name) != value for name, value in metadata.items()):
        raise RepairCollision(f"{key} has a different version at the Package root")
    repaired = current_pin(key, current)
    if repaired["size"] != stage["size"] or checksum(repaired) != repaired_checksum:
        raise RepairFailure("The repaired XML at the Package root differs from the verified stage")
    return {"backup": backup | {"sha256": original_checksum}, "repaired": repaired | {"sha256": repaired_checksum},
            "recovery_stage": stage | {"sha256": repaired_checksum}, "lint": lint}


async def repair_in_place(
    b2, *, bucket: str, key: str, version: str, size: int, upload_url: str, auth: tuple[str, str],
    auth_headers: dict[str, str] | None = None,
) -> dict:
    """Repair one placed backup where it sits. Inputs: the B2 client, the backup's bucket, key, exact version and
    size, and the Cell bucket URL of that same key with the credentials to write it.

    Effects, in order: the original version is copied inside B2 to ``<key>.bak`` (same bytes); the recovered XML is
    written to ``key`` itself, which becomes its current version (the original version stays in B2's history).
    Output: ``{original, backup, repaired, problems}`` with keys, versions and sizes, and every problem the
    recovering parser got past. Raises RepairCollision when ``<key>.bak`` already holds something else, RepairFailure
    when the file cannot be recovered or B2 does not show what was written. Calling it again for a version that is
    already backed up reuses that backup.
    """
    from botocore.exceptions import ClientError

    backup_key = key + ".bak"

    def backup() -> dict:
        try:
            head = b2.head_object(Bucket=bucket, Key=backup_key)
        except ClientError as exc:
            if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                raise
            b2.copy_object(Bucket=bucket, Key=backup_key, CopySource={"Bucket": bucket, "Key": key, "VersionId": version},
                           MetadataDirective="REPLACE", Metadata={"propria-original-version": version},
                           ContentType="application/xml")
            head = b2.head_object(Bucket=bucket, Key=backup_key)
        if head.get("Metadata", {}).get("propria-original-version") != version or head["ContentLength"] != size:
            raise RepairCollision(f"{backup_key} already exists and is not a copy of this version of the backup")
        return {"key": backup_key, "version": head.get("VersionId"), "size": head["ContentLength"]}

    kept = await run_in_threadpool(backup)
    status, written, problems = await _publish(b2, bucket, key, version, size, upload_url, auth,
                                               _identity(bucket, key, version), auth_headers)
    if status not in (200, 201):
        raise RepairFailure(f"The Cell bucket rejected the repaired XML upload with HTTP {status}")
    current = await run_in_threadpool(lambda: b2.head_object(Bucket=bucket, Key=key))
    if current.get("VersionId") in (None, version) or current["ContentLength"] != written:
        raise RepairFailure("B2 does not show the repaired XML at the backup's name")
    return {"original": {"key": key, "version": version, "size": size}, "backup": kept,
            "repaired": {"key": key, "version": current["VersionId"], "size": written}, "problems": problems}
