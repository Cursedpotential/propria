"""E1 S6: package_chunk_plan_activity on a fixture conversation, a P2 re-run, the over-cap refusal, the registration.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S6)

What runs for real: Chonkie's NeuralChunker (the worker's pinned distilbert model), the Activity's HTTP client, the
SurrealDB engine (in-memory, the same SurrealQL the platform store runs), the Temporal SDK's payload converter and its
ActivityEnvironment. What stands in: the Platform API is a small HTTP server in this process that answers the three
routes the Activity reads (``/context/generation``, ``/context/records``, ``/v1/reviews/decisions/{id}``) from a
synthetic fixture (made-up text, no case material). The live read of the published ``chatgpt`` generation is a
separate devbox run (the S6 report), because tests here must not depend on live data.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Self
from urllib.parse import parse_qs, urlparse

import pytest
from temporalio.exceptions import ApplicationError

from server.context_chunks import package_plan as pp
from server.temporal import package_chunk_plan_activities as cpa

MATTER, OCC, VER, GEN = "matter-fixture", "occ-fixture", "ver-fixture", "gen-fixture"
FILE_KEY, PACKAGE = "f0123456789abcdef01234567", "pkg_fixture"

TOPICS = {
    "bread": (
        "To bake a sourdough loaf, feed the starter the night before and wait until it doubles. Mix flour and water, "
        "rest the dough for an hour, then add salt and fold it every half hour. Shape it, proof it in the fridge "
        "overnight, and bake it in a hot covered pot. "
    ),
    "tire": (
        "To change a flat tire, park on level ground and set the brake. Loosen the lug nuts a little while the wheel "
        "is on the ground, jack the car up at the marked point, remove the nuts and the wheel, fit the spare, and "
        "tighten the nuts in a star pattern before lowering the car. "
    ),
    "tax": (
        "For the quarterly estimated tax payment, add up the income since the last quarter, subtract the deductible "
        "expenses, apply the rate, and pay through the online portal before the due date to avoid a penalty. "
    ),
    "garden": (
        "The vegetable garden needs compost in spring, tomatoes staked in early summer, beans planted along the fence, "
        "and water at the roots in the morning so the leaves dry before evening. "
    ),
}


def _row(ordinal: int, conversation: str, mapping: str, parent: str | None, role: str, text: str, minute: int) -> dict:
    """One ChatGPT-shaped retained row, as the Platform API returns it (ContextRecord JSON)."""
    return {
        "native_id": f"/@duckdb/records/{ordinal}",
        "ordinal": ordinal,
        "kind": "duckdb.message",
        "content": text,
        "role": role,
        "occurred_at": f"2025-12-19T01:{minute:02d}:00Z",
        "raw_time": str(1766106000 + minute * 60),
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
    """Two conversations whose storage order differs from their parent chain, plus a structural row and a turn of
    more than 16,000 characters; the plan must follow the chain and keep every chunk under the ceiling."""
    rows: list[dict] = [
        {
            "native_id": "/@duckdb/records/0",
            "ordinal": 0,
            "kind": "duckdb.object",
            "content": None,
            "role": None,
            "occurred_at": None,
            "raw_time": None,
            "known_at": None,
            "branch_id": None,
            "parent_native_ids": [],
            "locator": {"kind": "derived_native_row", "native_metadata": {}},
            "native": {"fields": {}},
        }
    ]
    chain_a = [
        ("user", TOPICS["bread"] * 3),
        ("assistant", TOPICS["bread"] * 12),
        ("user", TOPICS["bread"] * 2),
        ("assistant", TOPICS["bread"] * 10),
        ("user", TOPICS["tire"] * 3),
        ("assistant", TOPICS["tire"] * 12),
        ("user", TOPICS["tire"] * 2),
        ("assistant", TOPICS["tire"] * 10),
        ("user", TOPICS["tax"] * 3),
        ("assistant", TOPICS["tax"] * 12),
        ("user", TOPICS["garden"] * 2),
        ("assistant", TOPICS["garden"] * 110),  # one turn over 16,000 characters
    ]
    # Store conversation A in a scrambled order: the parent chain, not the ordinal, gives the conversation order.
    storage = [3, 0, 5, 1, 2, 4, 7, 6, 9, 8, 11, 10]
    ordinal = 1
    by_position = {}
    for position in storage:
        role, text = chain_a[position]
        parent = f"a{position - 1}" if position else None
        by_position[position] = _row(ordinal, "conv-a", f"a{position}", parent, role, text, position)
        ordinal += 1
    rows.extend(by_position[p] for p in storage)
    chain_b = [("system", ""), ("user", TOPICS["garden"] * 2), ("assistant", TOPICS["garden"] * 4)]
    for position, (role, text) in enumerate(chain_b):
        rows.append(
            _row(ordinal, "conv-b", f"b{position}", f"b{position - 1}" if position else None, role, text, 30 + position)
        )
        ordinal += 1
    return rows


def digest_of(rows: list[dict]) -> str:
    """The generation digest exactly as Intake's RecordsDigest computes it (canonical JSON array of the rows)."""
    import hashlib

    return hashlib.sha256(("[" + ",".join(pp.canonical(r) for r in rows) + "]").encode("utf-8")).hexdigest()


