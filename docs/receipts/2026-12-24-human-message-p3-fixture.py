"""Recorded synthetic SQL acceptance harness, not a production or routine CI job.

Execute only on an approved isolated Docker host with the pinned local image.
Loads exact checked-in schema and source functions, no production data or keys.
The standard-library HTTP bindings adapt SDK record/datetime values for this fixture.
"""

import base64
import contextlib
import importlib
import json
import pathlib
import secrets
import socket
import subprocess
import sys
import time
import types
import urllib.request
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

ROOT = pathlib.Path(__file__).resolve().parents[2] / "modules/Probata/probata"
SCHEMA = ROOT / "sql/surreal/analysis-main/database/schema"
IMAGE = "surrealdb/surrealdb@sha256:6fab040facf541eeb5bb69a4cb5b4d0cf5f0b65e1083b2bcc766ca5c11a3f918"
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
name = "human-review-fixture-" + secrets.token_hex(4)
password = secrets.token_hex(20)
base = f"http://127.0.0.1:{port}"
auth = "Basic " + base64.b64encode(("fixture:" + password).encode()).decode()


class Raw(str):
    def __new__(cls, text, expr):
        obj = str.__new__(cls, text)
        obj.expr = expr
        return obj


def lit(x):
    if isinstance(x, Raw):
        return x.expr
    if x is None:
        return "NONE"
    if isinstance(x, bool):
        return str(x).lower()
    if isinstance(x, (int, float)):
        return str(x)
    if isinstance(x, str):
        return json.dumps(x, ensure_ascii=False)
    if isinstance(x, list):
        return "[" + ",".join(map(lit, x)) + "]"
    if isinstance(x, dict):
        return "{" + ",".join(lit(k) + ":" + lit(v) for k, v in x.items()) + "}"
    raise TypeError(type(x))


def record_id(table, key):
    return Raw(
        table + ":" + str(key), "type::record(" + lit(table) + "," + lit(key) + ")"
    )


def datetime_value(value):
    value = value.isoformat() if isinstance(value, datetime) else value
    return (
        Raw(value, "type::datetime(" + lit(value) + ")") if value is not None else None
    )


def ref(store, item, revision):
    namespace, database = store.split("/")
    return {
        "namespace": namespace,
        "database": database,
        "item_id": str(item),
        "revision_id": str(revision),
    }


class Response:
    def __init__(self, value):
        self.value = value

    def first(self):
        return self.value


class DB:
    def query(self, sql, bindings=None):
        prefix = "".join(
            "LET $" + k + " = " + lit(v) + ";\n" for k, v in (bindings or {}).items()
        )
        req = urllib.request.Request(
            base + "/sql",
            data=(prefix + sql).encode(),
            headers={
                "Authorization": auth,
                "Accept": "application/json",
                "Content-Type": "text/plain",
                "Surreal-NS": "fixture",
                "Surreal-DB": "fixture",
            },
        )
        with urllib.request.urlopen(req, timeout=40) as response:
            result = json.load(response)
        errors = [row["result"] for row in result if row.get("status") != "OK"]
        if errors:
            raise ValueError("SQL transaction rejected: " + str(errors[0])[:350])
        return Response(result[-1]["result"] if result else None)


db = DB()


def _checked_query(db, sql, params):
    return db.query(sql, params).first()


def analysis_connection(**kw):
    return contextlib.nullcontext(db)


def _blocked(*args, **kwargs):
    raise AssertionError(
        "The synthetic fixture cannot contact production services or model providers"
    )


def _module(name, **members):
    mod = types.ModuleType(name)
    mod.__dict__.update(members)
    sys.modules[name] = mod
    parent, _, child = name.rpartition(".")
    if parent in sys.modules:
        setattr(sys.modules[parent], child, mod)
    return mod


