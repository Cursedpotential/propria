"""Elasticsearch occurrence projection with authoritative DuckLake version readback."""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import posixpath
import re

from .catalog import HoldingsError, _json, _rows, _scope
from .elastic import MAX_BULK_BYTES, Elasticsearch

_ABSENT = {"deleted", "missing", "unavailable"}
_MAX_BATCH_RECORDS = 1000
_MAX_BATCH_BYTES = 32 * 1024 * 1024
_QUERY_QUOTES = re.compile(r'\\.|(")', re.DOTALL)


def _digest(value):
    return hashlib.sha256(_json(value).encode()).hexdigest()


def build_projection(row, body, coordinates):
    """Build the document for an exact catalog observation, or a deletion marker."""
    if row["availability"] in _ABSENT or not row["locator"]:
        return None
    if body is not None and (not isinstance(body, str) or not isinstance(coordinates, dict) or not coordinates):
        raise ValueError("Extracted text requires source coordinates")
    filename = posixpath.basename(row["locator"])
    document = {
        "occurrence_id": row["occurrence_id"],
        "observation_id": row["observation_id"],
        "projection": _digest([row["observation_id"], body, coordinates]),
        "filename": filename,
        "exact_filename": filename.casefold(),
        "auth_root": _digest([row["provider"], row["account"], row["root"]]),
        "quality": row["quality"] or "",
    }
    extension = re.search(r"\.([a-zA-Z0-9]{1,16})$", filename)
    if extension:
        document["extension"] = extension.group(1).lower()
    if row["native_id"]:
        document["native_id"] = row["native_id"]
    if body is not None:
        document.update(body=body, coordinates=coordinates)
    return document


def project_batch(target, documents):
    """Write bounded, replay-safe updates to an unpublished concrete generation."""
    prepared = {}
    total_bytes = 0
    for row, body, coordinates in documents:
        key = row["occurrence_id"]
        if not isinstance(key, str) or not key or len(key.encode()) > 512:
            raise ValueError("Holdings occurrence IDs must fit the Elasticsearch document ID")
        if key in prepared:
            raise ValueError("A projection batch may update each occurrence once")
        document = build_projection(row, body, coordinates)
        action = "index" if document is not None else "delete"
        encoded = (_json({action: {"_id": key}}) + "\n").encode()
        if document is not None:
            encoded += (_json(document) + "\n").encode()
        total_bytes += len(encoded)
        if (len(prepared) >= _MAX_BATCH_RECORDS or len(encoded) > MAX_BULK_BYTES
                or total_bytes > _MAX_BATCH_BYTES):
            raise ValueError("Holdings projection batch exceeds its record or byte limit")
        prepared[key] = (document, action, encoded)
    if not prepared:
        return 0

    target = target or os.environ.get("HOLDINGS_ELASTICSEARCH_WRITE_INDEX")
    client = Elasticsearch.from_env(writer=True)
    client.ensure_index(target)
    previous = client.previous(target, list(prepared))
    changed = 0
    operations = []
    bulk_bytes = 0
    for key, (document, action, encoded) in prepared.items():
        old = previous.get(key)
        if document is None and old is None:
            continue
        if old is not None and document is not None and (
            old["projection"] == document["projection"]
            or ("body" not in document and old["observation_id"] == document["observation_id"])
        ):
            continue
        if bulk_bytes + len(encoded) > MAX_BULK_BYTES:
            client.bulk(target, operations)
            operations = []
            bulk_bytes = 0
        operations.append((action, key, encoded))
        bulk_bytes += len(encoded)
        changed += 1
    if operations:
        client.bulk(target, operations)
    return changed


def _query(query, mode, fields, roots, quality, excluded):
    extension = re.fullmatch(r"\*\.([a-zA-Z0-9]{1,16})(?:\s+(.+))?", query.strip()) if mode != "body" else None
    text = (extension.group(2) or "") if extension else query
    if sum(match[1] is not None for match in _QUERY_QUOTES.finditer(text)) % 2:
        raise HoldingsError("invalid_query", "Malformed Holdings search expression")
    terms = {"match_all": {}}
    if text:
        terms = {"simple_query_string": {
            "query": text,
            "fields": fields[mode],
            "flags": "AND|OR|NOT|PHRASE|PRECEDENCE|ESCAPE|WHITESPACE",
        }}
    matching = terms
    if mode != "body" and text:
        matching = {"bool": {"minimum_should_match": 1, "should": [
            terms,
            {"term": {"exact_filename": text.casefold()}},
            {"term": {"native_id": text}},
            {"term": {"occurrence_id": text}},
        ]}}
    filters = [{"terms": {"auth_root": [_digest(root) for root in roots]}}]
    if extension:
        filters.append({"term": {"extension": extension.group(1).lower()}})
    clauses = {"must": [matching], "filter": filters}
    if quality == "bad" and excluded:
        filters.append({"terms": {"quality": excluded}})
    elif quality == "good" and excluded:
        clauses["must_not"] = [{"terms": {"quality": excluded}}]
    return {"bool": clauses}, bool(text)


