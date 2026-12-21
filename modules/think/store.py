"""Private JSON-lines bridge for hosted graphs and embedded reasoning runs."""

from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

from surrealdb import RecordID, Surreal

import process as reasoning


REASONING = {"start", "branch", "action", "observation", "critique", "revision", "merge", "conclusion"}
RUN_MODES = {"graph-of-thoughts", "tree-of-thoughts", "sequential-thinking", "react"}
RELATIONS = {"supports", "contradicts", "relates_to", "revises"}
PARENT_RELATION = {
    "thought": "continues",
    "branch": "branches_from",
    "action": "acts_on",
    "observation": "observes",
    "critique": "critiques",
    "revision": "revises",
    "merge": "merges",
    "conclusion": "concludes",
}
METHODS = {
    item["id"] for item in json.loads(
        (Path(__file__).parent / "skills/think/methods.json").read_text(encoding="utf-8")
    )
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


def page_start(values, field="offset"):
    offset = values.get(field, 0)
    if not isinstance(offset, int) or offset < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return offset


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
    def __init__(self, db, initialize=False):
        self.db = db
        engine = str(db.version())
        if not (engine.startswith("surrealdb-3.") or engine.startswith("surrealdb-4.")):
            raise RuntimeError(f"expected SurrealDB 3.x or 4.x embedded, found {engine}")
        self.engine = engine
        if initialize:
            schema = Path(__file__).with_name("schema.surql").read_text(encoding="utf-8")
            db.query(schema).execute()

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

    def near(self, graph, ids, offset=0):
        edges = self.query(
            "SELECT id, in, out, relation FROM edge WHERE graph = $graph "
            "AND (in INSIDE $ids OR out INSIDE $ids) ORDER BY id LIMIT 201 START $offset",
            graph=graph, ids=ids, offset=offset,
        )
        result = {"edges": edges[:200]}
        if len(edges) > 200:
            result["next_edge_offset"] = offset + 200
        return result

    def search(self, graph, values, family=""):
        needle = required(values, "query", 512)
        limit = bounded(values.get("limit"), 15, 50)
        hits = self.query(
            """
            SELECT id, title, kind, source, digest, created,
                   string::slice(text ?? '', 0, 260) AS preview
            FROM entry WHERE graph = $graph AND ($family = '' OR family = $family)
            AND (string::lowercase(title ?? '') CONTAINS string::lowercase($needle)
              OR string::lowercase(text ?? '') CONTAINS string::lowercase($needle)
              OR string::lowercase(source ?? '') CONTAINS string::lowercase($needle))
            ORDER BY created DESC LIMIT $limit
            """,
            graph=graph, family=family, needle=needle, limit=limit,
        )
        return {"items": hits}

    def prepare_entry(self, graph, values, family, kind, *, node=None, evidence_records=None, revises=None,
                      parent_records=None, metadata=None, extra_links=()):
        title = required(values, "title")
        text = required(values, "text", 900_000 if family == "document" else 100_000)
        source = values.get("source", "")
        if source:
            required(values, "source", 2048)
        if family == "document" and not source:
            raise ValueError("document requires an exact source locator")
        digest = sha256(text.encode()).hexdigest()
        key = sha256(f"{graph.id}\0{source}\0{digest}".encode()).hexdigest()
        node = node or RecordID("entry", key if family == "document" else uuid4().hex)
        content = dict(graph=graph, family=family, kind=kind, title=title, text=text, source=source, digest=digest,
                       created=datetime.now(timezone.utc), search_text=f"{title} {text} {source}")
        if family == "document":
            existing = self.query("SELECT id, digest, source FROM ONLY $id", id=node)
            if existing:
                return {"existing": existing}

        evidence = values.get("evidence") or []
        parents = values.get("parents") or []
        if len(evidence) + len(parents) > 32:
            raise ValueError("a step accepts up to 32 parent and evidence links")
        evidence_records = evidence_records or {}
        links = []
        for item in dict.fromkeys(evidence):
            record = evidence_records.get(item) or self.entry(graph, item)
            links.append({"to": record["id"], "relation": "grounded_in"})
        if revises:
            links.append({"to": revises, "relation": "revises"})
        if family == "reason":
            if kind == "start" and parents:
                raise ValueError("a start step does not have parents")
            distinct_parents = list(dict.fromkeys(parents))
            if kind != "start" and len(distinct_parents) < (2 if kind == "merge" else 1):
                raise ValueError("merge requires two distinct parents and other steps require one")
            records = parent_records if parent_records is not None else [self.entry(graph, item) for item in distinct_parents]
            if any(record["family"] != "reason" or record.get("run") != str(graph.id) for record in records):
                raise ValueError("reasoning parents must be steps from this run")
            content["run"] = str(graph.id)
            method = values.get("method") or (records[0]["method"] if records else "")
            depth = values.get("depth") or (records[0]["depth"] if records else "micro")
            if method not in METHODS or depth not in {"adaptive", "micro", "focused", "full"}:
                raise ValueError("choose a method from think_methods and a supported depth")
            content.update(method=method, depth=depth)
            links.extend({"to": record["id"], "relation": PARENT_RELATION[kind]} for record in records)
        if metadata:
            content.update(metadata)
        links.extend({"to": identifier("entry", link["to"]), "relation": link["relation"]} for link in extra_links)
        return {"id": node, "content": content, "links": links}

    def save_entries(self, graph, writes, *, graph_record=None, evidence_records=None, process=None):
        self.db.query(
            """
            BEGIN TRANSACTION;
            IF $create_graph { INSERT INTO graph $graph_record; };
            IF array::len($evidence_records) > 0 { INSERT INTO entry $evidence_records; };
            FOR $write IN $writes {
                LET $node = $write.id;
                CREATE $node CONTENT $write.content;
                FOR $item IN $write.links {
                    LET $target = $item.to;
                    RELATE $node->edge->$target SET graph = $graph, relation = $item.relation;
                };
            };
            IF $update_process { UPDATE ONLY $graph SET process = $process; };
            COMMIT TRANSACTION;
            """,
            {"graph": graph, "writes": writes, "process": process, "update_process": process is not None,
             "create_graph": graph_record is not None, "graph_record": graph_record,
             "evidence_records": list((evidence_records or {}).values())},
        ).execute()

    def entry_summary(self, node):
        return self.query(
            "SELECT id, family, kind, title, source, digest, run, method, depth, sequence, branch, "
            "assessment, grounded, policy, action, receipt FROM ONLY $id", id=node,
        )

    def write(self, graph, values, family, kind, *, node=None, graph_record=None, evidence_records=None,
              revises=None, metadata=None):
        prepared = self.prepare_entry(graph, values, family, kind, node=node, evidence_records=evidence_records,
                                      revises=revises, metadata=metadata)
        if "existing" in prepared:
            return {"entry": prepared["existing"]}
        self.save_entries(graph, [prepared], graph_record=graph_record, evidence_records=evidence_records)
        return {"entry": self.entry_summary(prepared["id"])}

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
        offset = page_start(values)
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

    def checkpoint(self, graph, values, evidence_records=None, process=None):
        run = self.entry(graph, values.get("run"))
        if run["kind"] != "start":
            raise ValueError("run must be the original start step ID")
        summary = required(values, "summary", 15000)
        cursor = values.get("frontier") or (process["frontier"][:24] if process else [])
        if len(cursor) > 24:
            raise ValueError("checkpoint accepts up to 24 frontier steps")
        for item in cursor:
            branch = self.entry(graph, item)
            if branch.get("run") != str(run["id"].id) or (process and branch["family"] != "reason"):
                raise ValueError("a frontier step belongs to a different run")
        sources = values.get("evidence") or []
        if len(sources) > 24:
            raise ValueError("checkpoint accepts up to 24 evidence IDs")
        evidence_records = evidence_records or {}
        for item in sources:
            if item not in evidence_records:
                self.entry(graph, item)
        content = dict(graph=graph, run=str(run["id"].id), family="checkpoint", kind="checkpoint",
                       title="Reasoning checkpoint", text=summary, created=datetime.now(timezone.utc),
                       frontier=cursor, evidence=sources)
        if process:
            content["process"] = process
        node = RecordID("entry", uuid4().hex)
        self.db.query(
            "BEGIN TRANSACTION; "
            "IF array::len($evidence_records) > 0 { INSERT INTO entry $evidence_records; }; "
            "CREATE ONLY $id CONTENT $content; COMMIT TRANSACTION;",
            {"id": node, "content": content, "evidence_records": list(evidence_records.values())},
        ).execute()
        result = {"checkpoint": self.query("SELECT * FROM ONLY $id", id=node)}
        if process:
            result["process"] = process
        return result

    def resume(self, graph, values, process=None):
        run = self.entry(graph, values.get("run"))
        if run["kind"] != "start":
            raise ValueError("run must be the original start step ID")
        checkpoint = self.query(
            "SELECT * FROM entry WHERE graph = $graph AND family = 'checkpoint' "
            "AND run = $run ORDER BY created DESC LIMIT 1",
            graph=graph, run=str(run["id"].id),
        )
        current = checkpoint[0] if checkpoint else None
        compact = values.get("compact", False)
        result = {
            "graph_id": str(graph.id),
            "run_id": str(run["id"].id),
            "stage": process.get("stage") if process else None,
            "allowed": process.get("allowed", []) if process else [],
        }
        if process and (next_action := process.get("decision", {}).get("next")):
            if process.get("stage") != "complete":
                result["next_action"] = next_action
        if compact:
            if current:
                result["checkpoint"] = {key: current[key] for key in ("id", "created")}
                result["checkpoint"]["summary"] = current["text"][:2000]
        else:
            ids = process["frontier"][:24] if process else current["frontier"] if current else []
            frontier = [self.entry(graph, item) for item in ids]
            for step in frontier:
                step["text"] = step["text"][:2000]
            result.update(run=run, checkpoint=current, frontier=frontier)
        if process and process.get("stage") == "complete":
            rows = self.query(
                "SELECT id, title, text, source, grounded FROM entry WHERE graph = $graph "
                "AND run = $run AND kind = 'conclusion' LIMIT 1", graph=graph, run=str(run["id"].id))
            if rows:
                result["conclusion"] = rows[0]
                if compact:
                    result["conclusion"]["text"] = result["conclusion"]["text"][:2000]
        if process and not compact:
            result["process"] = process
        return result

    def chat_write(self, graph, values):
        run = values.get("run") or ""
        entry_ref = values.get("entry") or ""
        kind = values.get("kind") or "message"
        if kind not in {"message", "correction", "revision"}:
            raise ValueError("kind must be message, correction or revision")
        text = required(values, "text")
        role = values.get("role") or "user"
        attribution = values.get("attribution") or ""
        revision = values.get("revision")
        if entry_ref:
            # Optimistic revision check: a correction/task revision targets a
            # specific entry. If another client changed it since we read it,
            # refuse to overwrite silently so the caller reloads and retries.
            target = self.entry(graph, entry_ref)
            current_rev = target.get("revision", 0)
            if revision is not None and int(current_rev) != int(revision):
                raise ValueError("entry was revised by another client; reload and retry your correction")
        node = RecordID("chat", uuid4().hex)
        content = dict(graph=graph, run=run, entry=entry_ref, kind=kind, role=role, text=text,
                       attribution=attribution, created=datetime.now(timezone.utc),
                       revision=revision if revision is not None else 0)
        self.db.query(
            "BEGIN TRANSACTION; CREATE ONLY $id CONTENT $content; COMMIT TRANSACTION;",
            {"id": node, "content": content},
        ).execute()
        return {"chat": self.query("SELECT * FROM ONLY $id", id=node)}

    def chat_read(self, graph, values):
        run = values.get("run") or ""
        limit = bounded(values.get("limit"), 50, 200)
        offset = page_start(values)
        hits = self.query(
            "SELECT id, graph, run, entry, kind, role, text, attribution, revision, created FROM chat WHERE graph = $graph AND ($run = '' OR run = $run) ORDER BY created DESC LIMIT $limit START $offset",
            graph=graph, run=run, limit=limit, offset=offset,
        )
        result = {"messages": hits}
        if len(hits) > limit:
            result["next_offset"] = offset + limit
        return result

    def dispatch(self, operation, values, evidence_records=None):
        if operation == "ready":
            return {"engine": self.engine}
        if operation == "graph_create":
            return {"graph": self.query(
                "CREATE ONLY $id SET title = $title, created = time::now(), storage = 'hosted'",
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
            return self.checkpoint(graph, values, evidence_records)
        if operation == "think_resume":
            return self.resume(graph, values)
        if operation == "graph_read":
            offset = page_start(values)
            edge_offset = page_start(values, "edge_offset")
            entries = self.query(
                "SELECT id, title, kind, family, source, run, created, method, depth, captured_from, "
                "sequence, branch, assessment, grounded, policy, "
                "IF family = 'reason' THEN string::slice(text, 0, 480) ELSE NONE END AS preview "
                "FROM entry WHERE graph = $graph ORDER BY created DESC, id DESC LIMIT 51 START $offset",
                graph=graph, offset=offset,
            )
            page = entries[:50]
            result = {"graph": self.query("SELECT * FROM ONLY $id", id=graph), "entries": page,
                      **self.near(graph, [entry["id"] for entry in page], edge_offset)}
            if len(entries) > 50:
                result["next_offset"] = offset + 50
            return result
        if operation == "think_chat_write":
            return self.chat_write(graph, values)
        if operation == "think_chat_read":
            return self.chat_read(graph, values)
        if operation == "graph_read_node":
            record = self.entry(graph, values.get("id"))
            if record["family"] == "document":
                record.pop("text")
            return {"entry": record, **self.near(graph, [record["id"]], page_start(values, "edge_offset"))}
        if operation == "graph_revise_node":
            original = self.entry(graph, values.get("id"))
            if original["family"] not in {"node", "memory"}:
                raise ValueError("graph revision requires a manual node or memory entry")
            revision = {**values, "source": values.get("source", original.get("source", ""))}
            return self.write(graph, revision, original["family"], original["kind"], revises=original["id"])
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
            return self.write(graph, values, "reason", kind, evidence_records=evidence_records)
        family = {"graph_write_node": "node", "memory_write": "memory", "document_write": "document"}.get(operation)
        if not family:
            raise ValueError("unknown operation")
        return self.write(graph, values, family, family)


@contextmanager
def embedded_store(path, initialize=False):
    location = path.as_posix()
    if sys.platform == "win32":
        try:
            location = "./" + Path(os.path.relpath(path, Path.cwd())).as_posix()
        except ValueError:
            # Cross-drive relative paths are unsupported on Windows (temp dir on
            # C: while the module lives on E:, for example). Fall back to the
            # absolute store path so local runs and tests can open it.
            location = path.as_posix()
    with Surreal("surrealkv://" + location) as db:
        db.use("think", "workspace")
        yield ThinkStore(db, initialize=initialize)


def canonical(value):
    return json.dumps(value, default=as_json, sort_keys=True, ensure_ascii=False).encode()


def export_id(graph, table, key):
    return RecordID(table, sha256(canonical([str(graph.id), table, str(key)])).hexdigest())


def graph_batches(store, table, graph):
    # The table name comes only from the entry/edge loops in export().
    after = None
    while True:
        sql = f"SELECT * FROM {table} WHERE graph = $graph"
        if after is not None:
            sql += " AND id > $after"
        batch = store.query(sql + " ORDER BY id LIMIT 8", graph=graph, after=after)
        if not batch:
            return
        yield batch
        after = batch[-1]["id"]


def snapshot_row(graph, table, source):
    original = str(source["id"].id)
    row = {**source, "id": export_id(graph, table, original), "graph": graph, "exported_from": original}
    if table == "edge":
        row["in"] = export_id(graph, "entry", row["in"].id)
        row["out"] = export_id(graph, "entry", row["out"].id)
    elif table == "chat" and row.get("entry"):
        row["entry"] = str(export_id(graph, "entry", row["entry"]).id)
    else:
        if row.get("run"):
            row["run"] = str(export_id(graph, "entry", row["run"]).id)
        for field in ("frontier", "evidence"):
            if field in row:
                row[field] = [str(export_id(graph, "entry", item).id) for item in row[field]]
        if row.get("process"):
            row["process"] = reasoning.remap(row["process"], lambda item: str(export_id(graph, "entry", item).id))
    return row


class ThinkRouter:
    def __init__(self, path, legacy):
        self.legacy = legacy
        self.runs = path.with_name("think-runs")

    @contextmanager
    def hosted(self):
        url = os.environ.get("THINK_HOSTED_URL", "")
        ns = os.environ.get("THINK_HOSTED_NS", "")
        database = os.environ.get("THINK_HOSTED_DB", "")
        password_file = os.environ.get("THINK_HOSTED_PASSWORD_FILE")
        token_file = os.environ.get("THINK_HOSTED_TOKEN_FILE")
        user = os.environ.get("THINK_HOSTED_USER", "")
        if not url.startswith(("ws://", "wss://")) or not ns or not database:
            raise ValueError("hosted Think requires a WebSocket URL, namespace and database")
        if token_file and not password_file:
            auth = Path(token_file).read_text(encoding="utf-8").strip()
            if not auth:
                raise ValueError("hosted Think token file is empty")
        elif password_file and user and not token_file:
            password = Path(password_file).read_text(encoding="utf-8").rstrip("\r\n")
            if not password:
                raise ValueError("hosted Think password file is empty")
            auth = dict(username=user, password=password, namespace=ns, database=database)
        else:
            raise ValueError("hosted Think requires one configured token or database user password")
        with Surreal(url, auth=auth) as db:
            db.use(ns, database)
            yield ThinkStore(db)

    @contextmanager
    def locate(self, value):
        graph = identifier("graph", value)
        run_path = self.runs / value / "run.skv"
        if run_path.exists():
            with embedded_store(run_path) as store:
                record = store.query("SELECT * FROM ONLY $id", id=graph)
                if not record:
                    raise ValueError("reasoning run does not exist")
                yield store, record, "run"
            return
        if self.legacy:
            record = self.legacy.query("SELECT * FROM ONLY $id", id=graph)
            if record:
                yield self.legacy, record, "legacy"
                return
        with self.hosted() as store:
            record = store.query("SELECT * FROM ONLY $id", id=graph)
            if not record:
                raise ValueError("graph does not exist")
            yield store, record, "hosted"

    def list_graphs(self, values):
        limit = bounded(values.get("limit"), 25, 100)
        storage = values.get("storage") or ""
        if storage not in {"", "hosted", "run", "legacy"}:
            raise ValueError("storage must be hosted, run or legacy")
        graphs = []
        if storage in {"", "run"} and self.runs.exists():
            for directory in self.runs.iterdir():
                if not re.fullmatch("[0-9a-f]{32}", directory.name):
                    continue
                catalog = directory / "graph.json"
                if catalog.exists():
                    graphs.append(json.loads(catalog.read_text(encoding="utf-8")))
                elif (directory / "run.skv").exists():
                    # A worker can stop after committing the run but before publishing its card.
                    with embedded_store(directory / "run.skv") as store:
                        record = store.query("SELECT * FROM ONLY $id", id=identifier("graph", directory.name))
                    if record:
                        self.save_run_card(directory, record)
                        graphs.append(record)
        if self.legacy and storage in {"", "legacy"}:
            graphs.extend({**graph, "storage": "legacy"}
                          for graph in self.legacy.dispatch("graph_list", {"limit": limit})["graphs"])
        if storage in {"", "hosted"}:
            with self.hosted() as store:
                graphs.extend({**graph, "storage": "hosted"}
                              for graph in store.dispatch("graph_list", {"limit": limit})["graphs"])
        graphs.sort(key=lambda graph: str(graph["created"]), reverse=True)
        return {"graphs": graphs[:limit]}

    @staticmethod
    def save_run_card(directory, record, updated=None):
        path = directory / "graph.json"
        card = {key: value for key, value in record.items() if key != "process"}
        state = record.get("process") or {}
        card["stage"] = state.get("stage")
        card["updated_at"] = updated or record["created"]
        pending = directory / "graph.json.tmp"
        try:
            pending.write_bytes(canonical(card))
            pending.replace(path)
        except OSError as exc:
            print(f"Think could not update run picker for {directory.name}: {exc.strerror}", file=sys.stderr)

    def import_evidence(self, store, graph, source_graph, ids):
        if not ids or not source_graph:
            return {}
        if not isinstance(ids, list) or len(ids) > 32:
            raise ValueError("evidence must contain up to 32 entry IDs")
        missing = []
        for item in dict.fromkeys(ids):
            prior = store and store.query("SELECT graph FROM ONLY $id", id=identifier("entry", item))
            if not prior:
                missing.append(item)
        if not missing:
            return {}
        with self.locate(source_graph) as (origin, source, storage):
            return {
                item: {**origin.entry(source["id"], item), "graph": graph, "captured_from": {
                    "graph": source_graph, "entry": item, "storage": storage,
                }}
                for item in missing
            }

    def start(self, values):
        mode = values.get("mode") or "graph-of-thoughts"
        if mode not in RUN_MODES:
            raise ValueError("mode must be graph-of-thoughts, tree-of-thoughts, sequential-thinking or react")
        title = required(values, "title")
        required(values, "text", 100_000)
        if values.get("parents"):
            raise ValueError("a start step does not have parents")
        method = values.get("method")
        depth = values.get("depth") or "micro"
        if method not in METHODS or depth not in {"adaptive", "micro", "focused", "full"}:
            raise ValueError("choose a method from think_methods and a supported depth")
        key = uuid4().hex
        graph = RecordID("graph", key)
        process = reasoning.start(mode, key, values)
        record = dict(id=graph, title=title, created=datetime.now(timezone.utc), storage="run",
                      mode=mode, method=method, depth=depth, process=process)
        source_graph = values.get("graph")
        if values.get("evidence") and not source_graph:
            raise ValueError("starting with evidence requires its source graph")
        if source_graph:
            with self.locate(source_graph):
                record["source_graph"] = source_graph
        evidence = self.import_evidence(None, graph, source_graph, values.get("evidence"))
        directory = self.runs / key
        directory.mkdir(parents=True)
        with embedded_store(directory / "run.skv", initialize=True) as store:
            metadata = {"sequence": 1, "policy": process["policy"]}
            if mode == "graph-of-thoughts":
                metadata["grounded"] = bool(process["grounded_frontier"])
            result = store.write(graph, values, "reason", "start", node=RecordID("entry", key),
                                 graph_record=record, evidence_records=evidence, metadata=metadata)
            saved = store.query("SELECT * FROM ONLY $id", id=graph)
        self.save_run_card(directory, saved)
        result.update(graph=key, run=key, mode=mode, process=process)
        result["state"] = {"stage": process["stage"], "allowed": process["allowed"]}
        if next_action := process.get("decision", {}).get("next"):
            result["state"]["next_action"] = next_action
        if source_graph:
            result["source_graph"] = source_graph
        return result

    def read_action(self, store, record, action):
        if not isinstance(action, dict) or action.get("operation") not in {"corpus_search", "document_read", "graph_read_node"}:
            raise ValueError("native ReAct action must be corpus_search, document_read or graph_read_node")
        operation = action["operation"]
        params = {key: action[key] for key in ("query", "kind", "limit", "offset", "id", "start") if key in action}
        if operation == "corpus_search":
            params["limit"] = bounded(params.get("limit"), 15, 20)
        source_graph = record.get("source_graph")
        if source_graph:
            with self.locate(source_graph) as (origin, source, _):
                output = origin.dispatch(operation, {**params, "graph": str(source["id"].id)})
        else:
            source_graph = str(record["id"].id)
            output = store.dispatch(operation, {**params, "graph": source_graph})
        if operation == "graph_read_node":
            output["entry"].pop("search_text", None)
        encoded = canonical(output)
        receipt = {"operation": operation, "source_graph": source_graph, "input": params,
                   "result_sha256": sha256(encoded).hexdigest(), "result_bytes": len(encoded)}
        if len(encoded) <= 64_000:
            receipt["result"] = output
        if operation == "corpus_search":
            summary = f"Retrieved {len(output['items'])} source records at offset {output['offset']}."
            receipt["hits"] = [{key: item[key] for key in ("id", "source", "version", "digest") if key in item}
                               for item in output["items"]]
            if "next_offset" in output:
                receipt["next_offset"] = output["next_offset"]
            selected = []
        elif operation == "document_read":
            summary = f"Read lines {output['start']}–{output['end']} from {output['title']}."
            receipt["source"] = {key: output[key] for key in ("id", "source", "digest", "start", "end")}
            selected = [str(output["id"].id)]
        else:
            entry = output["entry"]
            summary = f"Read {entry['kind']} record: {entry['title']}."
            receipt["source"] = {key: entry[key] for key in ("id", "source", "version", "digest") if key in entry}
            selected = [str(entry["id"].id)]
        return summary, receipt, selected

    def step(self, store, record, values, evidence):
        graph = record["id"]
        previous = record["process"]
        values = {**values, "parents": reasoning.parents_for(previous, values)}
        if "decision" in previous:
            # A supporting method applies only to its own step.
            values["method"] = values.get("method") or record["method"]
            values["depth"] = values.get("depth") or record["depth"]
        if len(values["parents"]) + len(values.get("evidence") or []) > 32:
            raise ValueError("a step accepts up to 32 parent and evidence links")
        parents = [store.entry(graph, item) for item in values["parents"]]
        if any(parent["family"] != "reason" or parent.get("run") != str(graph.id) for parent in parents):
            raise ValueError("reasoning parents must be steps from this run")
        kind = values["kind"]
        node = RecordID("entry", uuid4().hex)
        process, metadata, extra_links = reasoning.advance(previous, values, str(node.id), parents)
        prepared = store.prepare_entry(graph, values, "reason", kind, node=node, evidence_records=evidence,
                                       parent_records=parents, metadata=metadata, extra_links=extra_links)
        writes = [prepared]
        if "action" in values:
            if previous["mode"] != "react" or kind != "action":
                raise ValueError("native actions apply to ReAct action steps")
            summary, receipt, selected = self.read_action(store, record, values["action"])
            prepared["content"]["action"] = {key: receipt[key] for key in ("operation", "source_graph", "input")}
            evidence = {**evidence, **self.import_evidence(store, graph, record.get("source_graph"), selected)}
            observation = dict(kind="observation", title="Retrieval result", text=summary,
                               parents=[str(node.id)], evidence=selected, attempt={"outcome": "succeeded"})
            observed = RecordID("entry", uuid4().hex)
            action_record = {**prepared["content"], "id": node}
            process, fields, _ = reasoning.advance(process, observation, str(observed.id), [action_record])
            fields["receipt"] = receipt
            writes.append(store.prepare_entry(graph, observation, "reason", "observation", node=observed,
                                              parent_records=[action_record], evidence_records=evidence, metadata=fields))
        store.save_entries(graph, writes, evidence_records=evidence, process=process)
        self.save_run_card(self.runs / str(graph.id), {**record, "process": process}, writes[-1]["content"]["created"])
        result = {"entry": store.entry_summary(node), "process": process}
        if len(writes) > 1:
            result["observation"] = store.entry_summary(writes[-1]["id"])
        return result

    def export(self, source, record, storage):
        if storage == "hosted":
            raise ValueError("this graph is already hosted")
        source_graph = record["id"]
        digest = sha256(canonical([storage, record]))
        tables = ("entry", "edge", "chat")
        for table in tables:
            for batch in graph_batches(source, table, source_graph):
                for row in batch:
                    digest.update(canonical([table, row]))
        fingerprint = digest.hexdigest()
        graph = RecordID("graph", fingerprint)
        lineage = {"graph": str(source_graph.id), "storage": storage, "digest": fingerprint}
        exported = {**record, "id": graph, "storage": "hosted", "export": lineage}
        if record.get("process"):
            exported["process"] = reasoning.remap(record["process"], lambda item: str(export_id(graph, "entry", item).id))
        expected = {"entry": [], "edge": []}

        def export_batches():
            for table in tables:
                for batch in graph_batches(source, table, source_graph):
                    yield table, [snapshot_row(graph, table, row) for row in batch]

        with self.hosted() as destination:
            prior = destination.query("SELECT * FROM ONLY $id", id=graph)
            if prior and canonical(prior) != canonical(exported):
                raise ValueError("hosted graph differs from the selected source snapshot")
            transaction = nullcontext() if prior else destination.db.begin_transaction()
            with transaction as txn:
                if txn is not None:
                    txn.query("INSERT INTO graph $record", {"record": exported}).execute()
                for table, batch in export_batches():
                    if txn is not None:
                        sql = "INSERT INTO entry $rows" if table == "entry" else "INSERT RELATION INTO edge $rows"
                        txn.query(sql, {"rows": batch}).execute()
                    expected[table].append({str(row["id"].id): sha256(canonical(row)).hexdigest() for row in batch})
            readback = destination.query("SELECT * FROM ONLY $id", id=graph)
            if canonical(readback) != canonical(exported):
                raise ValueError("unable to verify the exported graph record")
            for table, batches in expected.items():
                for checksums in batches:
                    rows = destination.query("SELECT * FROM $ids", ids=[RecordID(table, key) for key in checksums])
                    if {str(row["id"].id): sha256(canonical(row)).hexdigest() for row in rows} != checksums:
                        raise ValueError(f"unable to verify exported {table} records")
        return {"graph": readback, "source_graph": source_graph, "digest": fingerprint,
                "entry_count": sum(map(len, expected["entry"])), "edge_count": sum(map(len, expected["edge"]))}

    def dispatch(self, operation, values):
        if operation == "ready":
            return {"engine": self.legacy.engine if self.legacy else None}
        if operation == "graph_list":
            return self.list_graphs(values)
        if operation == "graph_create":
            with self.hosted() as store:
                return store.dispatch(operation, values)
        if operation == "think_step" and values.get("kind") == "start":
            return self.start(values)
        with self.locate(values.get("graph")) as (store, record, storage):
            if operation == "graph_export":
                return self.export(store, record, storage)
            if operation in {"memory_write", "graph_revise_node"} and storage != "hosted":
                raise ValueError("select a hosted graph for this operation")
            if operation in {"think_step", "think_checkpoint"} and storage != "run":
                raise ValueError("use the graph ID returned from think_step start")
            if storage == "legacy" and operation in {"corpus_ingest", "graph_write_node", "graph_link", "document_write"}:
                raise ValueError("export the legacy graph before adding records")
            evidence = None
            if storage == "run" and operation in {"think_checkpoint", "think_resume"}:
                run_id = str(record["id"].id)
                if operation == "think_resume" and not values.get("run"):
                    values = {**values, "run": run_id}
                if values.get("run") != run_id:
                    raise ValueError("run ID must match the selected reasoning graph")
            if storage == "run" and operation in {"think_step", "think_checkpoint"}:
                evidence = self.import_evidence(store, record["id"], record.get("source_graph"), values.get("evidence"))
            process = record.get("process")
            if process and operation == "think_step":
                return self.step(store, record, values, evidence)
            if operation == "think_step" and (values.get("todos") or values.get("attempt")):
                raise ValueError("structured work tracking is available on runs started with the current Think runtime")
            if process and operation == "think_checkpoint":
                result = store.checkpoint(record["id"], values, evidence, process)
                self.save_run_card(self.runs / str(record["id"].id), record, result["checkpoint"]["created"])
                return result
            if process and operation == "think_resume":
                return store.resume(record["id"], values, process)
            result = store.dispatch(operation, values, evidence)
            if operation == "graph_read":
                result["graph"]["storage"] = storage
                if process:
                    result["process"] = process
                if storage == "run" and not values.get("offset") and not values.get("edge_offset"):
                    rows = store.query("SELECT created FROM entry WHERE graph = $graph ORDER BY created DESC LIMIT 1",
                                       graph=record["id"])
                    updated = rows[0]["created"] if rows else record["created"]
                    result["graph"]["stage"] = (process or {}).get("stage")
                    result["graph"]["updated_at"] = updated
                    self.save_run_card(self.runs / str(record["id"].id), record, updated)
            return result


def main():
    path = Path(sys.argv[1])
    if not path.is_absolute():
        raise ValueError("datastore path must be absolute")
    if path.exists():
        with embedded_store(path) as legacy:
            serve(ThinkRouter(path, legacy))
    else:
        serve(ThinkRouter(path, None))


def serve(store):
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