def load_fixture_modules():
    # Normal imports of the exact source. The manual host only needs the Python standard library.
    # Transport, SDK binding and model dependencies are isolated to this fixture process.
    sys.path.insert(0, str(ROOT))
    for name in (
        "server",
        "server.analysis",
        "server.case_management",
        "server.temporal",
        "server.core",
    ):
        mod = _module(name)
        mod.__path__ = [str(ROOT.joinpath(*name.split(".")))]
    _module("httpx")
    _module(
        "server.analysis.chat_claim_snapshot",
        SnapshotUnavailable=RuntimeError,
        cache_enabled=_blocked,
        read_snapshot=_blocked,
    )
    _module(
        "server.analysis.surreal_client",
        load_analysis_db_config=_blocked,
        open_analysis_sdk=_blocked,
    )
    _module(
        "server.temporal.package_analysis_projection",
        _checked_query=_checked_query,
        datetime_value=datetime_value,
        record_id=record_id,
        ref=ref,
    )
    _module(
        "server.analysis.message_discourse",
        DISCOURSE_RECIPE="fixture",
        DiscourseReceipt=object,
        pin_discourse_run=_blocked,
    )
    _module(
        "server.analysis.message_sentiment", Selection=object, read_selection=_blocked
    )
    _module("server.core.llm", chat=_blocked)
    _module(
        "server.case_management.service", get_matter=lambda i: SimpleNamespace(id=i)
    )
    chat = importlib.import_module("server.analysis.chat_claim_runs")
    stretch = importlib.import_module("server.analysis.message_stretch_review")
    extraction = importlib.import_module("server.analysis.human_message_extraction")
    review = importlib.import_module("server.analysis.human_message_review")
    actual_read = stretch._read_turns

    def read_turns(db, ids):
        rows = actual_read(db, ids)
        for row in rows:
            row["id"] = Raw(row["id"], "type::record(" + lit(row["id"]) + ")")
        return rows

    review.analysis_connection = analysis_connection
    review._read_turns = read_turns
    review.preview_message_readings = fictional_pack
    return {
        "RECIPE": extraction.RECIPE,
        "_reading": extraction._reading,
        "prepare_preview": review.prepare_preview,
        "preview_activity": review.preview_activity,
        "stage_preview": review.stage_preview,
        "typed_message_publication": review.typed_message_publication,
        "PUBLISH_DECISION": chat.PUBLISH_DECISION,
    }


def fictional_pack(turns, tasks):
    span = [0, 0, len(turns[0]["body"])]
    shared = {
        "speaker": "turn_author",
        "subject": "unspecified",
        "recipient": "unspecified",
        "knowledge_basis": "firsthand",
        "uncertainty": "explicit",
        "qualifiers": [],
        "times": [
            {
                "source": [0, 18, 27],
                "clock": "occurrence",
                "precision": "relative",
                "relative_to": None,
            }
        ],
    }
    return {
        "recipe": E["RECIPE"],
        "status": "preview",
        "issues": [],
        "model_calls": 0,
        "candidates": [
            E["_reading"](turns, {**shared, "form": form, "unit": [*span, reading]})
            for form, reading in [
                ("observation", "observation"),
                ("claimed_event", "event_candidate"),
            ]
        ],
    }


def count(table):
    return db.query("SELECT VALUE count() FROM " + table + " GROUP ALL;").first() or []


def n(table):
    return (count(table) or [0])[0]


def attempt(label, fn):
    try:
        fn()
    except ValueError as e:
        print(label, "rejected", str(e)[:220])
        return
    raise AssertionError(label + " unexpectedly succeeded")


