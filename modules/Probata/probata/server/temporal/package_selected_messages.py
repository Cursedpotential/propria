"""Copy and normalize one owner-selected SBV conversation in Analysis."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote, unquote, urlsplit, urlunsplit
from xml.parsers import expat

import httpx
from temporalio.exceptions import ApplicationError

CONVERSATION_KEY_RULE = "07-B0 fn::sbr_conversation_key"
SMS_PARSERS = {
    "sbv_streaming:smsbackuprestore_sms_xml": {"1.5.0", "1.6.0"},
    "sbv_streaming:smsbackuprestore_xml": {"1.5.0"},
}
SMS_FIELDS = frozenset(
    "protocol address date date_sent type subject body toa sc_toa service_center read status locked "
    "sub_id readable_date contact_name s_chat".split()
)
MMS_FIELDS = frozenset(
    "address date date_sent msg_box m_type read status locked sub_id ct_t text_only m_size m_id "
    "tr_id restricted readable_date contact_name".split()
)
ABSENT_ADDRESS = {"", "null", "insert-address-token"}
READ_PAGE = 100
WRITE_PAGE_BYTES = 900 * 1024  # 07 C-W: under 1 MiB per transaction including bindings.
MAX_XML_FALLBACK_BYTES = 64 << 20  # SBV's existing bound for one materialized raw record.


def _refuse(message: str) -> ApplicationError:
    return ApplicationError(message, type="SelectedMessagesRefused", non_retryable=True)


def _require(condition: Any, message: str) -> None:
    if not condition:
        raise _refuse(message)


def _secret(variable: str, limit: int) -> str:
    path = Path(os.environ.get(variable, ""))
    _require(path.is_absolute(), f"Set {variable} to the existing mounted credential file")
    with path.open("rb") as handle:
        raw = handle.read(limit + 1)
    _require(0 < len(raw) <= limit, f"{variable} is empty or exceeds its credential budget")
    value = raw.decode().strip()
    _require(value, f"{variable} has no credential")
    return value


@asynccontextmanager
async def open_analysis() -> AsyncIterator[Any]:
    """Open the existing fixed analysis/main database with its dedicated worker login."""
    from surrealdb import AsyncSurreal

    endpoint = urlsplit(os.environ.get("PACKAGE_ANALYSIS_SURREAL_URL", "").strip())
    _require(
        endpoint.scheme in {"http", "https", "ws", "wss"} and endpoint.hostname
        and not (endpoint.username or endpoint.password or endpoint.query or endpoint.fragment),
        "Set PACKAGE_ANALYSIS_SURREAL_URL to the existing Analysis SurrealDB origin",
    )
    scheme = {"http": "ws", "https": "wss"}.get(endpoint.scheme, endpoint.scheme)
    level = os.environ.get("PACKAGE_ANALYSIS_SURREAL_AUTH_LEVEL", "database").strip()
    _require(level in {"root", "namespace", "database"}, "Invalid Analysis authentication level")
    auth = {
        "username": _secret("PACKAGE_ANALYSIS_SURREAL_USER_FILE", 512),
        "password": _secret("PACKAGE_ANALYSIS_SURREAL_PASSWORD_FILE", 4096),
    }
    if level in {"namespace", "database"}:
        auth["namespace"] = "analysis"
    if level == "database":
        auth["database"] = "main"
    async with AsyncSurreal(urlunsplit((scheme, endpoint.netloc, "/rpc", "", ""))) as db:
        await db.signin(auth)
        await db.use("analysis", "main")
        yield db


async def analysis_query(db: Any, sql: str, variables: dict[str, Any] | None = None) -> list[Any]:
    """Check every Analysis statement, including errors returned by a rolled-back transaction."""
    from server.temporal.surreal_cbor import compact_datetimes

    response = await db.query_raw(sql, compact_datetimes(variables or {}))
    if not isinstance(response, dict) or response.get("error") or not isinstance(response.get("result"), list):
        raise RuntimeError(f"Analysis returned an invalid query result: {str(response)[:300]}")
    results = response["result"]
    errors = "\n".join(str(statement.get("result", "")) for statement in results if statement.get("status") != "OK")
    if errors:
        for conflict in (
            "selection_changed", "source_conflict", "raw_conflict", "occurrence_conflict", "thread_conflict",
            "message_source_missing", "message_sender_missing", "message_link_conflict",
        ):
            if conflict in errors:
                raise _refuse(f"Selected SBV publication stopped ({conflict})")
        # Surreal may include case fields in validation errors.
        raise RuntimeError("Analysis rejected a selected-message statement")
    return [statement.get("result") for statement in results]


def _json(value: Any) -> bytes:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _digest(value: Any) -> str:
    return hashlib.sha256(_json(value)).hexdigest()


def _reference(value: Any, name: str) -> str:
    _require(
        isinstance(value, str) and value.strip() and len(value) <= 512 and not re.search(r"[\x00\r\n]", value),
        f"Stored selection needs exact {name}",
    )
    return value


@dataclass(frozen=True)
class Selection:
    decision_id: Any
    thread_id: Any
    device: Any
    subject: str
    matter: str
    package: str
    occurrence: str
    version: str
    generation: str
    generation_key: str
    b2_version: str
    conversation: str
    own_lines: tuple[str, ...]

    @property
    def params(self) -> dict[str, str]:
        return {
            "unit_id": self.package,
            "occurrence_id": self.occurrence,
            "version_id": self.version,
            "generation_id": self.generation,
        }

    @property
    def headers(self) -> dict[str, str]:
        return {"X-Propria-Subject": self.subject, "X-Propria-Matter-Id": self.matter}


_SELECTION = """
SELECT id, target, target_field, verdict, surface, decided_by, anchor, decided_value,
       record::tb(target) AS target_table, record::id(target) AS target_key
