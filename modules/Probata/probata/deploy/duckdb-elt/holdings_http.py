"""Workbench transport for a scope-filtered Holdings search backend."""

import hmac
import json
import logging
import posixpath
import re
from pathlib import Path
from socket import timeout as SocketTimeout


WORKBENCH_PREFIX = "/v1/holdings/"
WORKBENCH_OPERATIONS = frozenset({"search", "browse", "read", "resolve", "metadata"})
GATEWAY_OPERATIONS = WORKBENCH_OPERATIONS | {"metadata", "copies", "history", "duplicates", "plan_migration"}
GATEWAY_PREFIX = "/v1/holdings/gateway/"
MAX_REQUEST_BYTES = 64 * 1024
LOG = logging.getLogger(__name__)
ERROR_STATUS = {"unavailable": 503, "incomplete_index": 503, "not_found": 404, "stale_version": 409,
                "stale_cursor": 409, "invalid_query": 422, "invalid_package": 422, "conflict": 409,
                "forbidden": 403, "invalid_range": 416, "unsupported_capability": 501,
                "ambiguous_identity": 409}


class SearchError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _reply(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _read_request(handler):
    length = int(handler.headers.get("Content-Length", "0"))
    if not 0 < length <= MAX_REQUEST_BYTES:
        raise ValueError("invalid request length")
    body = json.loads(handler.rfile.read(length))
    if not isinstance(body, dict):
        raise ValueError("invalid request body")
    return body


def _search_request(body):
    if "query" not in body or not body.keys() <= {"query", "mode", "limit", "quality", "cursor"}:
        raise ValueError("invalid search fields")
    query, mode, limit, quality, cursor = (
        body["query"], body.get("mode", "both"), body.get("limit", 20), body.get("quality", "good"), body.get("cursor")
    )
    if (
        not isinstance(query, str) or not query.strip() or len(query) > 4096
        or mode not in ("name", "body", "both")
        or type(limit) is not int or not 1 <= limit <= 100
        or quality not in ("good", "bad", "all")
        or (cursor is not None and (not isinstance(cursor, str) or not 1 <= len(cursor) <= 8192))
    ):
        raise ValueError("invalid search values")
    return {"query": query, "mode": mode, "limit": limit, "quality": quality, "cursor": cursor}


def _catalog_request(operation, body):
    if operation == "search":
        return _search_request(body)
    if operation == "resolve":
        if (
            set(body) != {"occurrence_id", "observation_id", "intent", "application"}
            or any(not isinstance(body[key], str) or not 1 <= len(body[key]) <= 1024
                   for key in ("occurrence_id", "observation_id"))
            or body["intent"] not in ("manage_current", "read_recorded")
            or body["application"] not in ("spacedrive", "filestash")
        ):
            raise ValueError("invalid resolver request")
        return body
    if operation == "browse":
        if not {"provider", "account", "root"} <= body.keys() <= {"provider", "account", "root", "directory"}:
            raise ValueError("invalid browse fields")
        directory = body.get("directory", [])
        if not isinstance(directory, list) or len(directory) > 32 or any(
            not isinstance(part, str) or not 1 <= len(part) <= 1024 for part in directory
        ) or any(not isinstance(body[key], str) or not 1 <= len(body[key]) <= 1024 for key in ("provider", "account", "root")):
            raise ValueError("invalid browse scope")
        return {**body, "directory": directory}
    if operation == "read":
        if (
            set(body) != {"occurrence_id", "observation_id", "offset", "length"}
            or any(not isinstance(body[key], str) or not 1 <= len(body[key]) <= 1024
                   for key in ("occurrence_id", "observation_id"))
            or type(body["offset"]) is not int or not 0 <= body["offset"] < 2**64
            or type(body["length"]) is not int or not 1 <= body["length"] <= 65536
        ):
            raise ValueError("invalid range request")
        return body
    if operation == "plan_migration":
        if set(body) != {"source", "destination"} or any(
            not isinstance(ref, dict) or set(ref) != {"occurrence_id", "observation_id"}
            or any(not isinstance(value, str) or not 1 <= len(value) <= 1024 for value in ref.values())
            for ref in body.values()
        ):
            raise ValueError("invalid package anchor")
        return body
    permitted = {"occurrence_id", "observation_id"} if operation == "metadata" else {"occurrence_id"}
    if "occurrence_id" not in body or not body.keys() <= permitted or any(
        not isinstance(value, str) or not 1 <= len(value) <= 1024 for value in body.values()
    ):
        raise ValueError("invalid occurrence reference")
    return body


def _root_grants(grants_file, subject):
    grants = json.loads(Path(grants_file).read_text(encoding="utf-8"))
    if not isinstance(grants, dict):
        raise ValueError("invalid Holdings access configuration")
    roots = grants.get(subject, [])
    if not isinstance(roots, list) or any(
        not isinstance(root, list) or len(root) != 3
        or any(not isinstance(part, str) or not part for part in root)
        for root in roots
    ):
        raise ValueError("invalid Holdings root grant")
    return frozenset(tuple(root) for root in roots)


def _occurrence_reference(row):
    reference = {key: row[key] for key in (
        "occurrence_id", "observation_id", "provider", "account", "root", "native_id",
    )}
    reference["version"] = row["native_version"]
    return reference


def _binding_scope(item):
    if not isinstance(item, dict) or any(
        not isinstance(item.get(key), str) or not item[key]
        for key in ("provider", "account", "root")
    ):
        raise ValueError("invalid binding scope")
    return tuple(item[key] for key in ("provider", "account", "root"))


def _path_parts(value):
    if not isinstance(value, str) or "\\" in value or "\0" in value:
        raise ValueError("invalid native path")
    if value == "":
        return []
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ValueError("invalid native path")
    return parts


def _navigation_candidate(row, application, bindings_file, *, basis="latest_catalog"):
    """Map a scoped locator through explicit bindings, without contacting a provider."""
    if basis == "latest_catalog" and row["availability"] in ("deleted", "missing", "unavailable"):
        return None, "occurrence_unavailable"
    if not bindings_file:
        return None, "missing_binding_config"
    try:
        config = json.loads(Path(bindings_file).read_text(encoding="utf-8"))
        if not isinstance(config, dict) or not config.keys() <= {"broker_config_path", "spacedrive"}:
            raise ValueError("invalid resolver binding config")
        broker_path = config.get("broker_config_path")
        if not isinstance(broker_path, str) or not Path(broker_path).is_absolute():
            raise ValueError("invalid provider binding path")
        broker = json.loads(Path(broker_path).read_text(encoding="utf-8"))
        if not isinstance(broker, dict) or not isinstance(broker.get("roots"), list):
            raise ValueError("invalid provider root config")
        scope = _binding_scope(row)
        roots = [item for item in broker["roots"] if _binding_scope(item) == scope]
        if not roots:
            return None, "missing_root_binding"
        if len(roots) != 1:
            return None, "ambiguous_root_binding"
        prefix, locator = roots[0].get("locator_prefix"), row.get("locator")
        if not isinstance(prefix, str):
            raise ValueError("invalid locator prefix")
        if not isinstance(locator, str) or not locator:
            return None, "missing_locator"
        root_locator = prefix.rstrip("/")
        if not prefix:
            relative_locator = locator
        elif locator == root_locator:
            relative_locator = ""
        elif locator.startswith(root_locator + "/"):
            relative_locator = locator[len(root_locator) + 1:]
        else:
            return None, "locator_outside_root"
        try:
            relative_parts = _path_parts(relative_locator)
        except ValueError:
            return None, "invalid_locator"
        relative_path = "/".join(relative_parts)
        if application == "filestash":
            unified = broker.get("unified")
            if not isinstance(unified, dict) or not isinstance(unified.get("mounts"), list):
                return None, "missing_filestash_mount"
            mounts = unified["mounts"]
            selected = [item for item in mounts if _binding_scope(item) == scope]
            if not selected:
                return None, "missing_filestash_mount"
            if len(selected) != 1:
                return None, "ambiguous_filestash_mount"
            label = selected[0].get("label")
            if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}", label):
                raise ValueError("invalid Filestash mount label")
            if sum(item.get("label") == label for item in mounts) != 1:
                return None, "ambiguous_filestash_mount"
            candidate = {"application": application, "basis": basis,
                         "mount_label": label, "relative_path": relative_path}
            if basis == "recorded_observation":
                profile = selected[0].get("read_profile")
                if profile is None:
                    return None, "missing_filestash_read_profile"
                if not isinstance(profile, str) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", profile):
                    raise ValueError("invalid Filestash read profile")
                candidate["read_profile"] = profile
            return candidate, None
        bindings = config.get("spacedrive", [])
        if not isinstance(bindings, list):
            raise ValueError("invalid Spacedrive bindings")
        selected = [item for item in bindings if _binding_scope(item) == scope]
        if not selected:
            return None, "missing_spacedrive_binding"
        if len(selected) != 1:
            return None, "ambiguous_spacedrive_binding"
        binding = selected[0]
        if set(binding) != {"provider", "account", "root", "service", "identifier", "path_prefix"}:
            raise ValueError("invalid Spacedrive binding fields")
        service, identifier, path_prefix = (binding[key] for key in ("service", "identifier", "path_prefix"))
        if (service != {"b2": "s3", "gdrive": "gdrive"}.get(row["provider"])
                or not isinstance(service, str)
                or not isinstance(identifier, str) or not 1 <= len(identifier) <= 1024
                or not isinstance(path_prefix, str)):
            raise ValueError("invalid Spacedrive volume binding")
        prefix_parts = _path_parts(path_prefix[:-1] if path_prefix.endswith("/") else path_prefix)
        native_path = "/".join([*prefix_parts, *relative_parts])
        cloud = {"service": service, "identifier": identifier, "path": native_path}
        parent = {**cloud, "path": posixpath.dirname(native_path)}
        return {"application": application, "basis": basis,
                "sd_path": {"Cloud": cloud}, "parent_sd_path": {"Cloud": parent}}, None
    except (OSError, UnicodeError):
        return None, "binding_config_unavailable"
    except (ValueError, TypeError, KeyError):
        return None, "invalid_binding_config"


