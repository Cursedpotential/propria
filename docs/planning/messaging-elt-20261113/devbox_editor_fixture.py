"""Run the actual reader router over a persistent synthetic devbox database.

Inputs: explicit task directory. Outputs: loopback-only test app. Effects: test
records in the existing devbox only; no production connections, corpus or login.
"""

import json
import os
import importlib.util
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from surrealdb import AsyncSurreal, RecordID

from casebible_index.context import ContextBatch, ContextStore
from casebible_index.investigation import context_reader, message_review
from casebible_index.investigation.unit_catalog import SCOPE, identity

MATTER = "message-review-fixture"
PINS = {"unit_id": "message-review-fixture", "occurrence_id": "fixture-phone-a",
        "version_id": "fixture-export-v1", "generation_id": "parse-1"}
RECORDS = [
    {"native_id": f"sms:{i}", "ordinal": i, "kind": "sms", "content": body,
     "locator": {"kind": "sbv_source_position", "source_pos": f"sms:{i}", "parser_version": "1"},
     "native": {"sbv_record": {"Sender": sender, "Recipients": [{"Identity": recipient}],
                               "Metadata": {"type": direction}, "Raw": "<sms fixture='true'/>"}}}
    for i, (body, sender, recipient, direction) in enumerate([
        ("Can we meet at six?", "Fixture sender", "Fixture recipient", "1"),
        ("Yes, six works.", "Fixture recipient", "Fixture sender", "2"),
    ])
]


@asynccontextmanager
async def lifespan(app):
    """Initialize explicit synthetic source pins and wire the production reader to a real engine."""
    async with AsyncSurreal("surrealkv://" + os.environ["EDITOR_FIXTURE_ROOT"] + "/browser-db") as db:
        store = ContextStore(db)
        await store.initialize_schema()
        await store._query(message_review.SCHEMA)
        await store._query("DEFINE TABLE IF NOT EXISTS context_source_annotation SCHEMALESS;")
        await store._query("DEFINE TABLE IF NOT EXISTS context_unit_catalog SCHEMALESS;")
        source = {"matter_id": MATTER, **{k: v for k, v in PINS.items() if k != "generation_id"},
                  "source_ref": "b2://fixture/phone.xml", "source_kind": "human_messaging",
                  "attribution": "first_party", "metadata": {"title": "Message editor · synthetic devbox fixture"}}
        await store.ingest_batch(ContextBatch(source=source, generation={"generation_id": "parse-1",
                               "parser_id": "fixture", "parser_version": "1"}, records=RECORDS))
        await store._query("UPSERT ONLY $id CONTENT $row;", {
            "id": RecordID("context_unit_catalog", identity([SCOPE, MATTER, PINS["unit_id"]])),
            "row": {"revision": 1, "payload_json": json.dumps({"versions": {"fixture": {"selection": PINS}}})},
        })

        @asynccontextmanager
        async def session(subject):
            yield store, None, None

        context_reader.graph_session = session
        yield


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def fixture_identity(request: Request, call_next):
    """Configure a loopback fixture actor, never a production authentication substitute."""
    request.state.subject_uid = "fixture-operator"
    request.scope["headers"] += [(b"x-propria-subject", b"fixture-operator"),
                                (b"x-propria-matter-id", MATTER.encode())]
    return await call_next(request)


spec = importlib.util.spec_from_file_location("fixture_intake_mount", os.environ["EDITOR_FIXTURE_ROOT"] + "/modules/Probata/probata/server/intake/mount.py")
mount = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mount)
mount.BROWSER_ALIASES = tuple(alias for alias in mount.BROWSER_ALIASES if alias[2].startswith("/api/context-reader/"))
mount._add_browser_aliases(app, [context_reader.router])

app.mount("/", StaticFiles(directory=os.environ["EDITOR_FIXTURE_ROOT"] + "/fixture-dist", html=True), name="synthetic-reader")