FROM review_decision WHERE request_key = $request_key LIMIT 2;
"""


async def _selection(db: Any, request_key: str) -> Selection:
    rows = (await analysis_query(db, _SELECTION, {"request_key": request_key}))[0]
    _require(isinstance(rows, list) and len(rows) == 1, "Exact stored SBV selection is unavailable")
    row = rows[0]
    _require(
        (row.get("target_field"), row.get("verdict"), row.get("surface"), row.get("decided_by"), row.get("target_table"))
        == ("selection", "select", "sbv_preview", "matt", "thread"),
        "Stored review decision did not select an SBV conversation",
    )
    target = row.get("target_key")
    anchor = row.get("anchor") or {}
    value = (row.get("decided_value") or {}).get("v") or {}
    conversation = _reference(anchor.get("conversation"), "conversation")
    _require(
        isinstance(target, list) and len(target) == 3 and target[1:] == ["sms", conversation]
        and getattr(target[0], "table_name", None) == "device"
        and value.get("conversation_key_rule") == CONVERSATION_KEY_RULE
        and value.get("conversation_key") == conversation,
        "Stored SBV selection has a different device, thread, or conversation-key rule",
    )
    matter = _reference(value.get("matter_id"), "matter_id")
    occurrence = _reference(value.get("occurrence_id"), "occurrence_id")
    version = _reference(value.get("version_id"), "version_id")
    generation = _reference(anchor.get("generation"), "generation")
    generation_key = _digest([matter, occurrence, version, generation])
    _require(generation_key == anchor.get("generation_key"), "Stored generation key differs from its Intake coordinates")
    own = value.get("own_lines")
    _require(isinstance(own, list) and own and all(isinstance(line, str) and line for line in own),
             "Stored selection needs the backup’s normalized device-side numbers")
    binding = Selection(
        row["id"], row["target"], target[0], _reference(value.get("subject"), "subject"), matter,
        _reference(anchor.get("package_id"), "package_id"), occurrence, version, generation,
        generation_key, _reference(anchor.get("b2_version_id"), "b2_version_id"), conversation, tuple(own),
    )
    result = await analysis_query(db, _CHECK_SELECTION + "RETURN true;", _decision_params(binding))
    _require(result[-1] is True, "Could not verify the current Analysis selection")
    return binding


_CHECK_SELECTION = """
LET $decision = SELECT * FROM ONLY $decision_id;
LET $latest = (SELECT VALUE id FROM review_decision WHERE target = $thread AND target_field = 'selection'
               AND anchor.package_id = $package AND anchor.generation_key = $generation_key
               AND anchor.b2_version_id = $b2_version
               ORDER BY decided_at DESC LIMIT 1)[0];
