"""The serial NDJSON worker for the People Discovery working store."""

import asyncio
import json
import os
import re
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote, urlsplit

from surrealdb import RecordID, Surreal
from code_mode import discover, execute


NAMESPACE = DATABASE = "people_discovery"
TABLES = ("people_source", "people_page", "people_note")
WORKSPACE_FORMAT = "people-discovery-workspace/1"
PLACED_WORKSPACE_FORMAT = "people-discovery-workspace/2"
EXTRACTION_TABLES = ("people_extraction", "people_table", "people_row", "people_mention", "people_occurrence")
REVIEW_TABLE = "people_mention_review"
RELATION_TABLES = {"people_cites": ("people_mention", "people_page"),
                   "people_associates": ("people_occurrence", "people_occurrence")}
HEX = re.compile(r"[0-9a-f]{64}")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode("utf-8")).hexdigest()


def object_with(value, fields):
    if not isinstance(value, dict) or value.keys() != set(fields.split()):
        raise ValueError(f"Expected fields: {fields}")
    return value


def required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty text")
    return value


def integer(value, minimum, label):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}")
    return value


def hash_value(value):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise ValueError("Expected a lowercase SHA-256 value")
    return value


def array(value, label):
    if not isinstance(value, list):
        raise ValueError(f"{label} must be an array")
    return value


def verified_placement(source, placement):
    required = {"cell_id", "package_id", "member_id", "version"}
    optional = {"receipt_id", "membership_revision", "provider", "locator"}
    if not isinstance(placement, dict) or not required <= placement.keys() <= required | optional:
        raise ValueError("Placed source requires a Cell, Package, member and version")
    for key, value in placement.items():
        if key == "membership_revision":
            integer(value, 1, key)
        else:
            required_text(value, key)
    pin = urlsplit(source["path"])
    parts = [unquote(part) for part in pin.path.removeprefix("/").split("/")]
    if (pin.scheme != "studio" or pin.query or pin.fragment or len(parts) != 4 or not parts[3]
            or [pin.netloc, *parts[:3]] != [placement[k] for k in ("cell_id", "package_id", "member_id", "version")]):
        raise ValueError("Studio source does not match the verified member/version")
    return placement


def source_locator(locator, source_pages, span_required=False):
    if not isinstance(locator, dict) or "source_locator" not in locator:
        raise ValueError("Extraction requires a native source locator")
    ordinal = integer(locator.get("ordinal"), 0, "locator ordinal")
    page = source_pages.get(ordinal)
    if page is None:
        raise ValueError("Extraction locator refers to a missing source page")
    if locator["source_locator"] != page["locator"]:
        raise ValueError("Extraction locator disagrees with the source page")
    if span_required or "span" in locator:
        span = object_with(locator.get("span"), "start end")
        start, end = integer(span["start"], 0, "span start"), integer(span["end"], 0, "span end")
        if not 0 <= start <= end <= len(page["text"]):
            raise ValueError("Extraction span falls outside the retained source page")
    return ordinal


def extraction_row(table, data, extraction, order):
    return dict(id=RecordID(table, data["id"]), data=data, sequence=order,
                content_hash=digest(data), package_key=extraction["placement"]["package_id"],
                extraction_key=extraction["id"], source_key=extraction["source_id"])