if __name__ == "__main__":
    E = load_fixture_modules()
    mem = (
        int(
            next(
                line
                for line in pathlib.Path("/proc/meminfo").read_text().splitlines()
                if line.startswith("MemAvailable:")
            ).split()[1]
        )
        // 1024
    )
    assert mem >= 4000, mem
    try:
        subprocess.run(
            [
                "sudo",
                "docker",
                "run",
                "-d",
                "--rm",
                "--name",
                name,
                "--network",
                "host",
                "--memory",
                "512m",
                "--memory-swap",
                "512m",
                "--cpus",
                "1",
                "--pids-limit",
                "128",
                "--no-healthcheck",
                "-e",
                "SURREAL_HNSW_CACHE_SIZE=33554432",
                "-e",
                "SURREAL_DISKANN_CACHE_SIZE=33554432",
                IMAGE,
                "start",
                "--log",
                "error",
                "--bind",
                f"127.0.0.1:{port}",
                "--user",
                "fixture",
                "--pass",
                password,
                "memory",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        for _ in range(60):
            try:
                with urllib.request.urlopen(base + "/version", timeout=1) as r:
                    version = r.read().decode()
                    break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError("fixture did not start")
        assert "4.1.5" in version
        print("exact server", version, flush=True)
        db.query("DEFINE NAMESPACE fixture; USE NS fixture; DEFINE DATABASE fixture;")
        for filename in ["00_types.surql", "01_analyzers.surql"]:
            db.query((SCHEMA / filename).read_text())
        for filename in [
            "person",
            "thread",
            "run",
            "sms_raw",
            "message",
            "processing_run",
            "analysis_candidate",
            "review_decision",
            "knowledge_snapshot",
            "item_revision",
            "claim",
            "event",
            "mentions",
            "describes",
            "evidence_relation",
            "contradicts_candidate",
        ]:
            db.query((SCHEMA / "tables" / (filename + ".surql")).read_text())
        print("canonical exact narrow schema loaded", flush=True)
        db.query(
            'CREATE person:test1 SET name="Fixture One", ref_rev=1; CREATE person:test2 SET name="Fixture Two", ref_rev=1; CREATE thread:fixture SET platform="sms", conversation_key="fixture", is_group=false; CREATE sms_raw:test1 SET body="I saw the meeting yesterday.", source_b2_version_id="fixture-v1"; CREATE sms_raw:test2 SET body="Alex called later.", source_b2_version_id="fixture-v1"; CREATE message:test1 CONTENT {body:"I saw the meeting yesterday.", date:d"2026-01-01T13:01:00Z", direction:"sent", kind:"sms", platform:"sms", sender:person:test1, recipients:[person:test2], thread:thread:fixture, raw:sms_raw:test1}; CREATE message:test2 CONTENT {body:"Alex called later.", date:d"2026-01-01T13:02:00Z", direction:"received", kind:"sms", platform:"sms", sender:person:test2, recipients:[person:test1], thread:thread:fixture, raw:sms_raw:test2};'
        )
        req = E["prepare_preview"](
            ["message:test1", "message:test2"],
            UUID("7d2af027-de3e-48fd-940f-68f12264e152"),
            "fixture-owner",
            {"extraction": {"model": "fixture", "provider": "fixture"}},
        )
        receipt = E["preview_activity"](req)
        assert n("analysis_candidate") == 0
        print("preview no durable candidate", flush=True)
        ids = [r["preview_id"] for r in receipt["candidates"]]
        attempt("missing owner gate", lambda: E["stage_preview"](receipt, ids, ""))
        assert n("analysis_candidate") == 0
        keys = E["stage_preview"](receipt, ids, "fixture-owner")
        assert keys == E["stage_preview"](receipt, list(reversed(ids)), "fixture-owner")
        assert (
            n("analysis_candidate") == 2
            and n("processing_run") == 1
            and n("claim") == 0
            and n("event") == 0
        )
        print(
            "2 pending candidates; repeat stage one batch, zero canonical rows",
            flush=True,
        )
        rows = {}
        for cid in keys:
            r = db.query(
                "SELECT * FROM ONLY $candidate",
                {"candidate": record_id("analysis_candidate", cid)},
            ).first()
            # SDK returns typed record IDs; HTTP serializes these as strings, wrap the referenced anchors.
            for anchor in r["anchors"]:
                anchor["source"] = Raw(
                    anchor["source"], "type::record(" + lit(anchor["source"]) + ")"
                )
            rows[r["candidate_type"]] = (cid, r)

        def publication(kind, edit, decision_key, stale=False):
            cid, row = rows[kind]
            candidate = record_id("analysis_candidate", cid)
            moment = datetime.now(UTC)
            decision = record_id("review_decision", decision_key)
            target = E["typed_message_publication"](row, cid, moment, decision, edit)
            pins = [dict(pin) for pin in row["payload"]["message_pins"]]
            if stale:
                pins[0]["revision"] = "bad-fixture-pin"
            action = {
                "target": candidate,
                "target_field": "disposition",
                "verdict": "correct" if edit else "keep",
                "candidate_disposition": "modify_to_keep" if edit else "keep",
                "surface": "P3",
                "request_key": decision_key,
                "decided_by": "fixture-owner",
                "decided_at": datetime_value(moment),
                "decided_value": {"v": {"action": "edit" if edit else "accept"}},
            }
            bindings = {
                "candidate": candidate,
                "decision": decision,
                "action": action,
                "status": "edited" if edit else "accepted",
                "message_pins": pins,
                "edit": {"statement": edit} if edit else None,
                "revision_cause": "correction" if edit else "review",
                **target,
            }
            db.query(E["PUBLISH_DECISION"], bindings)

        attempt(
            "P3 stale PIN transaction rollback",
            lambda: publication("assertion", None, "stale", True),
        )
        assert (
            n("claim") == 0
            and n("review_decision") == 0
            and n("item_revision") == 0
            and n("knowledge_snapshot") == 0
        )
        print(
            "stale-pin rollback: zero decisions, revisions, canonical rows", flush=True
        )
        publication("assertion", None, "claim-keep")
        publication("assertion", None, "claim-keep")
        publication(
            "event_candidate", "Reviewed attributed event account", "event-edit"
        )
        publication(
            "event_candidate", "Reviewed attributed event account", "event-edit"
        )
        assert (
            n("claim") == 1
            and n("event") == 1
            and n("review_decision") == 2
            and n("item_revision") == 3
            and n("knowledge_snapshot") == 2
        )
        c = db.query("SELECT quote,stance,occurred,said_at FROM claim;").first()[0]
        e = db.query(
            "SELECT description,resolution_state,occurred,rev FROM event;"
        ).first()[0]
        assert (
            c["quote"] == "I saw the meeting yesterday."
            and c["stance"] == "uncertain"
            and c["occurred"]["precision"] == "unknown"
            and c["said_at"]
        )
        assert (
            e["description"] == "Reviewed attributed event account"
            and e["resolution_state"] == "unresolved"
            and e["occurred"]["precision"] == "unknown"
            and e["rev"] == 2
        )
        assert n("evidence_relation") == 0 and n("contradicts_candidate") == 0
        print(
            "PASS claim/event P3 physical commit, 2 decisions/3 revisions/2 snapshots, repeated commands idempotent, unsupported edges zero",
            flush=True,
        )
    finally:
        subprocess.run(
            ["sudo", "docker", "rm", "-f", name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        print("fixture removed", flush=True)