LET $device_row = SELECT id, line, line.normalized_value AS line_value FROM ONLY $device;
IF $latest != $decision_id OR $decision.target != $thread OR $decision.decided_by != 'matt'
   OR $decision.verdict != 'select' OR $decision.surface != 'sbv_preview'
   OR $device_row = NONE OR $device_row.line_value NOTINSIDE $own_lines {
  THROW 'selection_changed';
};
"""


def _decision_params(selection: Selection) -> dict[str, Any]:
    return {
        "decision_id": selection.decision_id, "thread": selection.thread_id,
        "device": selection.device, "own_lines": list(selection.own_lines),
        "package": selection.package, "generation_key": selection.generation_key,
        "b2_version": selection.b2_version,
    }


def _check_response(response: httpx.Response, label: str) -> None:
    if response.status_code >= 500 or response.status_code == 429:
        raise RuntimeError(f"{label} unavailable (HTTP {response.status_code})")
    _require(response.status_code == 200, f"{label} denied or unavailable (HTTP {response.status_code})")


def _platform_url() -> str:
    origin = os.environ.get("PLATFORM_API_URL", "").strip().rstrip("/")
    parsed = urlsplit(origin)
    _require(
        parsed.scheme in {"http", "https"} and parsed.hostname
        and not (parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment),
        "Set PLATFORM_API_URL to the existing private Platform origin",
    )
    return origin


async def _pages(client: httpx.AsyncClient, selection: Selection) -> AsyncIterator[dict[str, Any]]:
    cursor = -1
    while True:
        response = await client.get(
            "/context/reader/records", headers=selection.headers,
            params=selection.params | {"after_ordinal": cursor, "limit": READ_PAGE},
        )
        _check_response(response, "Pinned Intake generation")
        envelope = response.json()
        source = envelope.get("source") or {}
        generation = envelope.get("generation") or {}
        _require(
            source.get("matter_id") == selection.matter and source.get("unit_id") == selection.package
            and source.get("occurrence_id") == selection.occurrence and source.get("version_id") == selection.version
            and source.get("provider_version_id") == selection.b2_version and source.get("source_kind") == "human_messaging"
            and generation.get("generation_id") == selection.generation
            and generation.get("parser_version") in SMS_PARSERS.get(generation.get("parser_id"), ()),
            "Pinned Intake generation does not match the selected native SBV SMS/MMS source",
        )
        items = envelope.get("items")
        _require(isinstance(items, list), "Pinned Intake generation page lacks native items")
        for item in items:
            ordinal = item.get("ordinal")
            _require(type(ordinal) is int and ordinal == max(0, cursor) + 1,
                     "Pinned SBV generation has missing or out-of-order occurrences")
            cursor = ordinal
        yield envelope
        after = envelope.get("next_after_ordinal")
        if after is None:
            break
        _require(bool(items) and after == cursor, "Pinned SBV generation returned an invalid page cursor")


def _file_location(uri: Any) -> tuple[str, str]:
    _require(isinstance(uri, str), "Expected a retained B2 locator")
    location = urlsplit(uri)
    _require(
        location.scheme == "b2" and location.netloc and location.path[1:]
        and not (location.username or location.password or location.query or location.fragment),
        "Expected a retained B2 locator",
    )
    return location.netloc, unquote(location.path[1:])


async def _adopted_file(client: httpx.AsyncClient, selection: Selection, source: dict, generation: dict) -> dict:
    response = await client.get(f"/v1/studio/packages/{quote(selection.package, safe='')}/processing-input")
    _check_response(response, "Adopted Studio source metadata")
    content = response.json()
    _require(
        content.get("contract") == "container-studio.processing-input/v1"
        and content.get("package_id") == selection.package,
        "Studio processing input differs from the selected package",
    )
    source_ref = source.get("source_ref")
    members = [
        member for member in content.get("members") or []
        if member.get("source_ref") == source_ref and member.get("b2_version") == selection.b2_version
    ]
    _require(len(members) == 1, "Selected Intake original is not uniquely pinned in its adopted Studio package")
    member = members[0]
    pinned_metadata = source.get("metadata") or {}
    size = member.get("byte_length")
    _require(
        type(size) is int and size > 0 and pinned_metadata.get("byte_length", pinned_metadata.get("bytes")) == size,
        "Adopted source size differs from the pinned Intake version",
    )
    bucket, key = _file_location(source_ref)
    receipt = member.get("location_receipt") or {}
    membership = member.get("membership_source") or {}
    indexed = receipt.get("indexed_source") or membership.get("catalog") or {}
    _require(isinstance(indexed, dict), "No initial file hash is recorded by the source catalog")
    # Unity may retain SHA-1 and an extra SHA-256 for the same bytes. Its SHA-1 is the catalog identity.
    sha1 = indexed.get("sha1")
    algorithm, digest = ("sha1", sha1) if sha1 else ("sha256", indexed.get("sha256"))
    _require(
        isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{40}" if algorithm == "sha1" else r"[0-9a-f]{64}", digest),
        "The adopted original has no valid catalog initial hash",
    )
    if receipt:
        _require(receipt.get(algorithm) == digest, "Catalog digest differs from the adopted copy's verified digest")
    return {
        "digest": digest,
        "fields": {
            "initial_hash_algo": algorithm, "container_id": content.get("container_id"),
            "package_id": selection.package, "catalog_key": indexed.get("file_id"),
            "b2_bucket": bucket, "b2_key": key, "b2_version_id": selection.b2_version,
            "file_name": PurePosixPath(_reference(member.get("path"), "original member path")).name,
            "format": generation["parser_id"].split(":", 1)[1], "size_bytes": size,
            "platform": "sms",
        },
    }


def _simple_lower(value: str) -> str:
    # SBV uses Go's Unicode simple case conversion, including dotted capital I.
    return "".join("i" if char == "\u0130" else char.lower() for char in value)


def _party(address: str) -> str:
    value = _simple_lower(address.strip())
    if "@" in value:
        return value
    digits = re.sub(r"[^0-9]", "", value)
    if not digits:
        return value
    if len(digits) == 10:
        return "+1" + digits
    if (len(digits) == 11 and digits.startswith("1")) or value.startswith("+"):
        return "+" + digits
    return digits


def _conversation_key(address: str, addrs: list[str], own: tuple[str, ...]) -> str:
    """Mirror the SBV preview's 07-B0 conversation-key rule."""
    address = address.strip()
    if _simple_lower(address).endswith("rcs.google.com"):
        return _simple_lower(address)
    parties = address.split("~") if address not in ABSENT_ADDRESS else addrs
    return "~".join(sorted({_party(item) for item in parties if item not in ABSENT_ADDRESS} - set(own))) or "self"


