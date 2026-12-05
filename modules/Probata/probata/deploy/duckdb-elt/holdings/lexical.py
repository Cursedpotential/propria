"""Persistent Tantivy occurrence projection with DuckLake version readback."""

from __future__ import annotations

import hashlib
import json
import posixpath
import re

import tantivy

from .catalog import CURRENT, HoldingsError, _json, _rows, _scope

_ABSENT = {"deleted", "missing", "unavailable"}


def _digest(value):
    return hashlib.sha256(_json(value).encode()).hexdigest()


def _open(path, *, create=False):
    if create and not (path / "meta.json").exists():
        builder = tantivy.SchemaBuilder()
        builder.add_text_field("filename")
        builder.add_text_field("body", stored=True)
        for field in ("occurrence_id", "observation_id", "projection", "coordinates"):
            builder.add_text_field(field, stored=True, tokenizer_name="raw")
        for field in ("exact_filename", "native_id", "auth_root", "quality"):
            builder.add_text_field(field, tokenizer_name="raw")
        path.mkdir(parents=True, exist_ok=True)
        return tantivy.Index(builder.build(), path=str(path))
    if not (path / "meta.json").is_file():
        raise HoldingsError("incomplete_index", "Holdings lexical index has not been published")
    return tantivy.Index.open(str(path))


def project_batch(path, documents):
    """Commit a bounded set of exact-version extraction results in one Tantivy transaction."""
    index = _open(path, create=True)
    writer = index.writer(heap_size=32_000_000, num_threads=1)
    try:
        index.reload()
        reader = index.searcher()
        changed = 0
        processed = set()
        for row, body, coordinates in documents:
            occurrence_id = row["occurrence_id"]
            if occurrence_id in processed:
                raise ValueError("A projection batch may update each occurrence once")
            processed.add(occurrence_id)
            result = reader.search(
                tantivy.Query.term_query(index.schema, "occurrence_id", occurrence_id, "basic"),
                limit=1,
            )
            previous = reader.doc(result.hits[0][1]) if result.hits else None
            remove = row["availability"] in _ABSENT or not row["locator"]
            if remove:
                if previous is not None:
                    writer.delete_documents_by_term("occurrence_id", occurrence_id)
                    changed += 1
                continue
            if body is not None and (not isinstance(body, str) or not isinstance(coordinates, dict) or not coordinates):
                raise ValueError("Extracted text requires source coordinates")
            projection = _digest([row["observation_id"], body, coordinates])
            if previous is not None and (
                previous.get_first("projection") == projection
                or (body is None and previous.get_first("observation_id") == row["observation_id"])
            ):
                continue
            filename = posixpath.basename(row["locator"])
            doc = tantivy.Document()
            doc.add_text("occurrence_id", occurrence_id)
            doc.add_text("observation_id", row["observation_id"])
            doc.add_text("projection", projection)
            doc.add_text("filename", filename)
            doc.add_text("exact_filename", filename.casefold())
            if row["native_id"]:
                doc.add_text("native_id", row["native_id"])
            doc.add_text("auth_root", _digest([row["provider"], row["account"], row["root"]]))
            doc.add_text("quality", row["quality"] or "")
            if body is not None:
                doc.add_text("body", body)
                doc.add_text("coordinates", _json(coordinates))
            writer.delete_documents_by_term("occurrence_id", occurrence_id)
            writer.add_document(doc)
            changed += 1
        if changed:
            writer.commit()
    except Exception:
        writer.rollback()
        raise
    finally:
        writer.wait_merging_threads()
    return changed