def association_groups(extraction, mention, source_pages, order):
    association = mention["evidence"].get("association")
    if association is None:
        return [], None
    targets = {
        "residence": "address", "ownership": "address", "phone": "phone",
        "alias": "alias", "family": "person_name", "associate": "person_name",
    }
    if not isinstance(association, dict) or association.get("kind") not in targets:
        raise ValueError("Invalid placed association kind")
    if association.get("assertion") not in {"inferred", "explicit"} or association.get("timing") not in {"current", "previous", "unknown"}:
        raise ValueError("Placed association requires a basis and timing")
    expected_kind = targets[association["kind"]]
    person = association.get("person")
    target = association.get("target", association.get("address"))
    occurrences = []
    for endpoint, kind in ((person, "person_name"), (target, expected_kind)):
        if not isinstance(endpoint, dict) or endpoint.get("kind", kind) != kind:
            raise ValueError("Placed association requires exact typed endpoints")
        value = required_text(endpoint.get("value"), "association value")
        locator = endpoint.get("locator")
        ordinal = source_locator(locator, source_pages, span_required=True)
        key = digest([extraction["id"], kind, value, locator])
        occurrences.append(dict(id=key, kind=kind, label=value, locator=locator,
                                source_id=extraction["source_id"], source_ordinal=ordinal))
    # Relate exact occurrences within this extraction. Identical names on different source spans are distinct.
    person, target = occurrences
    edge_id = digest([mention["id"], person["id"], target["id"]])
    evidence = mention["evidence"]
    relationship = {"role": evidence.get("role", "unspecified")} | association
    relationship.update(id=edge_id, mention_id=mention["id"], locator=evidence["locator"])
    relationship.update({"from": person["id"], "to": target["id"]})
    if type(evidence.get("last_seen_year")) is int:
        relationship["last_seen_year"] = evidence["last_seen_year"]
        if evidence["last_seen_year"] < 2015:
            relationship["priority"] = "historical"
    edge = extraction_row("people_associates", relationship, extraction, order)
    edge.update({"in": RecordID("people_occurrence", person["id"]), "out": RecordID("people_occurrence", target["id"])})
    return occurrences, edge


def compile_extraction(source, pages, placement, extractor, output):
    placement = verified_placement(source, placement)
    required_text(extractor, "extractor version")
    object_with(output, "records unresolved tables")
    source_pages = {page["ordinal"]: page for page in pages}
    uid = digest([source["id"], placement, extractor])
    extraction = dict(id=uid, placement=placement, extractor=extractor, source_id=source["id"],
                      source_sha256=source["sha256"], status="extracted", output_hash=digest(output))
    groups = {table: [] for table in (*EXTRACTION_TABLES, *RELATION_TABLES)}
    groups["people_extraction"].append(extraction_row("people_extraction", extraction, extraction, 0))
    for idx, table_data in enumerate(array(output["tables"], "extracted tables")):
        object_with(table_data, "label columns locator rows")
        required_text(table_data["label"], "table label")
        columns = array(table_data["columns"], "table columns")
        if any(not isinstance(name, str) for name in columns):
            raise ValueError("Table columns must be positional source labels")
        source_locator(table_data["locator"], source_pages)
        table_id = digest([uid, idx])
        rows = array(table_data["rows"], "table rows")
        table_doc = {key: value for key, value in table_data.items() if key != "rows"}
        table_doc.update(id=table_id, extraction_id=uid, row_count=len(rows))
        groups["people_table"].append(extraction_row("people_table", table_doc, extraction, idx))
        for n, row_data in enumerate(rows):
            if not isinstance(row_data, dict) or not {"raw", "values", "locator"} <= row_data.keys():
                raise ValueError("Extracted row requires raw values, typed values and a locator")
            values, raw = array(row_data["values"], "typed values"), array(row_data["raw"], "raw values")
            if (len(raw) != len(values) or any(value is not None and not isinstance(value, str) for value in raw)
                    or any(value is not None and type(value) not in (str, int, float, bool) for value in values)):
                raise ValueError("Extracted table rows must retain aligned raw and typed values")
            source_locator(row_data["locator"], source_pages)
            doc = row_data | {"id": digest([table_id, n]), "table_id": table_id, "extraction_id": uid}
            groups["people_row"].append(extraction_row("people_row", doc, extraction, len(groups["people_row"])))
    seen_occurrences = set()
    for name in ("records", "unresolved"):
        for idx, item in enumerate(array(output[name], name)):
            if not isinstance(item, dict):
                raise ValueError("Mention must be a source-backed object")
            required_text(item.get("kind"), "mention kind")
            if not isinstance(item.get("value"), str):
                raise ValueError("Mention requires a literal source value")
            ordinal = source_locator(item.get("locator"), source_pages, span_required=True)
            span = item["locator"]["span"]
            if item.get("source_text", item["value"]) != source_pages[ordinal]["text"][span["start"]:span["end"]]:
                raise ValueError("Mention excerpt differs from its retained source span")
            if item.get("source_id", source["id"]) != source["id"] or item.get("source_sha256", source["sha256"]) != source["sha256"]:
                raise ValueError("Mention refers to a different source revision")
            mention_id = digest([uid, name, idx])
            mention = dict(id=mention_id, extraction_id=uid, status="unresolved" if name == "unresolved" else "unreviewed",
                           source_id=source["id"], source_ordinal=ordinal, evidence=item)
            order = len(groups["people_mention"])
            groups["people_mention"].append(extraction_row("people_mention", mention, extraction, order))
            page_id = digest([source["id"], ordinal])
            citation = dict(id=digest([mention_id, page_id]), mention_id=mention_id, page_id=page_id,
                            source_id=source["id"], ordinal=ordinal, locator=item["locator"])
            edge = extraction_row("people_cites", citation, extraction, order)
            edge.update({"in": RecordID("people_mention", mention_id), "out": RecordID("people_page", page_id)})
            groups["people_cites"].append(edge)
            if name == "records":
                occurrences, relation = association_groups(extraction, mention, source_pages, order)
                for occurrence in occurrences:
                    if occurrence["id"] not in seen_occurrences:
                        groups["people_occurrence"].append(extraction_row("people_occurrence", occurrence, extraction, order))
                        seen_occurrences.add(occurrence["id"])
                if relation is not None:
                    groups["people_associates"].append(relation)
    return extraction, groups