def _attributes(value: dict) -> dict[str, str]:
    _require("Attributes" in value, "Selected SBV record lacks complete native XML attributes")
    attributes = {} if value["Attributes"] is None else value["Attributes"]
    _require(isinstance(attributes, dict) and all(isinstance(attr, str) for attr in attributes.values()),
             "Selected SBV record contains a non-verbatim native attribute")
    return dict(attributes)


def _root(metadata: dict) -> dict[str, Any]:
    backup = metadata.get("BackupRoot") or {}
    _require(backup.get("Element") == "smses" and not backup.get("Error"), "Selected SBV backup has no readable SMS root")
    result: dict[str, Any] = {"xml_root_element": "smses", "xml_root": _attributes(backup)}
    if comment := backup.get("HeaderComment"):
        result["xml_prolog"] = {"comment": comment}
    return result


def _raw_sha(record: dict) -> str:
    inline, locator = record.get("Raw"), record.get("RawLocator")
    _require(bool(inline) != bool(locator), "Selected SBV record needs one exact raw representation")
    if inline:
        try:
            return hashlib.sha256(base64.b64decode(inline, validate=True)).hexdigest()
        except (TypeError, ValueError, binascii.Error):
            raise _refuse("Selected SBV inline raw bytes are malformed") from None
    digest = locator.get("ContentHash")
    if locator.get("StorageClass") == "b2_original_xml_range":
        start, end = locator.get("ByteStart"), locator.get("ByteEnd")
        _require(type(start) is int and type(end) is int and 0 <= start < end
                 and isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest),
                 "Selected MMS raw range has no exact record SHA-256")
        return digest
    _require(
        locator.get("StorageClass") == "surrealfs_chunked" and isinstance(locator.get("URI"), str)
        and re.fullmatch(r"surrealfs\+chunks:///home/[^/]+/intake_attachments/[a-f0-9]{64}/manifest\.json", locator["URI"])
        and isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest),
        "Selected SBV record has no exact raw artifact SHA-256",
    )
    return digest


def _expects_payload(attributes: dict[str, str]) -> bool:
    mime = attributes.get("ct", "").strip().lower()
    return mime not in {"", "null", "application/smil"} and not mime.startswith("text/")