def recorded_filestash_binding(row, bindings_file):
    """Resolve the same registered mount for an authorized, exact source observation."""
    candidate, reason = _navigation_candidate(
        row, "filestash", bindings_file, basis="recorded_observation",
    )
    if candidate is None:
        return {"reason": reason}
    return {"profile": candidate["read_profile"], "key": candidate["relative_path"]}


def resolve_occurrence(catalog, *, roots, occurrence_id, observation_id, intent, application,
                       bindings_file="", current_lookup=None):
    """Keep recorded catalog metadata separate from a current provider identity check.

    Top-level provider_verified means the latest catalog identity, version and locator
    all matched. A same-ID provider change may supply current navigation without
    replacing the catalog reference, locator, availability or observation timestamp.
    """
    selected = catalog.metadata(occurrence_id, roots=roots, observation_id=observation_id)
    recorded = intent == "read_recorded"
    resolved = selected if recorded else catalog.metadata(occurrence_id, roots=roots)
    response = {
        "intent": intent, "application": application,
        "requested_ref": _occurrence_reference(selected),
        "resolved_ref": _occurrence_reference(resolved),
        "locator": resolved["locator"], "availability": resolved["availability"],
        "observed_at": resolved["observed_at"],
        "resolution_basis": "recorded_observation" if recorded else "latest_catalog",
        "provider_verified": False, "navigation_candidate": None, "read_ref": None,
        "unavailable_reason": None, "current": None,
    }
    if recorded:
        # This is an exact reference, not a claim that a provider can still serve its bytes.
        response["read_ref"] = {key: selected[key] for key in ("occurrence_id", "observation_id")}
    elif current_lookup is None:
        response["navigation_candidate"], response["unavailable_reason"] = _navigation_candidate(
            resolved, application, bindings_file,
        )
    else:
        try:
            current = current_lookup(resolved, roots=roots)
        except SearchError as error:
            response["unavailable_reason"] = error.code
            return response
        expected = {"native_id": resolved["native_id"], "version": resolved["native_version"],
                    "locator": resolved["locator"]}
        changed = [key for key in expected if current[key] != expected[key]]
        response["current"] = {**current, "provider_verified": True,
                               "catalog_current": not changed, "changed_fields": changed}
        response["provider_verified"] = not changed
        if "native_id" in changed:
            response["unavailable_reason"] = "native_identity_changed"
        else:
            navigation_row = {**resolved, "locator": current["locator"],
                              "native_version": current["version"]}
            response["navigation_candidate"], response["unavailable_reason"] = _navigation_candidate(
                navigation_row, application, bindings_file, basis="provider_current",
            )
    return response


