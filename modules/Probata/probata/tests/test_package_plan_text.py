"""P2 reads text back: chunk rebuild, conversation positions, the chunk-text route, and where turn dates come from.

Byline: Claude Code · Opus 5.5 · 2026-11-23 (task p2text)

What runs for real: the planner's own PlanState, turns_from_rows and rebuild_chunk; the Platform API routes in a
FastAPI TestClient; the deployed DuckDB ChatGPT template (deploy/duckdb-elt/templates.json) and Intake's
``context_record`` for the date check. What stands in: the plan store and the context store answer from fixture
rows (made-up text, no case material), as in test_review_plan_routes.py and test_package_chunk_plan.py.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from server.context_chunks import package_plan as pp

pytest.importorskip("temporalio")
from server.review.plan_routes import register_plan_routes  # noqa: E402

MATTER, OCC, VER, GEN = "matter-fixture", "occ-fixture", "ver-fixture", "gen-fixture"
PINS = (MATTER, OCC, VER, GEN)
FILE_KEY = "f0123456789abcdef01234567"
RUN = "package-process-0123456789abcdef"
MATT = {"x-test-subject": "keycloak:b9da3042", "x-test-principal": "msalem85"}
REF = "package_chunk_plan:" + "c" * 64
PROBATA = Path(__file__).resolve().parents[1]

# Conversation A in its chain order. Emoji are one code point each but two UTF-16 units: offsets are code points.
CHAIN_A = [
    ("user", "Bread? 🍞 yes"),
    ("assistant", "Feed the starter 😀 then wait."),
    ("user", "And salt?"),
    ("assistant", "Add salt 🧂 late."),
    ("user", "Thanks"),
]
STORAGE_A = [3, 0, 4, 1, 2]  # the parser's storage order differs from the chain, as in a real ChatGPT export
CHAIN_B = [("user", "Second conversation"), ("assistant", "Its reply")]


def _row(ordinal: int, conversation: str, mapping: str, parent: str | None, role: str, text: str) -> dict:
    """One ChatGPT-shaped retained row as /context/records returns it (ContextRecord JSON)."""
    return {
        "native_id": f"/@duckdb/records/{ordinal}",
        "ordinal": ordinal,
        "kind": "duckdb.message",
        "content": text,
        "role": role,
        "occurred_at": f"2025-12-19T01:{ordinal:02d}:00Z",
        "raw_time": None,
        "known_at": None,
        "branch_id": None,
        "parent_native_ids": [],
        "locator": {
            "kind": "derived_native_row",
            "native_metadata": {"mapping_key": mapping, "source_row": {"id": mapping, "parent": parent}},
        },
        "native": {"fields": {"conversation_id": conversation, "message_id": mapping, "source_role": role}},
    }


def fixture_rows() -> list[dict]:
    rows = []
    for ordinal, place in enumerate(STORAGE_A):
        role, text = CHAIN_A[place]
        rows.append(_row(ordinal, "conv-a", f"a{place}", f"a{place - 1}" if place else None, role, text))
    for place, (role, text) in enumerate(CHAIN_B):
        rows.append(_row(len(rows), "conv-b", f"b{place}", f"b{place - 1}" if place else None, role, text))
    return rows


def fixture_plan(rows: list[dict]) -> dict[str, Any]:
    """A stored-shaped plan with hand-placed chunk starts: one chunk ends inside a turn, the next starts inside it,
    one sits inside a single turn. Built by the planner's own PlanState, without the neural model."""
    turns, _ = pp.turns_from_rows(rows)
    state = pp.PlanState([t.turn for t in turns], list(PINS), "recipe-fixture", pp.MAX_CHUNK_CHARS)
    state.segments = [[0, 4], [5, 6]]
    state.starts = {(0, 0), (1, 9), (3, 0), (3, 4), (5, 0)}
    return {
        "contract": pp.CONTRACT,
        "plan_ref": REF,
        "matter_id": MATTER,
        "occurrence_id": OCC,
        "version_id": VER,
        "generation_id": GEN,
        "file_key": FILE_KEY,
        **state.document(),
    }


def texts_of(rows: list[dict]) -> dict[int, str]:
    return {r["ordinal"]: r["content"] for r in rows}