def search(catalog, query, *, roots, mode, quality, limit, cursor):
    if not isinstance(query, str) or not query.strip():
        raise HoldingsError("invalid_query", "A search term is required")
    if quality not in ("good", "bad", "all") or type(limit) is not int or not 1 <= limit <= 200:
        raise HoldingsError("invalid_query", "Invalid Holdings quality view or page size")
    fields = {"name": ["filename"], "body": ["body"], "both": ["filename", "body"]}
    if mode not in fields:
        raise HoldingsError("invalid_query", "Invalid Holdings search mode")
    roots = sorted(set(tuple(root) for root in roots))
    allowed, params = _scope(roots)
    if not roots:
        return {"hits": [], "next_cursor": None, "coverage": "partial", "generation": None}
    path = catalog.index_path
    index = _open(path)
    index.reload()
    metadata = json.loads((path / "meta.json").read_text(encoding="utf-8"))
    generation = _digest([metadata["opstamp"], metadata["segments"]])
    request = _digest([generation, query, roots, mode, quality, sorted(catalog.excluded_qualities)])
    offset = 0
    if cursor is not None:
        version, _, position = str(cursor).partition(".")
        if version != request or not position.isascii() or not position.isdecimal() or len(position) > 9:
            raise HoldingsError("stale_cursor", "The search cursor does not match the current query and index")
        offset = int(position)
    reader = index.searcher()
    schema = index.schema
    extension = re.fullmatch(r"\*\.([a-zA-Z0-9]{1,16})(?:\s+(.+))?", query.strip()) if mode != "body" else None
    text = (extension.group(2) or "") if extension else query
    try:
        terms = index.parse_query(text, fields[mode], {"filename": 2.0}) if text else tantivy.Query.all_query()
    except ValueError:
        raise HoldingsError("invalid_query", "Malformed Holdings search expression") from None
    q = tantivy.Query
    occur = tantivy.Occur
    matching = terms
    if mode != "body" and text:
        matching = q.boolean_query([
            (occur.Should, terms),
            (occur.Should, q.term_query(schema, "exact_filename", text.casefold(), "basic")),
            (occur.Should, q.term_query(schema, "native_id", text, "basic")),
            (occur.Should, q.term_query(schema, "occurrence_id", text, "basic")),
        ])
    clauses = [
        (occur.Must, matching),
        (occur.Must, q.term_set_query(schema, "auth_root", [_digest(root) for root in roots])),
    ]
    if extension:
        suffix = extension.group(1).lower()
        clauses.append((occur.Must, q.regex_query(schema, "exact_filename", rf".*\.{suffix}")))
    if quality != "all" and catalog.excluded_qualities:
        types = q.term_set_query(schema, "quality", sorted(catalog.excluded_qualities))
        clauses.append((occur.Must if quality == "bad" else occur.MustNot, types))
    elif quality == "bad":
        return {"hits": [], "next_cursor": None, "coverage": "partial", "generation": generation}
    result = reader.search(q.boolean_query(clauses), limit=limit, offset=offset)
    rendered = [(score, reader.doc(address)) for score, address in result.hits]
    current = CURRENT.format(restriction="WHERE occurrence_id IN (SELECT unnest(?::VARCHAR[]))")
    resolved = {
        row["observation_id"]: row
        for row in _rows(catalog.connection.execute(
            f"SELECT * FROM ({current})"
            f" WHERE observation_id IN (SELECT unnest(?::VARCHAR[])) AND {allowed}",
            [
                [doc.get_first("occurrence_id") for _, doc in rendered],
                [doc.get_first("observation_id") for _, doc in rendered],
                *params,
            ],
        ))
    }
    snippets = tantivy.SnippetGenerator.create(reader, terms, schema, "body")
    hits = []
    stale = 0
    for score, doc in rendered:
        row = resolved.get(doc.get_first("observation_id"))
        if row is None:
            stale += 1
            continue
        coordinates = doc.get_first("coordinates")
        snippet = snippets.snippet_from_doc(doc).fragment() if coordinates and mode != "name" else ""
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
            "engine": "tantivy",
            "generation": generation,
            "score": score,
            "filename": posixpath.basename(row["locator"]),
            "snippet": snippet or None,
            "source_coordinates": json.loads(coordinates) if coordinates else None,
        })
    next_offset = offset + len(rendered)
    return {
        "hits": hits,
        "next_cursor": f"{request}.{next_offset}" if result.count > next_offset else None,
        "generation": generation,
        "coverage": "partial",
        "stale_hits_omitted": stale,
    }