async def _retained_part_payloads(
    client: httpx.AsyncClient, selection: Selection, ordinal: int, sha: str,
    parts: list[dict[str, str]],
) -> list[tuple[int, str, int]]:
    """Resolve ambiguous data-bearing part positions from one scoped, exact retained MMS artifact."""
    parser = expat.ParserCreate()
    digest = hashlib.sha256()
    size = 0
    stack: list[str] = []
    part_count = 0
    payloads: list[tuple[int, str, int]] = []

    def start(name: str, attributes: dict[str, str]) -> None:
        nonlocal part_count
        stack.append(name)
        _require(stack[0] == "mms", "Retained record is not the selected MMS element")
        if stack != ["mms", "parts", "part"]:
            return
        index = part_count
        part_count += 1
        encoded = attributes.get("data")
        if encoded is not None:
            attributes["data"] = ""
        _require(index < len(parts) and attributes == parts[index],
                 "Retained MMS part fields differ from the selected attribute capture")
        if encoded is None:
            return
        raw = base64.b64decode(re.sub(r"[ \t\r\n]", "", encoded), validate=True)
        if raw or not _expects_payload(attributes):
            payloads.append((index, hashlib.sha256(raw).hexdigest(), len(raw)))

    def refuse_doctype(*_args: Any) -> None:
        raise _refuse("Retained MMS must contain a single element with no document type")

    parser.StartElementHandler = start
    parser.EndElementHandler = lambda _name: stack.pop()
    parser.StartDoctypeDeclHandler = refuse_doctype
    try:
        async with client.stream(
            "GET", f"/context/reader/records/{ordinal}/original", params=selection.params, headers=selection.headers,
        ) as response:
            if response.status_code != 206:
                _check_response(response, "Exact retained MMS artifact")
            async for data in response.aiter_bytes():
                size += len(data)
                _require(size <= MAX_XML_FALLBACK_BYTES, "Ambiguous MMS exceeds the retained-record association budget")
                digest.update(data)
                parser.Parse(data, False)
        parser.Parse(b"", True)
    except (expat.ExpatError, binascii.Error, ValueError):
        raise _refuse("Could not associate MMS parts on the exact retained record") from None
    _require(digest.hexdigest() == sha and part_count == len(parts),
             "Retained MMS artifact does not match the selected record")
    return payloads


async def _attachment_rows(
    client: httpx.AsyncClient, selection: Selection, item: dict, record: dict,
    parts: list[dict[str, str]], sha: str, original: dict,
) -> tuple[list[str | None], list[dict]]:
    attachments = record.get("Attachments") or []
    _require(not record.get("AttachmentFailures") and record.get("CapturedAttachments") == len(attachments),
             "Selected MMS has incomplete decoded attachments")
    indices = [index for index, attributes in enumerate(parts) if "data" in attributes]
    _require(all(parts[index]["data"] == "" for index in indices), "Selected MMS contains an unexpected inline payload")
    # The Go parser walks parts in source order but skips missing media payloads. If every data
    # attribute became an artifact then order alone is exact. Otherwise verify against the retained XML.
    if attachments and len(indices) != len(attachments):
        payloads = await _retained_part_payloads(client, selection, item["ordinal"], sha, parts)
        _require(len(payloads) == len(attachments), "Retained MMS attachment count differs from Intake")
        for (_, digest, size), attachment in zip(payloads, attachments, strict=True):
            _require((digest, size) == (attachment.get("DigestSHA256"), attachment.get("ByteCount")),
                     "Retained MMS payload cannot be joined to its Intake artifact")
        indices = [index for index, _, _ in payloads]

    recorded_paths = {
        entry.get("attachment_ordinal"): entry.get("relative_path")
        for entry in (item["native"].get("sbv_attachment_relative_paths") or [])
    }
    fields = original["fields"]
    links: list[str | None] = [None] * len(parts)
    rows: list[dict] = []
    for native_ordinal, attachment in enumerate(attachments):
        part_index = indices[native_ordinal]
        part = parts[part_index]
        locator = attachment.get("Locator") or {}
        digest, size = attachment.get("DigestSHA256"), attachment.get("ByteCount")
        relative, version = locator.get("RelativePath"), locator.get("VersionID")
        _require(isinstance(relative, str) and re.fullmatch(r"attachments/[^/]+", relative)
                 and relative.rsplit("/", 1)[1] not in {".", ".."}, "Selected MMS attachment path is invalid")
        bucket = fields["b2_bucket"]
        key = str(PurePosixPath(fields["b2_key"]).parent / relative)
        _require(
            attachment.get("AttachmentOrdinal") == native_ordinal
            and attachment.get("ParentSourcePos") == item["native_id"]
            and isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest)
            and digest == locator.get("ContentHash") and type(size) is int and size >= 0
            and locator.get("StorageClass") == "b2_beside_source" and locator.get("URI") == f"b2://{bucket}/{key}"
            and relative == recorded_paths.get(native_ordinal) and version and version != "null"
            and attachment.get("MIME") == part.get("ct", ""),
            "Selected MMS attachment does not have its exact part, digest, and beside-source locator",
        )
        _require("file" not in part and "relative_path" not in part,
                 "Native MMS part attributes conflict with attachment link fields")
        links[part_index] = digest
        part["relative_path"] = relative
        rows.append({"digest": digest, "fields": {
            "initial_hash_algo": "sha256", "container_id": fields["container_id"],
            "package_id": selection.package, "b2_bucket": bucket, "b2_key": key,
            "b2_version_id": version, "file_name": PurePosixPath(relative).name,
            "format": "mms_part", "mime": attachment.get("MIME"), "size_bytes": size,
            "platform": "sms", "parent_relation": "mms_part",
        }})
    return links, rows