def mention_review_record(extraction, mention, actor, decision, revision, created_at, rationale):
    required_text(actor, "review actor")
    if decision not in {"relevant", "irrelevant", "defer"}:
        raise ValueError("Choose relevant, irrelevant or defer")
    if rationale is not None:
        required_text(rationale, "review rationale")
    integer(revision, 1, "review revision")
    if datetime.fromisoformat(required_text(created_at, "review time")).utcoffset() is None:
        raise ValueError("Review timestamp requires a timezone")
    doc = dict(id=digest([mention, revision]), mention_id=mention, extraction_id=extraction["id"], actor=actor,
               decision=decision, revision=revision, created_at=created_at, rationale=rationale)
    return extraction_row(REVIEW_TABLE, doc, extraction, revision)


def source_record(path, sha256, size, loader, page_count, metadata=None):
    required_text(path, "path")
    hash_value(sha256)
    integer(size, 0, "size")
    required_text(loader, "loader")
    integer(page_count, 1, "page_count")
    record = dict(id=digest([path, sha256]), path=path, sha256=sha256, size=size,
                  loader=loader, page_count=page_count)
    if metadata is not None:
        if loader in {"png", "jpeg"}:
            object_with(metadata, "width height")
            for key in ("width", "height"):
                integer(metadata[key], 1, key)
        elif loader == "csv":
            object_with(metadata, "headers")
            headers = metadata["headers"]
            if not isinstance(headers, list) or any(not isinstance(header, str) for header in headers):
                raise ValueError("CSV headers must be strings")
        else:
            raise ValueError("Source format does not accept metadata")
        record["metadata"] = metadata
    return record


def page_record(id, ordinal, text, locator):
    hash_value(id)
    integer(ordinal, 0, "ordinal")
    if not isinstance(text, str):
        raise ValueError("page text must be a string")
    if not isinstance(locator, (dict, str)) or not locator:
        raise ValueError("page locator must be a nonempty object or string")
    return dict(id=id, ordinal=ordinal, text=text, locator=locator)


def row(table, document):
    id = document["id"]
    if table == "people_page":
        id = digest([id, document["ordinal"]])
    if table == "people_note":
        id = digest([id, document["ordinal"], document["revision"]])
    return dict(id=RecordID(table, id), body=canonical(document),
                source_key=document["id"])


def snapshot(sources, pages, notes):
    return dict(format=WORKSPACE_FORMAT, sources=sorted(sources, key=lambda s: s["id"]),
                pages=sorted(pages, key=lambda p: (p["id"], p["ordinal"])),
                notes=sorted(notes, key=lambda n: (n["id"], n["ordinal"], n["revision"])))


