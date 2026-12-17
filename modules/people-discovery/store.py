"""The serial NDJSON worker for the People Discovery working store."""

import asyncio
import json
import os
import re
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from surrealdb import RecordID, Surreal
from code_mode import discover, execute


NAMESPACE = DATABASE = "people_discovery"
TABLES = ("people_source", "people_page", "people_note")
WORKSPACE_FORMAT = "people-discovery-workspace/1"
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
    def __init__(self, db):
        self.db = db
        db.use(NAMESPACE, DATABASE)
        for table in TABLES:
            db.query(f"DEFINE TABLE IF NOT EXISTS {table} SCHEMALESS").execute()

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
            # Comparisons and creates run inside the same transaction, including on a
            # configured destination that could have another concurrent importer.
            statements.append(f"""
                FOR $incoming IN ${table} {{
                    LET $previous = SELECT * FROM ONLY $incoming.id;
                    IF $previous = NONE {{
                        INSERT INTO {table} $incoming;
                    }} ELSE IF $previous.body != $incoming.body OR
                               $previous.source_key != $incoming.source_key {{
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

    def ingest(self, path, sha256, size, loader, pages, metadata=None):
        if not isinstance(pages, list):
            raise ValueError("pages must be an array")
        source = source_record(path, sha256, size, loader, len(pages), metadata=metadata)
        pages = [page_record(source["id"], **object_with(page, "ordinal text locator")) for page in pages]
        bundle = snapshot([source], pages, [])
        unchanged = self.get("people_source", source["id"]) is not None
        self.import_workspace(bundle)
        return {**source, "unchanged": unchanged}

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
        return snapshot(*(self.select(table) for table in TABLES))

    def import_workspace(self, bundle):
        validate_snapshot(bundle)
        bundle = snapshot(bundle["sources"], bundle["pages"], bundle["notes"])
        groups = {table: [row(table, doc) for doc in docs] for table, docs in
                  zip(TABLES, (bundle["sources"], bundle["pages"], bundle["notes"]))}
        self.append(groups)
        for rows in groups.values():
            for expected in rows:
                actual = self.query("SELECT * FROM ONLY $record", record=expected["id"])
                if actual != expected:
                    raise ValueError("Workspace readback failed")
        return dict(verified=True, digest=digest(bundle),
                    sources=len(bundle["sources"]), pages=len(bundle["pages"]), notes=len(bundle["notes"]))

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
        with Surreal(endpoint) as db:
            db.signin(dict(namespace=NAMESPACE, database=DATABASE, username=user, password=password))
            receipt = Workspace(db).import_workspace(bundle)
        return {**receipt, "namespace": NAMESPACE, "database": DATABASE}

    def ready(self):
        self.query("RETURN true")
        return {"engine": "surrealkv"}

    def dispatch(self, op, args):
        if op == "code_search":
            return discover(**args)
        if op == "code_execute":
            return asyncio.run(execute(self, **args))
        if op not in {"ready", "ingest", "list", "read", "note", "notes", "export_workspace",
                      "import_workspace", "export_review", "migrate_workspace"}:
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
