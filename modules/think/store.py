"""Private JSON-lines bridge to one embedded SurrealDB 4 datastore."""

from hashlib import sha256
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

from surrealdb import RecordID, Surreal


REASONING = {"start", "branch", "action", "observation", "critique", "revision", "merge", "conclusion"}
RELATIONS = {"supports", "contradicts", "relates_to", "revises"}
PARENT_RELATION = {
    "branch": "branches_from",
    "action": "acts_on",
    "observation": "observes",
    "critique": "critiques",
    "revision": "revises",
    "merge": "merges",
    "conclusion": "concludes",
}


def required(values, key, maximum=2000):
    value = values.get(key, "")
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"{key} must be non-empty text of at most {maximum} characters")
    return value


def bounded(value, default, maximum):
    if value is None or value == 0:
        return default
    if not isinstance(value, int) or not 1 <= value <= maximum:
        raise ValueError(f"expected an integer between 1 and {maximum}")
    return value


def identifier(table, value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{32,64}", value):
        raise ValueError(f"invalid {table} ID")
    return RecordID(table, value)


def as_json(value):
    if isinstance(value, RecordID):
        return str(value.id)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise TypeError(f"cannot encode {type(value).__name__}")


class ThinkStore:
    def __init__(self, db):
        self.db = db
        self.methods = {
            item["id"] for item in json.loads(
                (Path(__file__).parent / "skills/think/methods.json").read_text(encoding="utf-8")
            )
        }
        engine = str(db.version())
        if not engine.startswith("surrealdb-4."):
            raise RuntimeError(f"expected SurrealDB 4, found {engine}")
        self.engine = engine
        db.query(
            """
            DEFINE TABLE IF NOT EXISTS graph TYPE NORMAL SCHEMALESS;
            DEFINE TABLE IF NOT EXISTS entry TYPE NORMAL SCHEMALESS;
            DEFINE TABLE IF NOT EXISTS edge TYPE RELATION IN entry OUT entry ENFORCED;
            DEFINE INDEX IF NOT EXISTS entry_graph_kind ON TABLE entry FIELDS graph, kind;
            DEFINE INDEX IF NOT EXISTS edge_unique ON TABLE edge FIELDS in, out, relation UNIQUE;
            DEFINE ANALYZER IF NOT EXISTS think_text TOKENIZERS blank, class FILTERS lowercase, ascii;
            DEFINE INDEX IF NOT EXISTS entry_search ON TABLE entry FIELDS search_text FULLTEXT ANALYZER think_text BM25;
            """
        ).execute()

    def query(self, sql, **params):
        return self.db.query(sql, params).first()

    def graph(self, values):
        graph = identifier("graph", values.get("graph"))
        if not self.query("SELECT id FROM ONLY $id", id=graph):
            raise ValueError("graph does not exist")
        return graph

    def entry(self, graph, value):
        record = self.query("SELECT * FROM ONLY $id", id=identifier("entry", value))
        if not record or record["graph"] != graph:
            raise ValueError("entry does not exist in this graph")
        return record

    def near(self, graph, ids):
        return self.query(
            "SELECT id, in, out, relation FROM edge WHERE graph = $graph "
            "AND (in INSIDE $ids OR out INSIDE $ids) LIMIT 200",
            graph=graph, ids=ids,
        )

    def search(self, graph, values, family=""):
        needle = required(values, "query", 512).casefold()
        limit = bounded(values.get("limit"), 15, 50)
        hits = self.query(
            """
            SELECT id, title, kind, source, digest, created,
                   string::slice(text, 0, 260) AS preview
            FROM entry WHERE graph = $graph AND ($family = '' OR family = $family)
            AND (string::lowercase(title) CONTAINS $needle
              OR string::lowercase(text) CONTAINS $needle
              OR string::lowercase(source) CONTAINS $needle)
            ORDER BY created DESC LIMIT $limit
            """,
            graph=graph, family=family, needle=needle, limit=limit,
        )
        return {"items": hits}

    def write(self, graph, values, family, kind):
        title = required(values, "title")
        text = required(values, "text", 900_000 if family == "document" else 100_000)
        source = values.get("source", "")
        if source:
            required(values, "source", 2048)
        if family == "document" and not source:
            raise ValueError("document requires an exact source locator")
        digest = sha256(text.encode()).hexdigest()
        key = sha256(f"{graph.id}\0{source}\0{digest}".encode()).hexdigest()
        node = RecordID("entry", key if family == "document" else uuid4().hex)
        content = dict(graph=graph, family=family, kind=kind, title=title, text=text, source=source, digest=digest,
                       created=datetime.now(timezone.utc), search_text=f"{title} {text} {source}")
        if family == "document":
            existing = self.query("SELECT id, digest, source FROM ONLY $id", id=node)
            if existing:
                return {"entry": existing}

        evidence = values.get("evidence") or []
        parents = values.get("parents") or []
        if len(evidence) + len(parents) > 32:
            raise ValueError("a step accepts up to 32 parent and evidence links")
        links = [{"to": self.entry(graph, item)["id"], "relation": "grounded_in"} for item in dict.fromkeys(evidence)]
        if family == "reason":
            if kind == "start" and parents:
                raise ValueError("a start step does not have parents")
            distinct_parents = list(dict.fromkeys(parents))
            if kind != "start" and len(distinct_parents) < (2 if kind == "merge" else 1):
                raise ValueError("merge requires two distinct parents and other steps require one")
            records = [self.entry(graph, item) for item in distinct_parents]
            if any(record["family"] != "reason" for record in records):
                raise ValueError("reasoning parents must be reasoning steps")
            runs = {record["run"] for record in records}
            if len(runs) > 1:
                raise ValueError("reasoning parents must belong to a single run")
            content["run"] = next(iter(runs), str(node.id))
            method = values.get("method") or (records[0]["method"] if records else "")
            depth = values.get("depth") or (records[0]["depth"] if records else "micro")
            if method not in self.methods or depth not in {"micro", "focused", "full"}:
                raise ValueError("choose a method from think_methods and a supported depth")
            content.update(method=method, depth=depth)
            links.extend({"to": record["id"], "relation": PARENT_RELATION[kind]} for record in records)

        self.db.query(
            """
            BEGIN TRANSACTION;
            CREATE $id CONTENT $content;
            FOR $item IN $links {
                LET $target = $item.to;
                RELATE $id->edge->$target SET graph = $graph, relation = $item.relation;
            };
            COMMIT TRANSACTION;
            """,
            {"id": node, "graph": graph, "content": content, "links": links},
        ).execute()
        return {"entry": self.query(
            "SELECT id, family, kind, title, source, digest, run, method, depth FROM ONLY $id", id=node
        )}

    def ingest_corpus(self, graph, values):
        items = values.get("items") or []
        if not 1 <= len(items) <= 200:
            raise ValueError("submit between one and 200 corpus items per batch")
        documents = {}
        for item in items:
            kind = item.get("kind")
            if kind not in {"message", "event"}:
                raise ValueError("corpus kind must be message or event")
            title = required(item, "title")
            text = required(item, "text", 40000)
            source = required(item, "source", 2048)
            version = required(item, "version", 1024)
            occurred = item.get("occurred", "")
            if occurred:
                try:
                    datetime.fromisoformat(occurred)
                except (TypeError, ValueError) as err:
                    raise ValueError("occurred must be an ISO 8601 date or timestamp") from err
            digest = sha256(text.encode()).hexdigest()
            identity = json.dumps([str(graph.id), kind, source, version], ensure_ascii=False)
            item_id = sha256(identity.encode()).hexdigest()
            record = dict(id=RecordID("entry", item_id), graph=graph, family="corpus", kind=kind,
                          title=title, text=text, source=source, version=version, occurred=occurred,
                          digest=digest, created=datetime.now(timezone.utc),
                          search_text=f"{title} {text} {source} {occurred}")
            prior = documents.get(item_id)
            if prior and (prior["digest"], prior["occurred"], prior["title"]) != (digest, occurred, title):
                raise ValueError("a source version has conflicting content in this batch")
            documents[item_id] = record
        self.db.query(
            """
            BEGIN TRANSACTION;
            FOR $item IN $items {
                LET $target = $item.id;
                LET $existing = SELECT digest, occurred, title FROM ONLY $target;
                IF $existing = NONE {
                    INSERT INTO entry $item;
                } ELSE IF $existing.digest != $item.digest OR $existing.occurred != $item.occurred OR $existing.title != $item.title {
                    THROW "a previously captured source version has different content";
                };
            };
            COMMIT TRANSACTION;
            """,
            {"items": list(documents.values())},
        ).execute()
        return {"items": [{"id": item["id"], "source": item["source"], "version": item["version"], "digest": item["digest"]}
                          for item in documents.values()]}

    def corpus_search(self, graph, values):
        needle = required(values, "query", 512)
        family = values.get("kind", "")
        if family not in {"", "message", "event", "document"}:
            raise ValueError("kind must be message, event or document")
        page_size = bounded(values.get("limit"), 20, 100)
        offset = values.get("offset", 0)
        if not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        hits = self.query(
            """
            SELECT id, title, kind, source, version, occurred, digest,
                   string::slice(text, 0, 480) AS preview, search::score(0) AS score
            FROM entry WHERE graph = $graph AND (family = 'corpus' OR family = 'document')
            AND ($kind = '' OR kind = $kind) AND search_text @0@ $needle
            ORDER BY score DESC, id ASC LIMIT $limit START $offset
            """, graph=graph, kind=family, needle=needle, limit=page_size + 1, offset=offset,
        )
        result = {"items": hits[:page_size], "offset": offset}
        if len(hits) > page_size:
            result["next_offset"] = offset + page_size
        return result

    def checkpoint(self, graph, values):
        run = self.entry(graph, values.get("run"))
        if run["kind"] != "start":
            raise ValueError("run must be the original start step ID")
        summary = required(values, "summary", 15000)
        cursor = values.get("frontier") or []
        if len(cursor) > 24:
            raise ValueError("checkpoint accepts up to 24 frontier steps")
        for item in cursor:
            branch = self.entry(graph, item)
            if branch.get("run") != str(run["id"].id):
                raise ValueError("a frontier step belongs to a different run")
        sources = values.get("evidence") or []
        if len(sources) > 24:
            raise ValueError("checkpoint accepts up to 24 evidence IDs")
        for item in sources:
            self.entry(graph, item)
        content = dict(graph=graph, run=str(run["id"].id), family="checkpoint", kind="checkpoint",
                       title="Reasoning checkpoint", text=summary, created=datetime.now(timezone.utc),
                       frontier=cursor, evidence=sources)
        return {"checkpoint": self.query("CREATE ONLY $id CONTENT $content",
                                         id=RecordID("entry", uuid4().hex), content=content)}

    def resume(self, graph, values):
        run = self.entry(graph, values.get("run"))
        if run["kind"] != "start":
            raise ValueError("run must be the original start step ID")
        checkpoint = self.query(
            "SELECT * FROM entry WHERE graph = $graph AND family = 'checkpoint' "
            "AND run = $run ORDER BY created DESC LIMIT 1",
            graph=graph, run=str(run["id"].id),
        )
        current = checkpoint[0] if checkpoint else None
        frontier = [self.entry(graph, item) for item in current["frontier"]] if current else []
        for step in frontier:
            step["text"] = step["text"][:2000]
        return {"run": run, "checkpoint": current, "frontier": frontier}

    def dispatch(self, operation, values):
        if operation == "ready":
            return {"engine": self.engine}
        if operation == "graph_create":
            return {"graph": self.query(
                "CREATE ONLY $id SET title = $title, created = time::now()",
                id=RecordID("graph", uuid4().hex), title=required(values, "title"),
            )}
        if operation == "graph_list":
            return {"graphs": self.query(
                "SELECT * FROM graph ORDER BY created DESC LIMIT $limit",
                limit=bounded(values.get("limit"), 25, 100),
            )}
        graph = self.graph(values)
        if operation == "corpus_ingest":
            return self.ingest_corpus(graph, values)
        if operation == "corpus_search":
            return self.corpus_search(graph, values)
        if operation == "corpus_coverage":
            return {"counts": self.query(
                "SELECT kind, count() AS count FROM entry WHERE graph = $graph "
                "AND (family = 'corpus' OR family = 'document') GROUP BY kind ORDER BY kind",
                graph=graph,
            )}
        if operation == "think_checkpoint":
            return self.checkpoint(graph, values)
        if operation == "think_resume":
            return self.resume(graph, values)
        if operation == "graph_read":
            entries = self.query(
                "SELECT id, title, kind, family, source, run FROM entry WHERE graph = $graph "
                "ORDER BY created DESC LIMIT 50", graph=graph,
            )
            return {"graph": self.query("SELECT * FROM ONLY $id", id=graph),
                    "entries": entries, "edges": self.near(graph, [entry["id"] for entry in entries])}
        if operation == "graph_read_node":
            record = self.entry(graph, values.get("id"))
            if record["family"] == "document":
                record.pop("text")
            return {"entry": record, "edges": self.near(graph, [record["id"]])}
        if operation == "graph_link":
            left = self.entry(graph, values.get("from"))["id"]
            right = self.entry(graph, values.get("to"))["id"]
            relation = values.get("relation")
            if left == right or relation not in RELATIONS:
                raise ValueError("choose a supported relation and distinct endpoints")
            existing = self.query(
                "SELECT id, in, out, relation FROM edge WHERE in = $left AND out = $right AND relation = $relation LIMIT 1",
                left=left, right=right, relation=relation,
            )
            return {"edges": existing or self.query(
                "RELATE $left->edge->$right SET graph = $graph, relation = $relation",
                left=left, right=right, graph=graph, relation=relation,
            )}
        if operation in {"graph_search", "memory_recall", "document_search"}:
            family = {"graph_search": "", "memory_recall": "memory", "document_search": "document"}[operation]
            return self.search(graph, values, family)
        if operation == "document_read":
            record = self.entry(graph, values.get("id"))
            if record["family"] != "document":
                raise ValueError("entry is not a document")
            lines = record["text"].splitlines()
            start = bounded(values.get("start"), 1, max(1, len(lines)))
            limit = bounded(values.get("limit"), 30, 200)
            end = min(start + limit - 1, len(lines))
            return {
                "id": record["id"], "title": record["title"], "source": record["source"],
                "digest": record["digest"], "start": start, "end": end, "total_lines": len(lines),
                "text": "\n".join(lines[start - 1:end]),
            }
        if operation == "think_step":
            kind = values.get("kind")
            if kind not in REASONING:
                raise ValueError("unknown reasoning step kind")
            return self.write(graph, values, "reason", kind)
        family = {"graph_write_node": "node", "memory_write": "memory", "document_write": "document"}.get(operation)
        if not family:
            raise ValueError("unknown operation")
        return self.write(graph, values, family, family)


def main():
    path = Path(sys.argv[1])
    if not path.is_absolute():
        raise ValueError("datastore path must be absolute")
    location = path.as_posix()
    if sys.platform == "win32":
        location = "./" + Path(os.path.relpath(path, Path.cwd())).as_posix()
    with Surreal("surrealkv://" + location) as db:
        db.use("think", "workspace")
        store = ThinkStore(db)
        for line in sys.stdin:
            try:
                request = json.loads(line)
                response = {"result": store.dispatch(request["operation"], request["input"])}
            except ValueError as err:
                response = {"error": str(err)}
            except Exception as err:
                print(f"Think datastore operation failed: {type(err).__name__}", file=sys.stderr)
                response = {"error": "Think datastore operation failed"}
            print(json.dumps(response, default=as_json), flush=True)


if __name__ == "__main__":
    main()