class FixtureApi:
    """An in-process HTTP server answering the Platform API routes the Activity reads, from fixture data."""

    def __init__(self, rows: list[dict], decisions: dict[str, dict]):
        self.rows, self.decisions, self.hits = rows, decisions, []
        api = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:  # keep pytest output clean
                pass

            def do_GET(self) -> None:
                url = urlparse(self.path)
                query = {k: v[0] for k, v in parse_qs(url.query).items()}
                api.hits.append(url.path)
                status, body = api.answer(url.path, query)
                payload = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def answer(self, path: str, query: dict[str, str]) -> tuple[int, Any]:
        selection = (
            query.get("matter_id"),
            query.get("occurrence_id"),
            query.get("version_id"),
            query.get("generation_id"),
        )
        if path == "/context/generation":
            if selection != (MATTER, OCC, VER, GEN):
                return 404, {"detail": "Context generation not found"}
            metadata = {
                "template": "chatgpt_json_array",
                "record_count": len(self.rows),
                "records_sha256": digest_of(self.rows),
            }
            return 200, {"generation_id": GEN, "parser_id": "duckdb", "parser_version": "2", "metadata": metadata}
        if path == "/context/records":
            after, limit = int(query["after_ordinal"]), int(query["limit"])
            page = [r for r in self.rows if r["ordinal"] > after][: limit + 1]
            items = page[:limit]
            return 200, {"items": items, "next_after_ordinal": items[-1]["ordinal"] if len(page) > limit else None}
        if path.startswith("/v1/reviews/decisions/"):
            stored = self.decisions.get(path.rsplit("/", 1)[1])
            return (200, stored) if stored else (404, {"detail": "No stored review decision"})
        return 404, {"detail": "unknown route"}

    def __enter__(self) -> Self:
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()


def stored(decision_id: str, pause: str, payload: dict) -> dict:
    """A stored decision as the review API's lookup route answers it (task S2)."""
    return {
        "decision_id": decision_id,
        "workflow_id": "package-process-fixture",
        "pause": pause,
        "file_key": FILE_KEY,
        "batch_key": None,
        "revision": 1,
        "actor_subject": "keycloak-sa:propria-review-test",
        "actor_kind": "test_client",
        "stored_at": "2026-11-16T05:00:00Z",
        "payload": {"decision_id": decision_id, "file_key": FILE_KEY, **payload},
    }


P1 = stored(
    "d-p1",
    "metadata",
    {
        "revision": 1,
        "approved_fields": [],
        "corrections": [
            {"field": "identifier_person", "target": "user", "value": "Matt Salem"},
            {"field": "device_timezone", "value": "America/Detroit"},
        ],
        "relevance": "unmarked",
    },
)


def params(**extra: str) -> cpa.ChunkPlanParams:
    return cpa.ChunkPlanParams(
        subject="test",
        matter_id=MATTER,
        package_id=PACKAGE,
        file_key=FILE_KEY,
        occurrence_id=OCC,
        version_id=VER,
        generation_id=GEN,
        source_type="ai_chat",
        platform_store="propria/platform",
        metadata_decision_id="d-p1",
        **extra,
    )


@pytest.fixture
def store() -> Iterator[cpa.PlanStore]:
    """A real SurrealDB engine, in memory, holding the plan table exactly as the platform store would."""
    from surrealdb import Surreal

    with Surreal("mem://") as client:
        client.use("propria", "platform")
        plans = cpa.PlanStore(client)
        plans.initialize()
        yield plans