# --------------------------------------------------------------------------------------------- rebuild and positions
def test_rebuild_chunk_follows_turn_offsets_and_code_points() -> None:
    rows = fixture_rows()
    plan = fixture_plan(rows)
    got = [pp.rebuild_chunk(c, texts_of(rows)) for c in plan["chunks"]]
    assert [text for text, _ in got] == [
        "Bread? 🍞 yes\n\nFeed the ",  # ends inside turn 1
        "starter 😀 then wait.\n\nAnd salt?",  # starts inside turn 1
        "Add ",  # inside one turn
        "salt 🧂 late.\n\nThanks",
        "Second conversation\n\nIts reply",
    ]
    for chunk, (text, pieces) in zip(plan["chunks"], got, strict=True):
        assert len(text) == chunk["chars"]
        assert [p["ordinal"] for p in pieces] == chunk["turn_ordinals"]
        for piece in pieces:
            turn_text = texts_of(rows)[piece["ordinal"]]
            assert text[piece["chunk_start"] : piece["chunk_end"]] == turn_text[piece["turn_start"] : piece["turn_end"]]
    # The emoji count once (code points); a UTF-16 slice would be off by one per emoji.
    assert len("Bread? 🍞 yes".encode("utf-16-le")) // 2 == len("Bread? 🍞 yes") + 1


def test_rebuild_chunk_refuses_text_that_no_longer_matches_the_plan() -> None:
    rows = fixture_rows()
    plan = fixture_plan(rows)
    texts = texts_of(rows)
    chunk = plan["chunks"][1]
    with pytest.raises(pp.PlanInputError, match="no text"):
        pp.rebuild_chunk(chunk, {o: t for o, t in texts.items() if o != chunk["turn_ordinals"][-1]})
    first = chunk["turn_ordinals"][0]  # the chunk runs from offset 9 of this turn to its end
    with pytest.raises(pp.PlanInputError, match="recorded"):
        pp.rebuild_chunk(chunk, {**texts, first: texts[first] + "!"})
    with pytest.raises(pp.PlanInputError, match="outside"):
        pp.rebuild_chunk(chunk, {**texts, first: "Feed"})


def test_positions_follow_the_conversation_and_old_plans_fall_back_unchanged() -> None:
    rows = fixture_rows()
    plan = fixture_plan(rows)
    a = [t for t in plan["turns"] if t["conversation_id"] == "conv-a"]
    assert [t["message_id"] for t in a] == [f"a{i}" for i in range(5)]
    assert [t["position"] for t in a] == [0, 1, 2, 3, 4]
    assert [t["ordinal"] for t in a] == [1, 3, 4, 0, 2]  # storage ordinals stay the key, out of order
    assert [t["position"] for t in plan["turns"] if t["conversation_id"] == "conv-b"] == [0, 1]
    identity, recipe = list(PINS), "recipe-fixture"
    # A new plan keeps its positions through a re-chunk (from_document -> document).
    again = pp.PlanState.from_document(plan, identity, recipe, pp.MAX_CHUNK_CHARS).document()
    assert pp.canonical(again["turns"]) == pp.canonical(plan["turns"])
    # A plan stored before positions re-renders byte-identically (brain_handoff compares), and the reader derives the
    # same positions from the order.
    old = {**plan, "turns": [{k: v for k, v in t.items() if k != "position"} for t in plan["turns"]]}
    rendered = pp.PlanState.from_document(old, identity, recipe, pp.MAX_CHUNK_CHARS).document()
    assert pp.canonical(rendered["turns"]) == pp.canonical(old["turns"])
    assert (
        pp.turn_positions(old["turns"])
        == pp.turn_positions(plan["turns"])
        == {t["ordinal"]: t["position"] for t in plan["turns"]}
    )


# --------------------------------------------------------------------------------------------- the route
class FakePlanClient:
    """Answers PlanStore.read's one SELECT (as in test_review_plan_routes.py)."""

    def __init__(self, plans: dict[str, dict[str, Any]]) -> None:
        self.plans = plans

    def query(self, _sql: str, params: dict[str, Any]) -> Any:
        doc = self.plans.get("package_chunk_plan:" + params["id"].id)

        class Result:
            def first(self) -> Any:
                return None if doc is None else {"payload_json": json.dumps(doc), "revision": 1}

        return Result()


class FixtureRecords:
    """Answers ContextStore.get_generation and list_records (the /context/records store) from fixture rows."""

    def __init__(self, rows: list[dict]) -> None:
        self.rows, self.reads = rows, []

    async def get_generation(self, *pins: str) -> Any:
        return {"generation_id": GEN} if pins == PINS else None

    async def list_records(self, *pins: str, after_ordinal: int, limit: int) -> dict[str, Any]:
        assert pins == PINS
        self.reads.append(after_ordinal)
        page = [r for r in self.rows if r["ordinal"] > after_ordinal][: limit + 1]
        items = page[:limit]
        return {"items": items, "next_after_ordinal": items[-1]["ordinal"] if len(page) > limit else None}