def validate_snapshot(bundle):
    object_with(bundle, "format sources pages notes")
    if bundle["format"] != WORKSPACE_FORMAT:
        raise ValueError("Unsupported workspace format")
    for collection in ("sources", "pages", "notes"):
        if not isinstance(bundle[collection], list):
            raise ValueError(f"{collection} must be an array")

    source_ids = {}
    for source in bundle["sources"]:
        fields = "id path sha256 size loader page_count"
        if isinstance(source, dict) and "metadata" in source:
            fields += " metadata"
        object_with(source, fields)
        expected = source_record(*(source[k] for k in ("path", "sha256", "size", "loader", "page_count")),
                                 metadata=source.get("metadata"))
        if source != expected or source["id"] in source_ids:
            raise ValueError("Conflicting source identity")
        source_ids[source["id"]] = set()

    for page in bundle["pages"]:
        page_record(**object_with(page, "id ordinal text locator"))
        ordinals = source_ids.get(page["id"])
        if ordinals is None or page["ordinal"] in ordinals:
            raise ValueError("Missing source or duplicate page identity")
        ordinals.add(page["ordinal"])
    for source in bundle["sources"]:
        if len(source_ids[source["id"]]) != source["page_count"]:
            raise ValueError("Incomplete source page set")

    histories = {}
    for note in bundle["notes"]:
        object_with(note, "id ordinal revision body created_at")
        hash_value(note["id"])
        integer(note["ordinal"], 0, "ordinal")
        integer(note["revision"], 1, "revision")
        required_text(note["body"], "body")
        timestamp = datetime.fromisoformat(required_text(note["created_at"], "created_at"))
        if timestamp.utcoffset() is None:
            raise ValueError("Note timestamp requires a timezone")
        if note["ordinal"] not in source_ids.get(note["id"], set()):
            raise ValueError("Missing note page")
        history = histories.setdefault((note["id"], note["ordinal"]), set())
        if note["revision"] in history:
            raise ValueError("Duplicate note revision")
        history.add(note["revision"])
    if any(max(history) != len(history) for history in histories.values()):
        raise ValueError("Incomplete note revision history")