def text_of(plan: dict, rows: list[dict], chunk: dict) -> str:
    """Rebuild a chunk's text from the rows by its references, the way S3c will."""
    by_ordinal = {r["ordinal"]: r["content"] for r in rows}
    parts = []
    for i, ordinal in enumerate(chunk["turn_ordinals"]):
        text = by_ordinal[ordinal]
        start = chunk["start_offset"] if i == 0 else 0
        end = chunk["end_offset"] if i == len(chunk["turn_ordinals"]) - 1 else len(text)
        parts.append(text[start:end])
    return pp.SEPARATOR.join(parts)


def assert_tiles(plan: dict) -> None:
    """Every text turn is covered from its first to its last character by consecutive chunks, with no overlap, and
    the chunks follow the plan's turn order."""
    order = [t["ordinal"] for t in plan["turns"]]
    chars = {t["ordinal"]: t["chars"] for t in plan["turns"]}
    covered: dict[int, list[tuple[int, int]]] = {o: [] for o in order}
    walk: list[int] = []
    for chunk in plan["chunks"]:
        members = chunk["turn_ordinals"]
        assert members == order[order.index(members[0]) : order.index(members[0]) + len(members)]
        for i, ordinal in enumerate(members):
            start = chunk["start_offset"] if i == 0 else 0
            end = chunk["end_offset"] if i == len(members) - 1 else chars[ordinal]
            covered[ordinal].append((start, end))
            if not walk or walk[-1] != ordinal:
                walk.append(ordinal)
    assert walk == order
    for ordinal, spans in covered.items():
        position = 0
        for start, end in spans:
            assert start == position and end > start
            position = end
        assert position == chars[ordinal]


def test_fixture_plan_follows_the_chain_tiles_every_turn_and_stays_under_the_ceiling(store: cpa.PlanStore) -> None:
    """The first plan: real NeuralChunker, chain order, whole turns, a long turn cut inside, speakers and dates on
    every chunk, P1's names applied, and a retry that returns the stored plan instead of a second one."""
    rows = fixture_rows()
    with FixtureApi(rows, {"d-p1": P1}) as api:
        reader = cpa.PlatformReader(api.url)
        answer = cpa.make_plan(params(), reader, store, None, cap=1_000_000)
        again = cpa.make_plan(params(), reader, store, None, cap=1_000_000)
    assert again == answer, "a retried Activity returns the plan it already stored"
    assert answer["plan_revision"] == 1, "a first plan is revision 1 (task surrealfix)"
    assert set(answer) >= {"plan_ref", "chunker", "segment_count", "chunk_count", "max_chunk_chars"}  # Go's ChunkPlan
    assert answer["chunker"].startswith("chonkie-neural:mirth/chonky_distilbert_base_uncased_1")
    plan = store.get(answer["plan_ref"])
    assert plan is not None and plan["plan_ref"] == answer["plan_ref"]
    assert plan["max_chunk_chars"] == 16000 and answer["max_chunk_chars"] == 16000
    assert plan["counts"]["order"] == {"conv-a": pp.ORDER_TREE, "conv-b": pp.ORDER_TREE}
    assert plan["counts"]["skipped_without_text"] == 2  # the structural row and the empty system message
    # Conversation A's turns follow the parent chain a0 -> a11, not their scrambled storage order.
    a_turns = [t for t in plan["turns"] if t["conversation_id"] == "conv-a"]
    assert [t["message_id"] for t in a_turns] == [f"a{i}" for i in range(12)]
    # Segments are the conversations; every chunk sits in one, and the chunks tile every turn's text exactly once.
    assert [s["conversation_id"] for s in plan["segments"]] == ["conv-a", "conv-b"]
    assert_tiles(plan)
    assert all(c["chars"] <= 16000 for c in plan["chunks"])
    assert all(len(text_of(plan, rows, c)) == c["chars"] for c in plan["chunks"])
    # The P2 text route's rebuild gives the same text (task p2text, 2026-11-23), and every turn has its position.
    contents = {r["ordinal"]: r["content"] for r in rows}
    assert all(pp.rebuild_chunk(c, contents)[0] == text_of(plan, rows, c) for c in plan["chunks"])
    assert [t["position"] for t in plan["turns"] if t["conversation_id"] == "conv-a"] == list(range(12))
    # The long garden turn is cut inside itself, and the neural model also cut the topic shifts between turns.
    long_turn = next(t for t in a_turns if t["chars"] > 16000)
    holding = [c for c in plan["chunks"] if long_turn["ordinal"] in c["turn_ordinals"]]
    assert len(holding) >= 2 and any(
        c["start_offset"] > 0 and c["first_ordinal"] == long_turn["ordinal"] for c in holding
    )
    assert len([c for c in plan["chunks"] if c["conversation_id"] == "conv-a"]) >= 3
    # A first plan merges chunks below the minimum unless the merge would pass the ceiling (or a segment ends).
    for chunk in plan["chunks"]:
        if chunk["chars"] < pp.MIN_CHUNK_CHARS:
            nxt = next((c for c in plan["chunks"] if c["index"] == chunk["index"] + 1), None)
            assert nxt is None or nxt["segment_id"] != chunk["segment_id"] or chunk["chars"] + nxt["chars"] > 16000 - 2
    # Speakers and dates on every chunk: P1 named the user; assistants stay unresolved, never a person.
    speakers = {s for c in plan["chunks"] for s in c["speakers"]}
    assert speakers == {"Matt Salem", "unresolved: assistant"}
    roles = {t["ordinal"]: t["role"] for t in plan["turns"]}
    for chunk in plan["chunks"]:
        if {roles[o] for o in chunk["turn_ordinals"]} == {"assistant"}:
            assert chunk["speakers"] == ["unresolved: assistant"]
        assert chunk["occurred_from"] and chunk["occurred_to"] and chunk["turns_without_date"] == 0
    assert plan["p1"] == {
        "decision_id": "d-p1",
        "device_timezone": "America/Detroit",
        "identifier_people": {"user": "Matt Salem"},
    }