async def _raw_row(
    client: httpx.AsyncClient, selection: Selection, item: dict, record: dict, original: dict,
) -> tuple[dict, list[dict]]:
    position = item.get("native_id")
    ordinal = item["ordinal"]
    _require(
        record.get("Kind") == "message" and record.get("Status") == "parsed"
        and position == record.get("SourcePos") == f"element:{ordinal}"
        and (item.get("locator") or {}).get("source_pos") == position,
        "Selected SBV record does not have an exact parsed native occurrence",
    )
    sha = _raw_sha(record)
    metadata = record["Metadata"]
    is_mms = "Parts" in metadata and "Addrs" in metadata
    raw_locator = record.get("RawLocator") or {}
    if raw_locator.get("StorageClass") == "b2_original_xml_range":
        fields = original["fields"]
        _require(is_mms and _file_location(raw_locator.get("URI")) == (fields["b2_bucket"], fields["b2_key"])
                 and raw_locator.get("VersionID") == fields["b2_version_id"]
                 and raw_locator["ByteEnd"] <= fields["size_bytes"],
                 "Selected MMS raw range differs from its registered original")
    kind = "mms" if is_mms else "sms"
    named = MMS_FIELDS if is_mms else SMS_FIELDS
    attributes = _attributes(metadata)
    document: dict[str, Any] = {key: value for key, value in attributes.items() if key in named}
    document["extra"] = {key: value for key, value in attributes.items() if key not in named}
    links: list[str | None] = []
    files: list[dict] = []
    if is_mms:
        parts = [_attributes(part) for part in metadata.get("Parts") or []]
        document["parts"] = parts
        document["addrs"] = [_attributes(addr) for addr in metadata.get("Addrs") or []]
        links, files = await _attachment_rows(client, selection, item, record, parts, sha, original)
    document["conversation_key"] = selection.conversation
    return {"table": "sms_backup_" + kind, "kind": kind, "sha": sha, "document": document, "part_files": links,
            "occurrence": {"source_pos": position, "context_ordinal": ordinal,
                           "context_record_id": "context_record:" + _digest(["record", selection.generation_key, ordinal])}}, files