def _cursor_position(cursor, expected):
    if cursor is None:
        return None
    version, _, position = str(cursor).partition(".")
    try:
        if version != expected or not position or len(position) > 2048:
            raise ValueError
        values = json.loads(base64.b64decode(position, altchars=b"-_", validate=True))
        if (not isinstance(values, list) or len(values) != 2 or type(values[0]) not in (int, float)
                or not math.isfinite(values[0]) or not isinstance(values[1], str) or not values[1]):
            raise ValueError
        return values
    except (ValueError, OverflowError):
        raise HoldingsError("stale_cursor", "The search cursor does not match the current query and index") from None


def search(catalog, query, *, roots, mode, quality, limit, cursor, subject=None):
    if not isinstance(query, str) or not query.strip() or len(query) > 4096:
        raise HoldingsError("invalid_query", "A nonempty search term of at most 4096 characters is required")
    if quality not in ("good", "bad", "all") or type(limit) is not int or not 1 <= limit <= 200:
        raise HoldingsError("invalid_query", "Invalid Holdings quality view or page size")
    fields = {"name": ["filename^2"], "body": ["body"], "both": ["filename^2", "body"]}
    if mode not in fields:
        raise HoldingsError("invalid_query", "Invalid Holdings search mode")
    roots = sorted(set(tuple(root) for root in roots))
    allowed, params = _scope(roots)
    if not roots:
        return {"hits": [], "next_cursor": None, "coverage": "partial", "generation": None}
    excluded = sorted(catalog.excluded_qualities)
    client = Elasticsearch.from_env()
    target = client.resolve_alias()
    generation = _digest([client.alias, target])
    request = _digest([generation, subject, query, roots, mode, quality, excluded])
    position = _cursor_position(cursor, request)
    if quality == "bad" and not excluded:
        return {"hits": [], "next_cursor": None, "coverage": "partial", "generation": generation}

    criteria, has_text = _query(query, mode, fields, roots, quality, excluded)
    payload = {
        "query": criteria,
        "size": limit + 1,
        "sort": [{"_score": "desc"}, {"occurrence_id": "asc"}],
        "track_total_hits": False,
        "timeout": "8s",
        "_source": ["occurrence_id", "observation_id", "coordinates"],
    }
    if position is not None:
        payload["search_after"] = position
    if mode != "name" and has_text:
        payload["highlight"] = {
            "fields": {"body": {"fragment_size": 160, "number_of_fragments": 1}},
            "pre_tags": [""], "post_tags": [""], "max_analyzed_offset": 100000,
        }
    result = client.request("POST", f"/{client.alias}/_search?allow_partial_search_results=false", payload, invalid_query=True)
    if result.get("timed_out") or result.get("_shards", {}).get("failed") or "hits" not in result:
        raise HoldingsError("incomplete_index", "Holdings search did not complete")
    matches = result["hits"]["hits"]
    if any(hit.get("_index") != target for hit in matches) or client.resolve_alias() != target:
        raise HoldingsError("stale_cursor", "The published Holdings generation changed")
    rendered = matches[:limit]
    current = catalog.current_sql.format(restriction="WHERE occurrence_id IN (SELECT unnest(?::VARCHAR[]))")
    resolved = {
        (row["occurrence_id"], row["observation_id"]): row
        for row in _rows(catalog.connection.execute(
            f"SELECT * FROM ({current})"
            f" WHERE observation_id IN (SELECT unnest(?::VARCHAR[])) AND {allowed}",
            [
                [hit["_source"]["occurrence_id"] for hit in rendered],
                [hit["_source"]["observation_id"] for hit in rendered],
                *params,
            ],
        ))
    }
    hits = []
    stale = 0
    for hit in rendered:
        document = hit["_source"]
        row = resolved.get((document["occurrence_id"], document["observation_id"]))
        if row is None or row["availability"] in _ABSENT or not row["locator"]:
            stale += 1
            continue
        coordinates = document.get("coordinates")
        fragments = hit.get("highlight", {}).get("body", []) if coordinates else []
        snippet = fragments[0] if fragments else None
        hits.append({
            "match": "body" if mode == "body" or snippet else "name",
            "path": row["locator"],
            "occurrence_id": row["occurrence_id"],
            "content_id": row["content_id"],
            "availability": row["availability"],
            "size": row["size"],
            "source": row["provider"],
            "copy_quality": row["quality"],
            "quality_basis": (row["quality_evidence"] or {}).get("basis"),
            "occurrence_ref": {
                "occurrence_id": row["occurrence_id"],
                "observation_id": row["observation_id"],
                "provider": row["provider"],
                "account": row["account"],
                "root": row["root"],
                "native_id": row["native_id"],
                "version": row["native_version"],
            },
            "scope": "external",
            "engine": "elasticsearch",
            "generation": generation,
            "score": hit["_score"],
            "filename": posixpath.basename(row["locator"]),
            "snippet": snippet,
            "source_coordinates": coordinates,
        })
    next_cursor = None
    if len(matches) > limit:
        encoded = base64.urlsafe_b64encode(_json(rendered[-1]["sort"]).encode()).decode("ascii")
        next_cursor = f"{request}.{encoded}"
    return {
        "hits": hits,
        "next_cursor": next_cursor,
        "generation": generation,
        "coverage": "partial",
        "stale_hits_omitted": stale,
    }