def test_p2_correction_rerun_applies_carries_forward_and_lists_refusals(store: cpa.PlanStore) -> None:
    """Re-running with P2 decisions applies boundary, speaker and date corrections without the model, keeps the
    earlier round's corrections, keeps unchanged chunk IDs, and lists a correction it cannot apply."""
    rows = fixture_rows()
    decisions: dict[str, dict] = {"d-p1": P1}
    with FixtureApi(rows, decisions) as api:
        reader = cpa.PlatformReader(api.url)
        first = cpa.make_plan(params(), reader, store, None, cap=1_000_000)
        plan1 = store.get(first["plan_ref"])
        assert plan1 is not None
        target = next(c for c in plan1["chunks"] if len(c["turn_ordinals"]) >= 2)
        split_at = target["turn_ordinals"][1]
        role_of = {t["ordinal"]: t["role"] for t in plan1["turns"]}
        assistant_turn = next(o for o, role in role_of.items() if role == "assistant")
        segment_b = plan1["segments"][1]["segment_id"]
        decisions["d-p2a"] = stored(
            "d-p2a",
            "chunks",
            {
                "plan_revision": 1,
                "approve": False,
                "corrections": [
                    correction("chunk_boundary", f"chunk:{target['chunk_id']}", {"split_before": f"turn:{split_at}"}),
                    correction("speaker", "user", "Matt Salem (corrected)", scope="identifier"),
                    correction(
                        "occurred_at", f"turn:{split_at}", {"value": "2025-12-18T20:00:00-05:00", "precision": "minute"}
                    ),
                    correction("speaker", f"turn:{assistant_turn}", "Katrina Kinzel"),
                    correction("chunk_boundary", "chunk:chk_not_in_this_plan", {"merge_next": True}),
                ],
                "relevance": [{"target": f"segment:{segment_b}", "value": "irrelevant"}],
            },
        )
        second = cpa.make_plan(rechunk("d-p2a", first["plan_ref"]), reader, store, no_model, cap=1_000_000)
        plan2 = store.get(second["plan_ref"])
        assert plan2 is not None and second["plan_ref"] != first["plan_ref"]
        assert second["applied_corrections"] == 4 and second["refused_corrections"] == 2  # relevance counts as applied
        reasons = {r["target"]: r["reason"] for r in plan2["corrections"]["refused"]}
        assert "never credited to a person" in reasons[f"turn:{assistant_turn}"]
        assert "not in this plan revision" in reasons["chunk:chk_not_in_this_plan"]
        ids1 = [c["chunk_id"] for c in plan1["chunks"]]
        ids2 = [c["chunk_id"] for c in plan2["chunks"]]
        assert len(ids2) == len(ids1) + 1 and set(ids1) - {target["chunk_id"]} <= set(ids2)
        halves = [c for c in plan2["chunks"] if c["chunk_id"] not in ids1]
        assert [h["first_ordinal"] for h in halves] == [target["first_ordinal"], split_at]
        assert_tiles(plan2)
        split_turn = next(t for t in plan2["turns"] if t["ordinal"] == split_at)
        assert split_turn["occurred_at"] == "2025-12-18T20:00:00-05:00" and split_turn["occurred_precision"] == "minute"
        assert next(t for t in plan2["turns"] if t["ordinal"] == assistant_turn)["speaker"] is None
        users = [t for t in plan2["turns"] if t["role"] == "user"]
        assert users and all(t["speaker"] == "Matt Salem (corrected)" for t in users)
        assert plan2["overrides"]["relevance"][f"segment:{segment_b}"]["value"] == "irrelevant"
        # A second round on top: merge the two halves back; the first round's speaker and date corrections stay.
        decisions["d-p2b"] = stored(
            "d-p2b",
            "chunks",
            {
                "plan_revision": 2,
                "approve": False,
                "corrections": [correction("chunk_boundary", f"chunk:{halves[0]['chunk_id']}", {"merge_next": True})],
                "relevance": [],
            },
        )
        third = cpa.make_plan(rechunk("d-p2b", second["plan_ref"]), reader, store, no_model, cap=1_000_000)
        plan3 = store.get(third["plan_ref"])
        assert plan3 is not None
        # The revision is stored at write from the previous plan's (task surrealfix, Claude Code · Opus 5.5 ·
        # 2026-11-16): 1, 2, 3 down the chain, read back in one SELECT, and kept out of the plan's own payload.
        assert [store.read(r)[1] for r in (second["plan_ref"], third["plan_ref"])] == [2, 3]  # type: ignore[index]
        assert third["plan_revision"] == 3 and "revision" not in plan3
        row = store.client.query(
            "SELECT previous_plan, created_at FROM ONLY $id;", {"id": store._record(third["plan_ref"])}
        ).first()
        assert row["previous_plan"].id == second["plan_ref"].split(":", 1)[1]
        assert not isinstance(row["created_at"], str), "created_at is stored as a datetime"
        assert [c["chunk_id"] for c in plan3["chunks"]] == ids1, "merging back restores the original chunk IDs"
        assert len(plan3["corrections"]["applied"]) == len(plan2["corrections"]["applied"]) + 1
        assert all(t["speaker"] == "Matt Salem (corrected)" for t in plan3["turns"] if t["role"] == "user")
        assert next(t for t in plan3["turns"] if t["ordinal"] == split_at)["occurred_precision"] == "minute"
    assert api.hits.count("/context/records") == 1, "re-chunks start from the stored plan and never re-read the rows"


