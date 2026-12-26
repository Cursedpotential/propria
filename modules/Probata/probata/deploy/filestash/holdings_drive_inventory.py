"""Stream strict Drive inventory or search current metadata in a configured Holdings root."""

import argparse
import base64
import hashlib
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from direct_providers import DRIVE_API, DRIVE_FOLDER, DRIVE_FOLDER_ID, DriveRoot, _json
from holdings_access import AccessError
from provider_credentials import credential
from provider_dav_auth import configured_mounts


def inventory(binding, secrets, observed_at, *, limit=None):
    root = DriveRoot(credential(secrets, binding), binding["folder_id"], binding.get("managed_directories", ()))
    counts = Counter()
    pending = [((), root.folder_id)]
    while pending:
        directory, folder_id = pending.pop()
        # Finish this listing before opening another folder to release its metadata pages.
        for item in root._children(folder_id):
            name = item["name"]
            if not name or name in (".", "..") or any(c in name for c in "/\\\0") or len(directory) >= 32:
                counts["unaddressable"] += 1
                continue
            path = (*directory, name)
            if item["mimeType"] == DRIVE_FOLDER:
                pending.append((path, item["id"]))
                counts["folders"] += 1
                continue
            counts["files_seen"] += 1
            revision = item.get("headRevisionId")
            if not revision or not item.get("capabilities", {}).get("canDownload") or item.get("size") is None:
                counts["without_exact_download"] += 1
                continue
            checksum = item.get("sha256Checksum", "")
            if not re.fullmatch(r"[a-f0-9]{64}", checksum):
                counts["without_provider_digest"] += 1
                continue
            counts["pinned"] += 1
            yield {"kind": "file", "provider": binding["provider"], "account": binding["account"],
                   "root": binding["root"], "native_id": item["id"], "native_version": revision,
                   "locator": "/".join(filter(None, (binding["locator_prefix"].rstrip("/"), *path))),
                   "size": int(item["size"]), "media_type": item["mimeType"], "observed_at": observed_at,
                   "digests": [{"algorithm": "sha256", "scope": "full", "source": "drive_file_metadata",
                                "value": checksum, "verified": True}]}
            if limit is not None and counts["pinned"] >= limit:
                yield {"kind": "summary", "complete": False, "counts": dict(counts)}
                return
    yield {"kind": "summary", "complete": True, "counts": dict(counts)}


# Discovery results are deliberately not inventory "file" rows. The strict
# publisher must never accept a candidate as an adopted or byte-verified file.
DISCOVERY_FIELDS = (
    "nextPageToken,incompleteSearch,files(id,name,mimeType,parents,trashed,size,"
    "modifiedTime,headRevisionId,version,sha256Checksum,webViewLink,"
    "capabilities(canDownload),shortcutDetails(targetId,targetMimeType))"
)


def _discovery_query(query, mode):
    """Use Drive's own index; a fullText hit need not be a body-only hit."""
    if not isinstance(query, str) or not query.strip() or len(query) > 4096 or "\0" in query:
        raise ValueError("A nonempty discovery query of at most 4096 characters is required")
    if mode not in ("name", "fulltext", "both"):
        raise ValueError("Invalid discovery mode")
    literal = "'" + query.strip().replace("\\", "\\\\").replace("'", "\\'") + "'"
    clauses = {
        "name": f"name contains {literal}",
        "fulltext": f"fullText contains {literal}",
        "both": f"name contains {literal} or fullText contains {literal}",
    }
    return f"trashed = false and ({clauses[mode]})"


def _discovery_cursor_key(binding, query, mode, page_size):
    scope = [binding[key] for key in ("provider", "account", "root", "folder_id", "locator_prefix")]
    scope.append(sorted(binding.get("managed_directories", ())))
    return hashlib.sha256(json.dumps([scope, query.strip(), mode, page_size], ensure_ascii=False).encode()).hexdigest()