_WRITE_PAGE = "BEGIN TRANSACTION;\n" + _CHECK_SELECTION + """
LET $source_id = type::record('source_file', $source.digest);
LET $stored_source = SELECT * FROM ONLY $source_id;
IF $stored_source = NONE {
  CREATE $source_id CONTENT object::extend($source.fields, {device: $device}) RETURN NONE;
} ELSE IF $stored_source.initial_hash_algo != $source.fields.initial_hash_algo
          OR $stored_source.size_bytes != $source.fields.size_bytes {
  THROW 'source_conflict';
};
FOR $attachment IN $attachments {
  LET $file_id = type::record('source_file', $attachment.digest);
  LET $old_file = SELECT * FROM ONLY $file_id;
  IF $old_file = NONE {
    CREATE $file_id CONTENT object::extend($attachment.fields, {parent_file: $source_id}) RETURN NONE;
  } ELSE IF $old_file.initial_hash_algo != 'sha256' OR $old_file.size_bytes != $attachment.fields.size_bytes {
    THROW 'source_conflict';
  };
};
FOR $row IN $rows {
  LET $raw_id = type::record($row.table, [$device, $row.sha]);
  LET $old = SELECT * FROM ONLY $raw_id;
  LET $group = {
    file: $source_id, package_id: $package, generation: $generation,
    generation_key: $generation_key, b2_version_id: $b2_version,
    positions: [$row.occurrence.source_pos], occurrences: [$row.occurrence]
  };
  IF $old = NONE {
    LET $native = IF $row.table = 'sms_backup_mms' {
      object::extend($row.document, {parts: array::map($row.document.parts, |$part, $i| {
        LET $hash = $row.part_files[$i];
        RETURN IF $hash != NONE AND $hash != NULL {
          object::extend($part, {file: type::record('source_file', $hash)})
        } ELSE { $part };
      })})
    } ELSE { $row.document };
    LET $box = IF $row.kind = 'mms' { $native.msg_box } ELSE { $native.type };
    LET $body = IF $row.kind = 'mms' {
      array::join(($native.parts ?? []).filter(|$part| $part.ct = 'text/plain').map(|$part| $part.text ?? ''), '\\n')
    } ELSE { $native.body ?? '' };
    -- The body/time match key is for comparison. Publication uses the exact native hash.
    LET $match_key = [$row.kind, $native.address ?? '', fn::sbr_direction($box), $native.date ?? '', crypto::sha256($body)];
    CREATE $raw_id CONTENT object::extend($native, {
      device: $device, record_sha256: $row.sha, package_id: $package,
      generation: $generation, kept_in: [$group], multiplicity: 1, match_key: $match_key
    }) RETURN NONE;
  } ELSE {
    IF $old.record_sha256 != $row.sha OR $old.conversation_key != $row.document.conversation_key {
      THROW 'raw_conflict';
    };
    LET $matching = $old.kept_in.filter(|$kept|
      $kept.file = $source_id AND $kept.package_id = $package AND $kept.generation = $generation
      AND $kept.generation_key = $generation_key AND $kept.b2_version_id = $b2_version);
    IF array::len($matching) > 1 { THROW 'occurrence_conflict'; };
    LET $existing = $matching[0];
    LET $prior = ($existing.occurrences ?? []).filter(|$item|
      $item.context_record_id = $row.occurrence.context_record_id OR $item.source_pos = $row.occurrence.source_pos);
    IF array::len($prior) > 0 AND $prior != [$row.occurrence] { THROW 'occurrence_conflict'; };
    IF array::len($prior) = 0 {
      LET $rest = $old.kept_in.filter(|$kept| $kept NOTINSIDE $matching);
      LET $merged = object::extend($group, {
        positions: array::union($existing.positions ?? [], [$row.occurrence.source_pos]),
        occurrences: array::union($existing.occurrences ?? [], [$row.occurrence])
      });
      UPDATE $raw_id SET kept_in = array::append($rest, $merged),
        multiplicity = math::max([multiplicity, array::len($merged.positions)]) RETURN NONE;
    };
  };
};
COMMIT TRANSACTION;
"""


async def _write_page(db: Any, selection: Selection, source: dict, rows: list[dict], attachments: dict) -> None:
    await analysis_query(db, _WRITE_PAGE, _decision_params(selection) | {
        "source": source, "rows": rows, "attachments": list(attachments.values()),
        "generation": selection.generation,
    })


_COMPLETE_THREAD = (
    "BEGIN TRANSACTION;\n" + _CHECK_SELECTION + """
LET $existing = SELECT * FROM ONLY $thread;
IF $existing = NONE {
  CREATE $thread CONTENT {device: $device, platform: 'sms', conversation_key: $conversation,
    is_group: $is_group, participants_raw: $participants, selected: true, selection: $decision_id} RETURN NONE;
} ELSE {
  IF $existing.device != $device OR $existing.platform != 'sms' OR $existing.conversation_key != $conversation {
    THROW 'thread_conflict';
  };
  LET $prior_decision = SELECT decided_at FROM ONLY $existing.selection;
  IF $prior_decision = NONE OR $prior_decision.decided_at < $decision.decided_at
     OR ($existing.selection = $decision_id AND !$existing.selected) {
    UPDATE $thread SET selected = true, selection = $decision_id,
      participants_raw = array::union(participants_raw, $participants) RETURN NONE;
  };
};
"""
    + Path(__file__).with_name("selected_sms_projection.surql").read_text(encoding="utf-8")
    + "\nCOMMIT TRANSACTION;"
)