def correction(kind: str, target: str, value: Any, scope: str = "item") -> dict:
    """One P2 correction as the review API stores it."""
    return {"kind": kind, "target": target, "value": value, "scope": scope}


def rechunk(decision_id: str, previous_plan_ref: str) -> cpa.ChunkPlanParams:
    """The Go request after a P2 boundary correction: the decision to apply and the plan it corrects."""
    return params(rechunk_decision_id=decision_id, previous_plan_ref=previous_plan_ref)


def no_model(text: str) -> list[tuple[int, int]]:
    """A re-chunk must never reach the model; this fails the test if it does."""
    raise AssertionError("a re-chunk ran model inference")


def test_over_cap_refusal_is_visible_non_retryable_and_before_the_model(store: cpa.PlanStore) -> None:
    """Above PACKAGE_CHUNK_PLAN_MAX_CHARS the Activity refuses with the numbers, before any inference."""
    calls: list[str] = []
    with FixtureApi(fixture_rows(), {"d-p1": P1}) as api, pytest.raises(ApplicationError) as refused:
        cpa.make_plan(params(), cpa.PlatformReader(api.url), store, lambda text: calls.append(text) or [], cap=5_000)
    assert refused.value.type == "ChunkPlanInputTooLarge" and refused.value.non_retryable
    assert "5,000" in str(refused.value) and calls == []
    assert cpa.max_input_chars({}) == 2_000_000 and cpa.max_input_chars({"PACKAGE_CHUNK_PLAN_MAX_CHARS": "123"}) == 123