def _decode_discovery_cursor(cursor, key):
    if cursor is None:
        return None
    version, _, encoded = cursor.partition(".")
    try:
        if version != key or not encoded or len(encoded) > 32768:
            raise ValueError
        token = json.loads(base64.b64decode(encoded, altchars=b"-_", validate=True))
        if not isinstance(token, str) or not token or len(token) > 16384:
            raise ValueError
        return token
    except (ValueError, TypeError):
        raise ValueError("Discovery cursor does not match the current scope and query") from None


def _encode_discovery_cursor(token, key):
    if not isinstance(token, str) or not token or len(token) > 16384:
        raise ValueError("Invalid Drive provider page token")
    return key + "." + base64.urlsafe_b64encode(json.dumps(token).encode()).decode()


def discover_page(root, binding, query, observed_at, *, mode="both", page_size=20, cursor=None):
    """Search one authorized Drive root via a bounded metadata-only provider page.

    Drive searches the account; the existing exact native resolver checks each
    returned ID against the configured root before exposing its metadata. Page
    continuations are provider-owned and must also be consumed after empty pages.
    No download, target-following, catalog write, or evidence promotion occurs.
    """
    if binding["provider"] != "gdrive" or root.folder_id != binding["folder_id"]:
        raise ValueError("Discovery requires the configured Google Drive root")
    if type(page_size) is not int or not 1 <= page_size <= 100:
        raise ValueError("Discovery page size must be 1–100")
    expression = _discovery_query(query, mode)
    key = _discovery_cursor_key(binding, query, mode, page_size)
    page_token = _decode_discovery_cursor(cursor, key)
    params = {
        "q": expression,
        "fields": DISCOVERY_FIELDS,
        "pageSize": page_size,
        "corpora": "user",
        "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
    }
    if page_token:
        params["pageToken"] = page_token
    page = _json(f"{DRIVE_API}?{urlencode(params)}", f"Bearer {root._access_token()}")
    records = page.get("files")
    if not isinstance(records, list) or len(records) > page_size:
        raise AccessError("unavailable")
    counts = Counter()
    counts["provider_matches"] = len(records)
    seen = set()
    items = []
    for row in records:
        if not isinstance(row, dict):
            counts["malformed_metadata"] += 1
            continue
        native_id = row.get("id")
        if not isinstance(native_id, str) or not DRIVE_FOLDER_ID.fullmatch(native_id) or row.get("trashed"):
            counts["malformed_metadata"] += 1
            continue
        if native_id in seen:
            counts["duplicate_page_match"] += 1
            continue
        seen.add(native_id)
        try:
            current = root.current(native_id)
        except AccessError as error:
            # Matching files can fall outside the configured root. Never expose
            # names or IDs for these. Undetermined membership is also excluded.
            if error.code == "not_found":
                counts["outside_or_unaddressable"] += 1
            else:
                counts["verification_unavailable"] += 1
            continue
        path = current.get("relative_path")
        version = row.get("headRevisionId") or row.get("version")
        if (current.get("native_id") != native_id or current.get("version") != version
                or current.get("version_source") != (
                    "drive_head_revision" if row.get("headRevisionId") else "drive_file_version"
                ) or not isinstance(path, list) or not path or path[-1] != row.get("name")
                or path[0] in root.managed_directories):
            counts["changed_or_unaddressable"] += 1
            continue

        mime = row.get("mimeType")
        if not isinstance(mime, str):
            counts["malformed_metadata"] += 1
            continue
        shortcut = mime == "application/vnd.google-apps.shortcut"
        checksum = row.get("sha256Checksum")
        if not isinstance(checksum, str) or not re.fullmatch(r"[a-f0-9]{64}", checksum):
            checksum = None
        size = row.get("size")
        if size is not None:
            try:
                size = int(size)
                if size < 0:
                    raise ValueError
            except (TypeError, ValueError):
                counts["malformed_metadata"] += 1
                continue
        link = row.get("webViewLink")
        # This is the provider-returned current-view URL, never a versioned
        # evidence download. We do not invent an open link on absence.
        if isinstance(link, str):
            try:
                url = urlsplit(link)
                if url.scheme != "https" or not url.netloc or url.username or url.password:
                    link = None
            except ValueError:
                link = None
        else:
            link = None
        details = row.get("shortcutDetails") if shortcut else None
        reference = {field: details[field] for field in ("targetId", "targetMimeType")
                     if isinstance(details, dict) and isinstance(details.get(field), str)}
        item = {
            "kind": "discovery_candidate",
            "provider": binding["provider"], "account": binding["account"], "root": binding["root"],
            "native_id": native_id, "native_version": current["version"],
            "version_source": current["version_source"], "media_type": mime,
            "locator": "/".join(filter(None, (binding["locator_prefix"].rstrip("/"), *path))),
            "size": size, "modified_at": row.get("modifiedTime"), "observed_at": observed_at,
            "native_view_url": link, "provider_sha256": checksum,
            "can_download": current.get("can_download") is True,
            "source_status": "discovery_only",
            "shortcut_reference": reference or None,
        }
        items.append(item)
        counts["candidates"] += 1
        if shortcut:
            counts["shortcut_references"] += 1
        if checksum is None:
            counts["without_provider_digest"] += 1
        if current["version_source"] == "drive_file_version":
            counts["metadata_versions"] += 1
    token = page.get("nextPageToken")
    if token is not None and token == page_token:
        raise AccessError("unavailable")
    next_cursor = _encode_discovery_cursor(token, key) if token else None
    incomplete = page.get("incompleteSearch", False)
    verification_gaps = any(counts[name] for name in (
        "malformed_metadata", "verification_unavailable", "changed_or_unaddressable",
    ))
    return {
        "items": items,
        "summary": {
            "kind": "discovery_summary", "coverage": "native_provider_query_only",
            "provider": binding["provider"], "account": binding["account"], "root": binding["root"],
            "mode": mode, "counts": dict(counts), "next_cursor": next_cursor,
            "query_exhausted": next_cursor is None and not incomplete and not verification_gaps,
            "provider_incomplete_search": bool(incomplete), "verification_gaps": verification_gaps,
            "catalog_complete": False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("location", help="Configured Holdings location label")
    parser.add_argument("--limit", type=int, help="Stop after this many pinned files for a bounded inventory")
    parser.add_argument("--discover", metavar="QUERY", help="Search current provider metadata without publishing")
    parser.add_argument("--mode", choices=("name", "fulltext", "both"), default="both")
    parser.add_argument("--page-size", type=int, default=20, help="Provider discovery page size, 1–100")
    parser.add_argument("--cursor", help="Resume the same discovery query with its returned opaque cursor")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("limit must be positive")
    if args.discover is not None and args.limit is not None:
        parser.error("--discover is separate from strict --limit inventory")
    if args.discover is None and args.cursor is not None:
        parser.error("--cursor requires --discover")
    config = json.loads(Path(os.environ["HOLDINGS_PROVIDER_CONFIG"]).read_bytes())
    bindings = [root for label, root in configured_mounts(config) if label == args.location and root["provider"] == "gdrive"]
    if len(bindings) != 1:
        parser.error("select one configured Google Drive location")
    secrets = Path(os.environ["HOLDINGS_PROVIDER_SECRET_DIR"])
    observed_at = datetime.now(timezone.utc).isoformat()
    if args.discover is not None:
        binding = bindings[0]
        try:
            root = DriveRoot(credential(secrets, binding), binding["folder_id"], binding.get("managed_directories", ()))
            result = discover_page(root, binding, args.discover, observed_at, mode=args.mode,
                                   page_size=args.page_size, cursor=args.cursor)
        except AccessError as error:
            print(json.dumps({"kind": "discovery_summary", "coverage": "unavailable",
                              "provider": binding["provider"], "account": binding["account"],
                              "root": binding["root"], "error": error.code,
                              "query_exhausted": False, "catalog_complete": False}), flush=True)
            raise SystemExit(1) from None
        except ValueError as error:
            parser.error(str(error))
        for event in [*result["items"], result["summary"]]:
            print(json.dumps(event, ensure_ascii=False), flush=True)
        return
    for event in inventory(bindings[0], secrets, observed_at, limit=args.limit):
        print(json.dumps(event, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