def client(plan: dict[str, Any], records: FixtureRecords) -> TestClient:
    app = FastAPI()

    @app.middleware("http")
    async def identity(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.subject_uid = request.headers.get("x-test-subject", "")
        return await call_next(request)

    @contextmanager
    def opener(_store: str) -> Iterator[FakePlanClient]:
        yield FakePlanClient({REF: plan})

    @asynccontextmanager
    async def context(_request: Request) -> AsyncIterator[FixtureRecords]:
        yield records

    register_plan_routes(app, opener=opener, env=lambda: {"PLATFORM_STORE": "propria/platform"}, records=context)  # type: ignore[arg-type]
    return TestClient(app)


TEXT = f"/api/review/runs/{RUN}/chunk-plan/text"
Q = {"file_key": FILE_KEY, "plan_ref": REF, "revision": 1, "conversation_id": "conv-a"}


def test_text_route_pages_whole_chunks_with_turn_positions() -> None:
    rows = fixture_rows()
    plan = fixture_plan(rows)
    records = FixtureRecords(rows)
    c = client(plan, records)
    first = c.get(TEXT, params={**Q, "limit": 2}, headers=MATT)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["turn_count"] == 5 and body["chunk_count"] == 4 and body["offset_unit"] == "unicode_code_point"
    assert [ch["text"] for ch in body["chunks"]] == ["Bread? 🍞 yes\n\nFeed the ", "starter 😀 then wait.\n\nAnd salt?"]
    assert body["next_after_chunk"] == 1
    assert [(t["position"], t["ordinal"], t["text"]) for t in body["turns"]] == [
        (0, 1, "Bread? 🍞 yes"),
        (1, 3, "Feed the starter 😀 then wait."),
        (2, 4, "And salt?"),
    ]
    assert body["chunks"][1]["pieces"][0] == {
        "ordinal": 3, "position": 1, "turn_start": 9, "turn_end": 29, "chunk_start": 0, "chunk_end": 20,
    }  # fmt: skip
    second = c.get(TEXT, params={**Q, "after_chunk": 1}, headers=MATT).json()
    assert [ch["index"] for ch in second["chunks"]] == [2, 3] and second["next_after_chunk"] is None
    assert [t["position"] for t in second["turns"]] == [3, 4]
    other = c.get(TEXT, params={**Q, "conversation_id": "conv-b"}, headers=MATT).json()
    assert [ch["text"] for ch in other["chunks"]] == ["Second conversation\n\nIts reply"]
    # Reads start just before the conversation's lowest ordinal, never at the start of the generation.
    assert records.reads[-1] == 4


def test_text_route_refusals() -> None:
    rows = fixture_rows()
    plan = fixture_plan(rows)
    c = client(plan, FixtureRecords(rows))
    assert c.get(TEXT, params=Q).status_code == 403
    assert c.get(TEXT, params={**Q, "revision": 2}, headers=MATT).status_code == 409
    assert c.get(TEXT, params={**Q, "file_key": "other"}, headers=MATT).status_code == 409
    assert c.get(TEXT, params={**Q, "conversation_id": "conv-x"}, headers=MATT).status_code == 404
    changed = [dict(r, content=r["content"] + "!") if r["ordinal"] == 3 else r for r in rows]
    refused = client(plan, FixtureRecords(changed)).get(TEXT, params=Q, headers=MATT)
    assert refused.status_code == 409 and "does not match" in refused.json()["detail"]


def test_plan_route_adds_positions_to_an_old_plan() -> None:
    rows = fixture_rows()
    plan = fixture_plan(rows)
    old = {**plan, "turns": [{k: v for k, v in t.items() if k != "position"} for t in plan["turns"]]}
    c = client(old, FixtureRecords(rows))
    got = c.get(f"/api/review/runs/{RUN}/chunk-plan", params={"file_key": FILE_KEY, "plan_ref": REF}, headers=MATT)
    assert [t["position"] for t in got.json()["turns"]] == [t["position"] for t in plan["turns"]]
    text = c.get(TEXT, params=Q, headers=MATT).json()
    assert [t["position"] for t in text["turns"]] == [0, 1, 2, 3, 4]


# --------------------------------------------------------------------------------------------- where dates come from
def _node(key: str, parent: str | None, children: list[str], role: str | None, text: str, created: float | None):
    message = None
    if role:
        message = {
            "id": key,
            "author": {"role": role, "name": None, "metadata": {}},
            "create_time": created,
            "update_time": None,
            "content": {"content_type": "text", "parts": [text]},
            "status": "finished_successfully",
            "end_turn": role == "assistant" or None,
            "weight": 0.0 if role == "system" else 1.0,
            "metadata": {"is_visually_hidden_from_conversation": True} if role == "system" else {"parent_id": parent},
            "recipient": "all",
        }
    return {"id": key, "message": message, "parent": parent, "children": children}


def test_chatgpt_turn_dates_are_each_message_create_time(tmp_path: Path) -> None:
    """The deployed template's source_created_at is the message's own create_time, and the plan's turn date is it.

    A real-shaped export: root slot, hidden system message, then user/assistant pairs. The fixture's times are chosen
    (a reply 0.133 s after its question); what the test proves is the field: each turn's date is its own message's
    create_time, kept to the microsecond, and the conversation's create_time/update_time are never used for a turn.
    Whether a real 0.13 s pair is a question and its reply is read from those turns' role and parent in the live plan.
    """
    duckdb = pytest.importorskip("duckdb")
    dc = pytest.importorskip("casebible_index.investigation.duckdb_context")
    created = {"u1": 1766106000.123456, "a1": 1766106000.256789, "u2": 1766106241.5, "a2": 1766106242.010101}
    # Keys sort a1 < root < sys < u1 < u2 < a2 differently from the chain, like real UUID keys.
    keys = {"root": "5e0", "sys": "7c1", "u1": "c9a", "a1": "0b4", "u2": "e17", "a2": "f02"}
    mapping = {
        keys["root"]: _node(keys["root"], None, [keys["sys"]], None, "", None),
        keys["sys"]: _node(keys["sys"], keys["root"], [keys["u1"]], "system", "", None),
        keys["u1"]: _node(keys["u1"], keys["sys"], [keys["a1"]], "user", "How do I feed a starter?", created["u1"]),
        keys["a1"]: _node(keys["a1"], keys["u1"], [keys["u2"]], "assistant", "Flour and water, daily.", created["a1"]),
        keys["u2"]: _node(keys["u2"], keys["a1"], [keys["a2"]], "user", "How warm?", created["u2"]),
        keys["a2"]: _node(keys["a2"], keys["u2"], [], "assistant", "About 24 °C.", created["a2"]),
    }
    conversation = {
        "title": "Starter",
        "create_time": 1766105990.5,
        "update_time": 1766106300.9,
        "mapping": mapping,
        "moderation_results": [],
        "current_node": keys["a2"],
        "conversation_id": "68f0c1d2-0000-4000-8000-000000000001",
        "id": "68f0c1d2-0000-4000-8000-000000000001",
    }
    source = tmp_path / "conversations.json"
    source.write_text(json.dumps([conversation]), encoding="utf-8")
    sql = json.loads((PROBATA / "deploy/duckdb-elt/templates.json").read_text(encoding="utf-8"))["chatgpt_json_array"]
    with duckdb.connect(":memory:") as connection:
        result = connection.execute(sql.replace("__PROPRIA_SOURCE_URL__", str(source)))
        columns = [d[0] for d in result.description]
        native = [dict(zip(columns, row, strict=True)) for row in result.fetchall()]
    records = [
        dc.context_record(i, row, {"template_sha256": "fixture"}).model_dump(mode="json")
        for i, row in enumerate(native)
    ]
    turns, counts = pp.turns_from_rows(records)
    got = {t.turn["message_id"]: t.turn for t in turns}
    assert [t.turn["message_id"] for t in turns] == [keys[k] for k in ("u1", "a1", "u2", "a2")]
    assert [t.turn["position"] for t in turns] == [0, 1, 2, 3]
    for name, stamp in created.items():
        turn = got[keys[name]]
        assert turn["base_time_source"] == "row occurred_at (parser)"
        when = pp.parse_time(turn["base_occurred_at"])
        assert when is not None and abs(when.timestamp() - stamp) < 1e-5
        assert when != datetime.fromtimestamp(conversation["create_time"], UTC)
    first, reply = (pp.parse_time(got[keys[k]]["base_occurred_at"]) for k in ("u1", "a1"))
    assert first is not None and reply is not None
    assert abs((reply - first).total_seconds() - 0.133333) < 1e-5
    assert counts["order"] == {conversation["conversation_id"]: pp.ORDER_TREE}