def test_refusals_for_other_source_types_bad_digests_and_missing_settings(store: cpa.PlanStore) -> None:
    """Non-AI-chat files, a generation that does not digest to its own record, and an unconfigured worker refuse."""
    with pytest.raises(ApplicationError) as kind:
        cpa.validate(cpa.ChunkPlanParams(**{**vars(params()), "source_type": "messaging"}))
    assert kind.value.type == "ChunkPlanSourceTypeUnsupported"
    rows = fixture_rows()
    with FixtureApi(rows, {"d-p1": P1}) as api:
        api.rows = rows[:-1]  # the generation claims every row; one is missing from the store's answer
        original = api.answer

        def lying(path: str, query: dict[str, str]) -> tuple[int, Any]:
            status, body = original(path, query)
            if path == "/context/generation":
                body["metadata"]["record_count"] = len(rows)
            return status, body

        api.answer = lying  # type: ignore[method-assign]
        with pytest.raises(ApplicationError) as mismatch:
            cpa.make_plan(params(), cpa.PlatformReader(api.url), store, None, cap=1_000_000)
    assert mismatch.value.type == "ChunkPlanGenerationMismatch"
    with pytest.raises(ApplicationError) as unconfigured, cpa.open_store("propria/platform", {}):
        pass
    assert unconfigured.value.type == "ChunkPlanUnconfigured"


def test_ai_chat_first_plan_without_a_p1_decision(store: cpa.PlanStore) -> None:
    """An AI chat has no metadata step (owner decision 2026-11-23/24): its first plan names no P1 decision, reads none
    and records none in its basis. The same request with a P1 decision keeps its own plan key."""
    no_p1 = cpa.ChunkPlanParams(**{**vars(params()), "metadata_decision_id": ""})
    cpa.validate(no_p1)
    with FixtureApi(fixture_rows(), {}) as api:
        answer = cpa.make_plan(no_p1, cpa.PlatformReader(api.url), store, None, cap=1_000_000)
    assert not [hit for hit in api.hits if hit.startswith("/v1/reviews/decisions/")], "no P1 decision is read"
    plan = store.get(answer["plan_ref"])
    assert plan is not None and plan["basis"]["metadata_decision_id"] is None
    assert answer["chunk_count"] > 0 and answer["refused_corrections"] == 0
    chunk_recipe = cpa.recipe()
    assert cpa.plan_key(no_p1, chunk_recipe) != cpa.plan_key(params(), chunk_recipe)


def test_other_source_types_still_need_a_p1_decision() -> None:
    """Only an AI chat may omit the P1 decision; any other source type without one is refused before anything runs."""
    with pytest.raises(ApplicationError) as refused:
        cpa.validate(cpa.ChunkPlanParams(**{**vars(params()), "source_type": "messaging", "metadata_decision_id": ""}))
    assert refused.value.type == "ChunkPlanInvalid" and refused.value.non_retryable
    assert "metadata_decision_id" in str(refused.value)


def test_registration_on_the_worker_and_the_go_contract() -> None:
    """worker_activities() registers the Activity under the name Go calls, and Go's request decodes into it."""
    import dataclasses

    import temporalio.activity
    import temporalio.converter

    from server.temporal.worker import worker_activities

    names = [temporalio.activity._Definition.must_from_callable(fn).name for fn in worker_activities()]
    assert names.count("package_chunk_plan_activity") == 1
    assert "intermediate_chunk_conversation_activity" not in names
    # The Go ChunkPlanRequest JSON (omitempty fields left out, plus a field Go may add later) decodes cleanly.
    go_request = {f.name: "x" for f in dataclasses.fields(cpa.ChunkPlanParams)}
    del go_request["rechunk_decision_id"], go_request["previous_plan_ref"]
    go_request["future_field"] = "ignored"
    converter = temporalio.converter.default().payload_converter
    (decoded,) = converter.from_payloads(converter.to_payloads([go_request]), [cpa.ChunkPlanParams])
    assert decoded.rechunk_decision_id == "" and decoded.metadata_decision_id == "x"


def test_activity_entrypoint_runs_under_the_temporal_sdk_and_refuses_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The decorated Activity runs in Temporal's ActivityEnvironment and names the missing setting."""
    from temporalio.testing import ActivityEnvironment

    monkeypatch.delenv("PLATFORM_API_URL", raising=False)
    with pytest.raises(ApplicationError) as missing:
        ActivityEnvironment().run(cpa.package_chunk_plan_activity, params())
    assert missing.value.type == "ChunkPlanUnconfigured" and "PLATFORM_API_URL" in str(missing.value)
