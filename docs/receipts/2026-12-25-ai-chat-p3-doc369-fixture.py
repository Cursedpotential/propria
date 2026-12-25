"""Isolated SurrealDB 4.1.5 schema & P3 publication fixture for DOC-369 AI Chats.

Execute only on an approved host with the cached surrealdb/surrealdb:v4.1.5 image
and sufficient available memory. Loads exact checked-in analysis/main DDL and runs
chat_claim_runs + claim_assessment transactions against a loopback memory instance.
"""

from __future__ import annotations

import base64
import contextlib
import json
import pathlib
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from uuid import UUID

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
PROBATA = REPO_ROOT / "modules/Probata/probata"
SCHEMA = PROBATA / "sql/surreal/analysis-main/database/schema"
IMAGE = "surrealdb/surrealdb@sha256:6fab040facf541eeb5bb69a4cb5b4d0cf5f0b65e1083b2bcc766ca5c11a3f918"

if str(PROBATA) not in sys.path:
    sys.path.insert(0, str(PROBATA))


def _check_mem_available_mib() -> int:
    with open("/proc/meminfo", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    raise RuntimeError("Cannot read MemAvailable")


class Raw(str):
    def __new__(cls, text, expr):
        obj = str.__new__(cls, text)
        obj.expr = expr
        return obj

    @property
    def id(self) -> str:
        return self.split(":", 1)[1] if ":" in self else str(self)


def _wrap_ids(val):
    if isinstance(val, list):
        return [_wrap_ids(item) for item in val]
    if isinstance(val, dict):
        out = {}
        for k, v in val.items():
            if k == "id" and isinstance(v, str) and ":" in v and not v.startswith(("http://", "https://")):
                table, key = v.split(":", 1)
                out[k] = record_id(table, key)
            else:
                out[k] = _wrap_ids(v)
        return out
    return val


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
    return Raw(f"{table}:{key}", f"type::record({lit(table)},{lit(key)})")


def datetime_value(value):
    value = value.isoformat() if isinstance(value, datetime) else value
    return Raw(value, f"type::datetime({lit(value)})") if value is not None else None


def ref(store, item, revision):
    ns, db_name = store.split("/")
    return {"namespace": ns, "database": db_name, "item_id": str(item), "revision_id": str(revision)}


class Response:
    def __init__(self, value):
        self.value = value

    def first(self):
        return self.value


class DB:
    def __init__(self, base: str, auth: str):
        self.base = base
        self.auth = auth

    def query(self, sql, bindings=None):
        prefix = "".join(f"LET ${k} = {lit(v)};\n" for k, v in (bindings or {}).items())
        req = urllib.request.Request(
            self.base + "/sql",
            data=(prefix + sql).encode("utf-8"),
            headers={
                "Authorization": self.auth,
                "Accept": "application/json",
                "Content-Type": "text/plain",
                "Surreal-NS": "analysis",
                "Surreal-DB": "main",
            },
        )
        with urllib.request.urlopen(req, timeout=40) as resp:
            result = json.load(resp)
        errors = [row["result"] for row in result if row.get("status") != "OK"]
        if errors:
            root_errors = [err for err in errors if "failed transaction" not in str(err)] or errors
            raise ValueError("SQL transaction rejected: " + str(root_errors[0])[:400])
        return Response(_wrap_ids(result[-1]["result"]) if result else None)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _load_schema(db: DB) -> None:
    db.query("DEFINE NAMESPACE IF NOT EXISTS analysis; DEFINE DATABASE IF NOT EXISTS main;")
    for fname in ("00_types.surql", "01_analyzers.surql", "02_functions.surql"):
        db.query((SCHEMA / fname).read_text(encoding="utf-8"))
    tables = [
        "person", "identifier", "analysis_candidate", "processing_run", "review_decision",
        "knowledge_snapshot", "item_revision", "claim", "proposition", "event",
        "recollection", "question", "lead", "interpretation", "theory", "strategy",
        "condition", "assessment", "draft_work", "draft_revision", "case_law_reference",
        "event_reconciliation", "mentions", "said_by", "describes", "participated_in",
        "assesses", "same_event_as", "evidence_relation",
    ]
    for tname in tables:
        db.query((SCHEMA / "tables" / f"{tname}.surql").read_text(encoding="utf-8"))


def main() -> None:
    avail_mib = _check_mem_available_mib()
    if avail_mib < 2048:
        raise RuntimeError(f"Insufficient host memory for fixture ({avail_mib} MiB available; need >= 2048 MiB)")

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    cname = "doc369-surreal-fixture-" + secrets.token_hex(4)
    password = secrets.token_hex(20)
    base = f"http://127.0.0.1:{port}"
    auth = "Basic " + base64.b64encode(("fixture:" + password).encode()).decode()

    subprocess.run(
        [
            "docker", "run", "-d", "--rm", "--name", cname,
            "--memory", "512m", "--cpus", "1",
            "-p", f"127.0.0.1:{port}:8000",
            IMAGE, "start", "--user", "fixture", "--pass", password, "memory",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    try:
        for _ in range(40):
            try:
                with urllib.request.urlopen(base + "/health", timeout=2) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("SurrealDB fixture did not become healthy")

        db = DB(base, auth)
        _load_schema(db)

        # Patch runtime SDK helpers to use our real SurrealDB 4.1.5 HTTP instance
        from server.analysis import chat_claim_runs as runs
        from server.analysis import claim_assessment as assess

        for mod in (runs, assess):
            mod.record_id = record_id
            mod.datetime_value = datetime_value
            mod.ref = ref
            mod._checked_query = lambda d, sql, params: d.query(sql, params).first()
            mod.analysis_connection = lambda **kw: contextlib.nullcontext(db)

        # Seed approved synthetic persons
        db.query(
            """
            CREATE person:p_alice CONTENT {
                name: 'Alice', canonical_name: 'Alice Witness', short_name: 'Alice',
                review_status: 'approved', requires_human_review: false, retired: false,
                merged_into: NONE, ref_rev: 2
            };
            CREATE person:p_bob CONTENT {
                name: 'Bob', canonical_name: 'Bob Requester', short_name: 'Bob',
                review_status: 'approved', requires_human_review: false, retired: false,
                merged_into: NONE, ref_rev: 3
            };
            """
        )

        # Build opened synthetic mixed-turn conversation
        human_claim_text = "About two weeks before today, Bob saw Alice take the bag from Oak Clinic."
        human_rec_text = "I remember seeing the receipt earlier."
        asst_draft = (
            "```markdown\nMOTION BRIEF\nSee Marbury v. Madison, 5 U.S. 137 (1803) and MCL 722.27a.\n```"
        )
        asst_strategy = "Strategy: file a motion requesting parenting time enforcement."
        asst_vuln = "Vulnerability: notice delivery timing may be disputed."
        asst_theory = "Theory: pattern of unilateral schedule interference."
        asst_cond = "Condition: provided that the existing court order remains active."
        asst_text = f"{asst_draft}\n\n{asst_strategy}\n\n{asst_vuln}\n\n{asst_theory}\n\n{asst_cond}"

        pieces = [
            {
                "conversation_id": "conv_fix", "turn_id": "t_1", "field_pointer": "/chat_messages/0/text",
                "turn": 1, "role": "user", "text": human_claim_text, "start": 0, "end": len(human_claim_text),
                "turn_start": 0, "turn_end": len(human_claim_text), "time": {"said_at": "2025-03-01T12:00:00-05:00"},
            },
            {
                "conversation_id": "conv_fix", "turn_id": "t_1b", "field_pointer": "/chat_messages/1/text",
                "turn": 2, "role": "user", "text": human_rec_text, "start": 0, "end": len(human_rec_text),
                "turn_start": 0, "turn_end": len(human_rec_text), "time": {"said_at": "2025-03-01T12:00:30-05:00"},
            },
            {
                "conversation_id": "conv_fix", "turn_id": "t_2", "field_pointer": "/chat_messages/2/text",
                "turn": 3, "role": "assistant", "text": asst_text, "start": 0, "end": len(asst_text),
                "turn_start": 0, "turn_end": len(asst_text), "time": {"said_at": "2025-03-01T12:01:00-05:00"},
            },
        ]
        pin = {
            "package_id": "pkg_fixture1",
            "occurrence_id": "occ_fix1",
            "version_id": "ver_fix1",
            "archive_member": "conversations.json",
            "generation_id": "gen_fix1",
            "plan_ref": "plan_fix1",
            "plan_revision": 1,
            "plan_digest": "f" * 64,
            "chunk_id": "chk_fix1",
            "spans": [{"conversation_id": "conv_fix", "turn_id": "t_1", "field_pointer": "/chat_messages/0/text", "start": 0, "end": len(human_claim_text)}],
            "scope": {},
        }
        opened = {
            "source": {k: v for k, v in pin.items() if k not in {"chunk_id", "spans", "scope"}},
            "pieces": pieces,
            "neighbors": [],
            "export_sha256": "a" * 64,
            "matter_id": "matter-fixture",
            "container_id": "container-fixture",
        }
        run_id = runs.run_key(pin, runs.RECIPE)
        params = {
            "citation": pin,
            "run_id": run_id,
            "recipe": runs.RECIPE,
            "read_chat_units": {
                "pin": runs._fingerprint(opened),
                "units": [[0, 0, len(human_claim_text), "assertion"]],
            },
            "find_chat_omissions": {
                "extra": [
                    [0, 0, len(human_claim_text), "event_candidate"],
                    [1, 0, len(human_rec_text), "recollection"],
                ],
                "mentions": [
                    [0, human_claim_text.index("Bob"), human_claim_text.index("Bob") + 3, "PERSON"],
                    [0, human_claim_text.index("Alice"), human_claim_text.index("Alice") + 5, "PERSON"],
                ],
            },
        }
        runs._open_extraction_source = lambda _p: opened
        assess.reopen_source = lambda cit: {
            **opened,
            "pieces": [
                {**p, "text": p["text"][s["start"]:s["end"]], "start": s["start"], "end": s["end"]}
                for s in cit["spans"]
                for p in pieces
                if p["turn_id"] == s["turn_id"]
            ],
        }

        receipt = runs.extract_approved_chat_claims(params, connection=db)
        assert receipt["coverage_outcome"] == "completed"
        assert receipt["candidates"] >= 7

        # Inspect staged candidates by type
        cands = db.query("SELECT * FROM analysis_candidate;").first()
        by_type = {c["candidate_type"]: c for c in cands}
        assert {"assertion", "event_candidate", "recollection", "draft_work", "strategy", "assessment", "theory", "condition"} <= set(by_type)

        # Attach owner person_reviews: Bob as speaker on assertion, Alice as actor on event_candidate
        b_start = human_claim_text.index("Bob")
        b_end = b_start + 3
        a_start = human_claim_text.index("Alice")
        a_end = a_start + 5
        claim_cid = str(by_type["assertion"]["id"]).split(":", 1)[1]
        event_cid = str(by_type["event_candidate"]["id"]).split(":", 1)[1]

        db.query(
            "UPDATE $cid SET payload.person_reviews = $revs;",
            {
                "cid": record_id("analysis_candidate", claim_cid),
                "revs": [
                    {"start": b_start, "end": b_end, "choice": "link", "person_id": "p_bob", "selected": {"revision": 3}, "spelling": "Bob", "role": "speaker"},
                    {"start": a_start, "end": a_end, "choice": "link", "person_id": "p_alice", "selected": {"revision": 2}, "spelling": "Alice", "role": "incidental"},
                ],
            },
        )
        db.query(
            "UPDATE $cid SET payload.person_reviews = $revs;",
            {
                "cid": record_id("analysis_candidate", event_cid),
                "revs": [
                    {"start": b_start, "end": b_end, "choice": "link", "person_id": "p_bob", "selected": {"revision": 3}, "spelling": "Bob", "role": "incidental"},
                    {"start": a_start, "end": a_end, "choice": "link", "person_id": "p_alice", "selected": {"revision": 2}, "spelling": "Alice", "role": "actor"},
                ],
            },
        )

        # 1. Accept assertion -> claim + mentions (2 reviewed) + said_by (1: Bob as speaker)
        claim_cmd = {"body": {"request_key": str(UUID(int=1)), "action": "accept"}, "owner": "fixture_owner", "time": datetime.now(UTC).isoformat()}
        assess._apply_decision(claim_cid, claim_cmd)
        assess._apply_decision(claim_cid, claim_cmd)  # idempotent replay

        # 2. Edit event_candidate -> event rev=2 + prior rev=1 + participated_in (1: Alice actor ONLY; Bob incidental excluded) + describes (proposed)
        event_cmd = {"body": {"request_key": str(UUID(int=2)), "action": "edit", "edited": "Edited event description"}, "owner": "fixture_owner", "time": datetime.now(UTC).isoformat()}
        assess._apply_decision(event_cid, event_cmd)

        # 3. Accept draft_work -> draft_work + case_law_reference rows (unverified)
        draft_cid = str(by_type["draft_work"]["id"]).split(":", 1)[1]
        assess._apply_decision(draft_cid, {"body": {"request_key": str(UUID(int=3)), "action": "accept"}, "owner": "fixture_owner", "time": datetime.now(UTC).isoformat()})

        # 4. Accept strategy, theory, condition, assessment (targeting published claim)
        claim_row = db.query("SELECT VALUE published_target FROM ONLY $id;", {"id": record_id("analysis_candidate", claim_cid)}).first()
        assess_cid = str(by_type["assessment"]["id"]).split(":", 1)[1]
        db.query("UPDATE $cid SET payload.work_product.assessment_target = $tgt;", {"cid": record_id("analysis_candidate", assess_cid), "tgt": str(claim_row)})
        for idx, k in enumerate(("strategy", "theory", "condition", "assessment"), 4):
            cid = str(by_type[k]["id"]).split(":", 1)[1]
            assess._apply_decision(cid, {"body": {"request_key": str(UUID(int=idx)), "action": "accept"}, "owner": "fixture_owner", "time": datetime.now(UTC).isoformat()})

        # 5. Reject recollection -> zero canonical recollection published
        rec_cid = str(by_type["recollection"]["id"]).split(":", 1)[1]
        assess._apply_decision(rec_cid, {"body": {"request_key": str(UUID(int=8)), "action": "reject", "note": "Reject test"}, "owner": "fixture_owner", "time": datetime.now(UTC).isoformat()})

        # 6. Defer question -> zero canonical question published
        if "question" in by_type:
            q_cid = str(by_type["question"]["id"]).split(":", 1)[1]
            assess._apply_decision(q_cid, {"body": {"request_key": str(UUID(int=9)), "action": "defer", "note": "Defer test"}, "owner": "fixture_owner", "time": datetime.now(UTC).isoformat()})

        # Verify final SurrealDB counts
        def cnt(table: str) -> int:
            res = db.query(f"SELECT VALUE count() FROM {table} GROUP ALL;").first()
            return res[0] if res else 0

        assert cnt("claim") == 1
        assert cnt("event") == 1
        assert cnt("recollection") == 0
        assert cnt("question") == 0
        assert cnt("draft_work") == 1
        assert cnt("case_law_reference") >= 1
        assert cnt("strategy") == 1
        assert cnt("theory") == 1
        assert cnt("condition") == 1
        assert cnt("assessment") == 1
        assert cnt("mentions") == 2
        assert cnt("said_by") == 1
        assert cnt("participated_in") == 1
        assert cnt("describes") == 1
        assert cnt("assesses") == 1
        assert cnt("evidence_relation") == 0
        revs = db.query("SELECT item_table, rev, cause FROM item_revision;").first()
        assert any(r["item_table"] == "event" and r["rev"] == 1 and r["cause"] == "extraction" for r in revs)
        assert any(r["item_table"] == "event" and r["rev"] == 2 and r["cause"] == "correction" for r in revs)

        print(json.dumps({
            "surrealdb_image": IMAGE,
            "mem_available_mib": avail_mib,
            "status": "PASSED",
            "counts": {
                t: cnt(t) for t in (
                    "claim", "event", "recollection", "question", "draft_work", "case_law_reference",
                    "strategy", "theory", "condition", "assessment",
                    "mentions", "said_by", "participated_in", "describes", "assesses",
                    "item_revision", "review_decision", "evidence_relation",
                )
            },
        }, indent=2))
    finally:
        subprocess.run(["docker", "rm", "-f", cname], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