async def publish_selected_messages(*, request_key: str, projection_run: str | None = None) -> dict[str, Any]:
    """Publish native rows and their Analysis projection for one stored selection."""
    async with (
        open_analysis() as db,
        httpx.AsyncClient(base_url=_platform_url(), timeout=httpx.Timeout(60, connect=10)) as client,
    ):
        selection = await _selection(db, _reference(request_key, "request_key"))
        source: dict = {}
        source_uri: str | None = None
        root: dict | None = None
        last_ordinal = 0
        counts = {"sms_backup_sms": 0, "sms_backup_mms": 0}
        pending: list[dict] = []
        attachments: dict[str, dict] = {}
        bytes_pending = 0
        participants: dict[str, None] = {}
        async for page in _pages(client, selection):
            if source_uri is None:
                source = await _adopted_file(client, selection, page["source"], page["generation"])
                source_uri = page["source"]["source_ref"]
            _require(page["source"]["source_ref"] == source_uri, "Pinned Intake original changed during publication")
            for item in page["items"]:
                last_ordinal = item["ordinal"]
                if item.get("kind") != "message":
                    continue
                record = (item.get("native") or {}).get("sbv_record") or {}
                metadata = record.get("Metadata") or {}
                address = metadata.get("Address", "")
                addrs = [entry.get("Address", "") for entry in metadata.get("Addrs") or []]
                _require(isinstance(address, str) and all(isinstance(addr, str) for addr in addrs),
                         "Intake contains an invalid native conversation address")
                if _conversation_key(address, addrs, selection.own_lines) != selection.conversation:
                    continue
                backup = _root(metadata)
                if root is None:
                    root = backup
                    source["fields"].update(backup)
                _require(backup == root, "Selected records disagree on their original XML root")
                row, files = await _raw_row(client, selection, item, record, source)
                row_bytes = len(_json(row)) + sum(len(_json(file)) for file in files)
                _require(row_bytes <= WRITE_PAGE_BYTES, "A selected SBV record exceeds the Analysis page budget")
                if pending and bytes_pending + row_bytes > WRITE_PAGE_BYTES:
                    await _write_page(db, selection, source, pending, attachments)
                    pending, attachments, bytes_pending = [], {}, 0
                bytes_pending += row_bytes
                pending.append(row)
                for file in files:
                    attachments.setdefault(file["digest"], file)
                counts[row["table"]] += 1
                for participant in [*address.split("~"), *addrs]:
                    if participant not in ABSENT_ADDRESS:
                        participants[participant] = None
        _require(root is not None, "The stored selection matches no native SBV messages")
        declared_count = root["xml_root"].get("count", "")
        _require(declared_count.isascii() and declared_count.isdigit() and int(declared_count) == last_ordinal,
                 "Pinned SBV generation count differs from the original XML declaration")
        await _write_page(db, selection, source, pending, attachments)
        results = await analysis_query(db, _COMPLETE_THREAD, _decision_params(selection) | {
            "conversation": selection.conversation, "participants": list(participants),
            "is_group": "~" in selection.conversation, "generation": selection.generation,
            "source_digest": source["digest"], "projection_run": projection_run,
            "expected_occurrences": sum(counts.values()),
        })
        projection = next((item for item in results if isinstance(item, dict) and "normalized_messages" in item), None)
        if projection is None:
            raise RuntimeError("Analysis did not return the selected message projection receipt")
        projection["named_messages"] = await _refresh_names(db, selection)
        from server.temporal.package_selected_timezone import apply_time_zone

        projection["time_zone"] = await apply_time_zone(db, selection, source["digest"])
        return {"status": "published", "request_key": request_key, "generation_key": selection.generation_key,
                "sms_occurrences": counts["sms_backup_sms"], "mms_occurrences": counts["sms_backup_mms"],
                **projection}


NAME_REFRESH_BATCH = 500  # fn::refresh_names runs ~15 ms a message; 500 stays well inside the SDK's 30 s reply budget


async def _refresh_names(db: Any, selection: Selection) -> int:
    """Fill sender/recipient person and name on the thread's normalized messages (DDL 10), in short batches.

    Kept out of the thread transaction: resolving every message there took 76 s against the SDK's 30 s reply budget.
    Re-running is safe; the fields are refreshed, never appended.
    """
    ids = (await analysis_query(db, "SELECT VALUE id FROM message WHERE thread = $thread;",
                                {"thread": _decision_params(selection)["thread"]}))[0] or []
    for start in range(0, len(ids), NAME_REFRESH_BATCH):
        await analysis_query(db, "RETURN fn::refresh_names($ids);", {"ids": ids[start:start + NAME_REFRESH_BATCH]})
    return len(ids)


async def package_selected_messages_activity(argument: dict) -> dict[str, Any]:
    """Capped step entry carrying the stored decision and publication workflow locator."""
    projection_run = argument.get("projection_run")
    return await publish_selected_messages(
        request_key=_reference(argument.get("request_key"), "request_key"),
        projection_run=_reference(projection_run, "projection_run") if projection_run is not None else None,
    )