class Workspace:
    def __init__(self, db, *, placed=True):
        self.db = db
        db.use(NAMESPACE, DATABASE)
        for table in TABLES + ((*EXTRACTION_TABLES, REVIEW_TABLE) if placed else ()):
            db.query(f"DEFINE TABLE IF NOT EXISTS {table} SCHEMALESS").execute()
        if placed:
            for table, (origin, target) in RELATION_TABLES.items():
                db.query(f"DEFINE TABLE IF NOT EXISTS {table} SCHEMALESS "
                         f"TYPE RELATION IN {origin} OUT {target} ENFORCED").execute()

    def query(self, sql, **params):
        return self.db.query(sql, params).first()

    def select(self, table, id=None):
        if id is None:
            records = self.query(f"SELECT VALUE body FROM {table}")
        else:
            records = self.query(f"SELECT VALUE body FROM {table} WHERE source_key = $key", key=id)
        return [json.loads(body) for body in records]

    def get(self, table, key):
        body = self.query("SELECT VALUE body FROM ONLY $record", record=RecordID(table, key))
        return json.loads(body) if body is not None else None

    def append(self, groups):
        if not any(groups.values()):
            return
        statements = ["BEGIN TRANSACTION;"]
        params = {}
        for table, rows in groups.items():
            if not rows:
                continue
            insert = "INSERT RELATION INTO" if table in RELATION_TABLES else "INSERT INTO"
            # Comparisons and creates run inside the same transaction, including on a
            # configured destination that could have another concurrent importer.
            statements.append(f"""
                FOR $incoming IN ${table} {{
                    LET $previous = SELECT * FROM ONLY $incoming.id;
                    IF $previous = NONE {{
                        {insert} {table} $incoming;
                    }} ELSE IF $previous != $incoming {{
                        THROW 'Conflicting workspace record';
                    }};
                }};
            """)
            params[table] = rows
        statements.append("COMMIT TRANSACTION;")
        response = self.db.query_raw("\n".join(statements), params)
        errors = [entry["result"] for entry in response["result"] if entry["status"] != "OK"]
        if any("Conflicting workspace record" in str(error) for error in errors):
            raise ValueError("Conflicting workspace record")
        if errors:
            raise RuntimeError("Workspace transaction failed")

    def append_verified(self, groups):
        self.append(groups)
        for rows in groups.values():
            for expected in rows:
                actual = self.query("SELECT * FROM ONLY $record", record=expected["id"])
                if actual != expected:
                    raise ValueError("Workspace readback failed")

    def ingest(self, path, sha256, size, loader, pages, metadata=None):
        if not isinstance(pages, list):
            raise ValueError("pages must be an array")
        source = source_record(path, sha256, size, loader, len(pages), metadata=metadata)
        pages = [page_record(source["id"], **object_with(page, "ordinal text locator")) for page in pages]
        bundle = snapshot([source], pages, [])
        unchanged = self.get("people_source", source["id"]) is not None
        self.import_workspace(bundle)
        return {**source, "unchanged": unchanged}

    def ingest_placed(self, path, sha256, size, loader, pages, placement, metadata=None):
        from people_extract import EXTRACTOR_VERSION, extract

        source = source_record(path, sha256, size, loader, len(array(pages, "source pages")), metadata)
        placement = verified_placement(source, placement)
        pages = [page_record(source["id"], **object_with(page, "ordinal text locator")) for page in pages]
        bundle = snapshot([source], pages, [])
        validate_snapshot(bundle)
        output = extract(source | {"pages": bundle["pages"]})
        extraction, groups = compile_extraction(source, bundle["pages"], placement, EXTRACTOR_VERSION, output)
        unchanged = self.query("SELECT VALUE id FROM ONLY $record",
                               record=RecordID("people_extraction", extraction["id"])) is not None
        self.append_verified(self.legacy_groups(bundle) | groups)
        return {**source, "unchanged": unchanged, "extraction_id": extraction["id"],
                "extraction_status": extraction["status"]}

    def package_view(self, package_id, extraction_id=None, source_id=None, offset=0, limit=50):
        params = {"package": required_text(package_id, "package ID")}
        conditions = ["package_key = $package"]
        if extraction_id is not None:
            params["extraction"] = hash_value(extraction_id)
            conditions.append("extraction_key = $extraction")
        if source_id is not None:
            params["source"] = hash_value(source_id)
            conditions.append("source_key = $source")
        where = " AND ".join(conditions)
        offset, limit = integer(offset, 0, "offset"), integer(limit, 1, "limit")
        if limit > 200:
            raise ValueError("Select up to 200 package rows per view")

        def records(table, paged=False):
            page = " LIMIT $limit START $offset" if paged else ""
            bindings = params | {"limit": limit, "offset": offset} if paged else params
            result = self.query(f"SELECT data, extraction_key, sequence FROM {table} WHERE {where} "
                                f"ORDER BY extraction_key, sequence{page}", **bindings)
            return [record["data"] for record in result]

        def count(table):
            totals = self.query(f"SELECT count() AS total FROM {table} WHERE {where} GROUP ALL", **params)
            return totals[0]["total"] if totals else 0

        nodes, edges = {}, []
        mentions = records("people_mention", paged=True)
        citations = {link["mention_id"]: link for link in records("people_cites", paged=True)}
        for mention in mentions:
            evidence = mention["evidence"]
            nodes[mention["id"]] = mention | {"kind": evidence["kind"], "label": evidence["value"]}
            if (review := self.mention_review(mention["id"])) is not None:
                nodes[mention["id"]]["review"] = review
            if evidence.get("role") == "query_subject":
                nodes[mention["id"]]["priority"] = "search_subject"
            elif type(evidence.get("last_seen_year")) is int and evidence["last_seen_year"] < 2015:
                nodes[mention["id"]]["priority"] = "historical"
            citation = citations.get(mention["id"])
            if citation is None:
                raise RuntimeError("Saved mention has no source citation")
            page_id = citation["page_id"]
            nodes[page_id] = dict(id=page_id, kind="source", label=f"Source {citation['ordinal']}",
                                  source_id=citation["source_id"], ordinal=citation["ordinal"])
            edges.append(citation | {"from": mention["id"], "to": page_id, "kind": "cites"})
        if mentions:
            ids = [mention["id"] for mention in mentions]
            associations = self.query(f"SELECT VALUE data FROM people_associates WHERE {where} "
                                      "AND data.mention_id IN $ids", ids=ids, **params)
            for association in associations:
                for endpoint in (association["from"], association["to"]):
                    if endpoint not in nodes:
                        point = self.query("SELECT VALUE data FROM ONLY $record", record=RecordID("people_occurrence", endpoint))
                        if point is None:
                            raise RuntimeError("Saved association has no source occurrence")
                        nodes[endpoint] = point
                edges.append(association)
        return dict(package_id=package_id, extractions=records("people_extraction"), tables=records("people_table"),
                    rows=records("people_row", paged=True), graph=dict(nodes=list(nodes.values()), edges=edges,
                    total=count("people_mention")), offset=offset, limit=limit, total=count("people_row"))

    def mention_review(self, mention_id):
        rows = self.query(f"SELECT data, sequence FROM {REVIEW_TABLE} WHERE data.mention_id = $key "
                          "ORDER BY sequence DESC LIMIT 1", key=mention_id)
        return rows[0]["data"] if rows else None

    def placed_mention(self, package_id, mention_id):
        mention = self.query("SELECT VALUE data FROM ONLY $record",
                             record=RecordID("people_mention", hash_value(mention_id)))
        if mention is not None:
            extraction = self.query("SELECT VALUE data FROM ONLY $record",
                                     record=RecordID("people_extraction", mention["extraction_id"]))
            if extraction and extraction["placement"]["package_id"] == package_id:
                return extraction, mention
        raise ValueError("Mention is unavailable in that placed Package")

    def review_mention(self, package_id, mention_id, actor, decision, expected_revision=0, rationale=None):
        extraction, mention = self.placed_mention(package_id, mention_id)
        current = self.mention_review(mention_id)
        revision = current["revision"] if current else 0
        if integer(expected_revision, 0, "expected review revision") != revision:
            raise ValueError("Mention review changed; reopen the current review")
        record = mention_review_record(extraction, mention["id"], actor, decision, revision + 1,
                                       datetime.now(timezone.utc).isoformat(), rationale)
        self.append_verified({REVIEW_TABLE: [record]})
        return record["data"]

    def export_mentions(self, package_id, selections):
        required_text(package_id, "package ID")
        if not array(selections, "review selections"):
            raise ValueError("Select at least one relevant mention revision")
        result = dict(format="people-discovery-mentions/1", package_id=package_id, items=[])
        seen = set()
        for selection in selections:
            object_with(selection, "mention_id review_revision")
            key = hash_value(selection["mention_id"])
            revision = integer(selection["review_revision"], 1, "selected review revision")
            if key in seen:
                raise ValueError("Select each mention only once")
            extraction, mention = self.placed_mention(package_id, key)
            review = self.mention_review(key)
            if review is None or review["revision"] != revision or review["decision"] != "relevant":
                raise ValueError("Selected mention requires its current relevant review revision")
            readback = self.read(mention["source_id"], mention["source_ordinal"])
            result["items"].append(dict(mention=mention, review=review, extraction=extraction, source=readback["source"]))
            seen.add(key)
        return result | {"digest": digest(result)}

    def list(self):
        return sorted(self.select("people_source"), key=lambda source: (source["path"], source["id"]))

    def read(self, id, ordinal):
        source = self.get("people_source", hash_value(id))
        page = self.get("people_page", digest([id, integer(ordinal, 0, "ordinal")]))
        if source is None or page is None:
            raise ValueError("Source version or page not found")
        return {"source": source, **{key: page[key] for key in ("ordinal", "text", "locator")}}

    def notes(self, id, ordinal=None):
        if ordinal is not None:
            integer(ordinal, 0, "ordinal")
        notes = self.select("people_note", hash_value(id))
        return sorted((note for note in notes if ordinal is None or note["ordinal"] == ordinal),
                      key=lambda note: (note["ordinal"], note["revision"]))

    def note(self, id, ordinal, body):
        self.read(id, ordinal)
        history = self.notes(id, ordinal)
        required_text(body, "body")
        if history and history[-1]["body"] == body:
            return history[-1]
        note = dict(id=id, ordinal=ordinal, revision=len(history) + 1, body=body,
                    created_at=datetime.now(timezone.utc).isoformat())
        self.append({"people_note": [row("people_note", note)]})
        return note

    def export_workspace(self):
        bundle = snapshot(*(self.select(table) for table in TABLES))
        extractions = self.query("SELECT id, data FROM people_extraction ORDER BY id")
        if extractions:
            bundle["format"] = PLACED_WORKSPACE_FORMAT
            bundle["extractions"] = [self.export_extraction(extraction["data"]) for extraction in extractions]
            reviews = self.query(f"SELECT id, data FROM {REVIEW_TABLE} ORDER BY id")
            bundle["reviews"] = [review["data"] for review in reviews]
        return bundle

    def export_extraction(self, extraction):
        def data(table):
            records = self.query(f"SELECT data, sequence FROM {table} WHERE extraction_key = $key ORDER BY sequence",
                                 key=extraction["id"])
            return [record["data"] for record in records]

        tables, by_id = [], {}
        for table_doc in data("people_table"):
            table = {key: table_doc[key] for key in ("label", "columns", "locator")}
            table["rows"] = []
            tables.append(table)
            by_id[table_doc["id"]] = table["rows"]
        for row_doc in data("people_row"):
            by_id[row_doc["table_id"]].append({key: value for key, value in row_doc.items()
                                              if key not in ("id", "table_id", "extraction_id")})
        output = dict(records=[], unresolved=[], tables=tables)
        for mention in data("people_mention"):
            output["unresolved" if mention["status"] == "unresolved" else "records"].append(mention["evidence"])
        if digest(output) != extraction["output_hash"]:
            raise RuntimeError("Saved extraction no longer matches its source manifest")
        return dict(source_id=extraction["source_id"], placement=extraction["placement"], extractor=extraction["extractor"],
                    output=output)

    @staticmethod
    def legacy_groups(bundle):
        return {table: [row(table, doc) for doc in bundle[key]]
                for table, key in zip(TABLES, ("sources", "pages", "notes"))}

    def import_workspace(self, bundle):
        placed = isinstance(bundle, dict) and bundle.get("format") == PLACED_WORKSPACE_FORMAT
        if placed:
            object_with(bundle, "format sources pages notes extractions reviews")
            legacy = {key: bundle[key] for key in ("sources", "pages", "notes")} | {"format": WORKSPACE_FORMAT}
        else:
            legacy = bundle
        validate_snapshot(legacy)
        legacy = snapshot(legacy["sources"], legacy["pages"], legacy["notes"])
        groups = self.legacy_groups(legacy)
        if placed:
            sources = {source["id"]: source for source in legacy["sources"]}
            pages = {key: [] for key in sources}
            for page in legacy["pages"]:
                pages[page["id"]].append(page)
            seen = {}
            for item in array(bundle["extractions"], "placed extractions"):
                object_with(item, "source_id placement extractor output")
                key = hash_value(item["source_id"])
                if key not in sources:
                    raise ValueError("Placed extraction has no original source record")
                extraction, extra = compile_extraction(sources[key], pages[key], item["placement"],
                                                       item["extractor"], item["output"])
                if extraction["id"] in seen:
                    raise ValueError("Duplicate placed extraction revision")
                seen[extraction["id"]] = extraction
                for table, records in extra.items():
                    groups.setdefault(table, []).extend(records)
            mentions = {item["data"]["id"]: item["data"] for item in groups.get("people_mention", [])}
            histories = {}
            for review in array(bundle["reviews"], "mention reviews"):
                object_with(review, "id mention_id extraction_id actor decision revision created_at rationale")
                key = hash_value(review["mention_id"])
                mention = mentions.get(key)
                if mention is None or review["extraction_id"] != mention["extraction_id"]:
                    raise ValueError("Review targets an absent placed mention")
                extraction = seen[mention["extraction_id"]]
                record = mention_review_record(extraction, key, review["actor"], review["decision"], review["revision"],
                                               review["created_at"], review["rationale"])
                history = histories.setdefault(key, set())
                if record["data"] != review or review["revision"] in history:
                    raise ValueError("Conflicting mention review history")
                history.add(review["revision"])
                groups.setdefault(REVIEW_TABLE, []).append(record)
            if any(max(history) != len(history) for history in histories.values()):
                raise ValueError("Incomplete mention review history")
        self.append_verified(groups)
        exported = bundle if placed else legacy
        return dict(verified=True, digest=digest(exported), sources=len(legacy["sources"]),
                    pages=len(legacy["pages"]), notes=len(legacy["notes"]),
                    **({"extractions": len(bundle["extractions"])} if placed else {}))

    def export_review(self, author, scope, selections):
        required_text(author, "author")
        required_text(scope, "scope")
        if not isinstance(selections, list) or not selections:
            raise ValueError("Select at least one authored note revision")
        items = []
        seen = set()
        for selection in selections:
            object_with(selection, "id ordinal revision")
            id = hash_value(selection["id"])
            ordinal = integer(selection["ordinal"], 0, "ordinal")
            revision = integer(selection["revision"], 1, "revision")
            key = digest([id, ordinal, revision])
            if key in seen:
                raise ValueError("Select each note revision once")
            seen.add(key)
            note = self.get("people_note", key)
            if note is None:
                raise ValueError("Selected note revision not found")
            source = self.read(id, ordinal)
            items.append(dict(source=source["source"], locator=source["locator"], note=note))
        result = dict(format="people-discovery-review/1", author=author, scope=scope, items=items)
        return {**result, "digest": digest(result)}

    def migrate_workspace(self):
        endpoint = os.environ.get("PEOPLE_DEST_URL", "")
        user = os.environ.get("PEOPLE_DEST_USER", "")
        password = os.environ.get("PEOPLE_DEST_PASSWORD", "")
        url = urlsplit(endpoint)
        if (url.scheme not in {"https", "wss"} or not url.hostname or url.username or
                url.password or url.query or url.fragment or not user or not password):
            raise ValueError("Dedicated workspace destination is not configured")
        bundle = self.export_workspace()
        if bundle["format"] == PLACED_WORKSPACE_FORMAT:
            raise ValueError("Use the workspace export to retain placed data; dedicated graph migration requires its approved schema")
        with Surreal(endpoint) as db:
            db.signin(dict(namespace=NAMESPACE, database=DATABASE, username=user, password=password))
            receipt = Workspace(db, placed=False).import_workspace(bundle)
        return {**receipt, "namespace": NAMESPACE, "database": DATABASE}

    def ready(self):
        tables = self.query("INFO FOR DB")["tables"]
        if any(table not in tables for table in (*TABLES, *EXTRACTION_TABLES, REVIEW_TABLE, *RELATION_TABLES)):
            raise RuntimeError("People Discovery schema is incomplete")
        for table, (origin, target) in RELATION_TABLES.items():
            if not all(token in tables[table] for token in ("TYPE RELATION", origin, target, "ENFORCED")):
                raise RuntimeError("People Discovery relation schema is incompatible")
        return {"engine": "surrealkv", "schema_verified": True}

    def dispatch(self, op, args):
        if op == "code_search":
            return discover(**args)
        if op == "code_execute":
            return asyncio.run(execute(self, **args))
        if op not in {"ready", "ingest", "list", "read", "note", "notes", "export_workspace",
                      "import_workspace", "export_review", "migrate_workspace", "ingest_placed", "package_view",
                      "review_mention", "export_mentions"}:
            raise ValueError("Unknown People Discovery store operation")
        if not isinstance(args, dict):
            raise ValueError("Operation arguments must be an object")
        return getattr(self, op)(**args)


def serve(workspace):
    for line in sys.stdin:
        try:
            request = object_with(json.loads(line), "op args")
            response = {"result": workspace.dispatch(request["op"], request["args"])}
        except (ValueError, TypeError) as err:
            response = {"error": str(err)}
        except Exception as err:
            print(f"People Discovery store failed ({type(err).__name__})", file=sys.stderr)
            response = {"error": "People Discovery store operation failed"}
        print(json.dumps(response, ensure_ascii=True), flush=True)


def main():
    location = Path(os.environ["PEOPLE_STORE_DIR"])
    if not location.is_absolute():
        raise ValueError("PEOPLE_STORE_DIR must be absolute")
    location.parent.mkdir(parents=True, exist_ok=True)
    with Surreal("surrealkv://" + location.as_posix()) as db:
        serve(Workspace(db))


if __name__ == "__main__":
    main()