def serve_holdings(handler, *, operation, token_file, grants_file, lookup, gateway_subject=None):
    """Verify service identity before resolving grants and calling the catalog."""
    if not token_file or not grants_file:
        _reply(handler, 503, {"code": "unavailable"})
        return
    try:
        token = Path(token_file).read_text(encoding="utf-8").strip()
        if len(token) < 32:
            raise ValueError("invalid Holdings service credential")
    except (OSError, ValueError):
        _reply(handler, 503, {"code": "unavailable"})
        return
    provided = handler.headers.get("Authorization", "")
    if not hmac.compare_digest(provided.encode("utf-8"), f"Bearer {token}".encode("utf-8")):
        _reply(handler, 401, {"code": "auth_required"})
        return
    try:
        handler.connection.settimeout(15)
        body = _read_request(handler)
        subject = body.pop("subject", None) if gateway_subject is None else gateway_subject
        if not isinstance(subject, str) or not 1 <= len(subject) <= 512:
            raise ValueError("invalid subject")
        request = _catalog_request(operation, body)
    except SocketTimeout:
        handler.close_connection = True
        _reply(handler, 408, {"code": "request_timeout"})
        return
    except (OSError, ValueError):
        _reply(handler, 422, {"code": "invalid_query"})
        return
    try:
        roots = _root_grants(grants_file, subject)
    except (OSError, ValueError):
        _reply(handler, 503, {"code": "unavailable"})
        return
    if not roots:
        _reply(handler, 403, {"code": "forbidden"})
        return
    try:
        if operation == "search":
            request["authorized_subject"] = subject
        result = lookup(operation, authorized_roots=roots, **request)
    except SearchError as error:
        code = error.code if error.code in ERROR_STATUS else "unavailable"
        _reply(handler, ERROR_STATUS[code], {"code": code})
        return
    except Exception as error:
        LOG.warning("Holdings backend failed (%s)", type(error).__name__)
        _reply(handler, 503, {"code": "unavailable"})
        return
    _reply(handler, 200, result)
