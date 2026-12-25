"""Tests for DOC-369 P0 AI-chat extraction, case filtering, citations, relative dates, and coverage."""

from __future__ import annotations

import hashlib
import importlib.util
from contextlib import nullcontext
from types import SimpleNamespace

from server.analysis import chat_claim_runs as runs
from server.analysis.chat_case_filter import allowed_ranges_for_piece, partition_piece_spans
from server.analysis.chat_legal_citations import clean_with_offset_map, extract_legal_citations
from server.analysis.chat_passes import first_read, omissions
from server.analysis.chat_person_matches import resolve_mentions
from server.analysis.chat_temporal import propose_event_reconciliations, resolve_temporal_expression
from server.analysis.chat_work_products import extract_assistant_and_work_product_units

HAS_EYECITE = importlib.util.find_spec("eyecite") is not None

PIN = {
    "package_id": "pkg_testdoc369",
    "occurrence_id": "occ_test1",
    "version_id": "ver_test1",
    "archive_member": "conversations.json",
    "generation_id": "gen_test1",
    "plan_ref": "plan_ref_1",
    "plan_revision": 1,
    "plan_digest": "d" * 64,
    "chunk_id": "chk_1",
    "spans": [
        {
            "conversation_id": "conv_1",
            "turn_id": "t_human_1",
            "field_pointer": "/chat_messages/0/text",
            "start": 0,
            "end": 100,
        }
    ],
    "scope": {},
}


def _opened_from_pieces(pieces: list[dict], *, neighbors: list[dict] | None = None) -> dict:
    return {
        "source": {k: v for k, v in PIN.items() if k not in {"chunk_id", "spans", "scope"}},
        "pieces": pieces,
        "neighbors": neighbors or [],
        "export_sha256": "e" * 64,
        "matter_id": "matter-test-1",
        "container_id": "container-test-1",
    }


def test_doc369_7_7_mixed_turn_five_parts_and_citation_offsets():
    """Verify §7.7 mandatory 5-part mixed turn + Unicode/whitespace/repeated/fenced citation offsets."""
    coding_aside = "Check docker container port 8000 and restart traefik before running pytest."
    code_fence = "```python\ndef ping_endpoint(url):\n    return 200\n```"
    human_event = "On May 14, 2024, Katrina blocked my parenting time pickup at the Oak St parking lot."
    human_text = f"{coding_aside}\n{code_fence}\n{human_event}"

    fenced_draft = (
        "```markdown\n"
        "MOTION TO ENFORCE PARENTING TIME\n"
        "Under MCL\u00a0722.27a and Marbury v. Madison, 5 U.S.\u00a0137 (1803) — see also "
        "“Marbury v. Madison, 5 U.S. 137 (1803)” — the court must enforce the order.\n"
        "```"
    )
    strategy_text = "Strategy: Step 1 — file a motion to enforce parenting time and request make-up parenting time."
    vuln_text = "Vulnerability: opposing counsel may argue the parenting schedule notice lacked timely delivery."
    file_lead = "Please locate Exhibit_B_pickup_log.pdf mentioned earlier for the court hearing."
    assistant_text = f"{fenced_draft}\n\n{strategy_text}\n\n{vuln_text}\n\n{file_lead}"

    pieces = [
        {
            "conversation_id": "conv_1",
            "turn_id": "t_human_1",
            "field_pointer": "/chat_messages/0/text",
            "turn": 1,
            "role": "user",
            "text": human_text,
            "start": 0,
            "end": len(human_text),
            "turn_start": 0,
            "turn_end": len(human_text),
            "time": {"said_at": "2025-02-01T14:00:00-05:00"},
        },
        {
            "conversation_id": "conv_1",
            "turn_id": "t_asst_2",
            "field_pointer": "/chat_messages/1/text",
            "turn": 2,
            "role": "assistant",
            "text": assistant_text,
            "start": 0,
            "end": len(assistant_text),
            "turn_start": 0,
            "turn_end": len(assistant_text),
            "time": {"said_at": "2025-02-01T14:01:00-05:00"},
        },
    ]

    partitioned = partition_piece_spans(pieces, citation=PIN)
    # (a) coding aside & python fence excluded with zero raw text in exclusion ledger
    assert len(partitioned["exclusions"]) == 2
    assert {e["category"] for e in partitioned["exclusions"]} == {"technical_chatter", "fenced_code_block"}
    assert all("text" not in e and "ping_endpoint" not in str(e) for e in partitioned["exclusions"])
    assert len(partitioned["omitted_source_refs"]) == 2

    # (b) human case event preserved inside allowed range, not code
    human_allowed = allowed_ranges_for_piece(partitioned, 0, include_fenced_drafts=False)
    assert len(human_allowed) == 1
    assert human_text[human_allowed[0][0]:human_allowed[0][1]] == human_event

    # (c)-(e) work products + citations
    opened = _opened_from_pieces(pieces)
    run_id = runs.run_key(PIN, runs.RECIPE)
    first = first_read(pieces, allowed_ranges={0: human_allowed, 1: []})
    candidates = runs.source_candidates(
        opened,
        PIN,
        run_id,
        passes={
            "recipe": runs.RECIPE,
            "read_chat_units": {"pin": runs._fingerprint(opened), "units": first},
            "find_chat_omissions": {"extra": [[0, human_text.index(human_event), len(human_text), "event_candidate"]], "mentions": []},
        },
    )
    by_type: dict[str, list[dict]] = {}
    for c in candidates:
        by_type.setdefault(c["content"]["candidate_type"], []).append(c["content"])

    assert len(by_type["assertion"]) == 1
    assert by_type["assertion"][0]["source_role"] == "user"
    assert by_type["assertion"][0]["exact_text"] == human_event

    assert len(by_type["event_candidate"]) == 1
    assert by_type["event_candidate"][0]["source_role"] == "user"

    # (c) fenced draft is draft_work with verified_recovered_file=False and exact repeated citations
    assert len(by_type["draft_work"]) == 1
    draft = by_type["draft_work"][0]
    assert draft["source_role"] == "assistant"
    assert draft["provenance"]["origin"] == "ai_proposal"
    assert draft["payload"]["work_product"]["verified_recovered_file"] is False
    cites = draft["payload"]["case_law_references"]
    assert all(c["verification_status"] == "unverified" and c["is_citator_verified"] is False for c in cites)
    us_cites = [c for c in cites if "137" in c["citation_as_written"]]
    assert len(us_cites) == 2
    assert us_cites[0]["start"] < us_cites[1]["start"]
    for c in us_cites:
        assert draft["exact_text"][c["local_start"]:c["local_end"]] == c["citation_as_written"]

    # (d) strategy & vulnerability retained as model-origin work products, never human claims
    assert any(s["source_role"] == "assistant" for s in by_type["strategy"])
    assert any(a["source_role"] == "assistant" and a["payload"]["work_product"]["assessment_kind"] == "vulnerability"
               for a in by_type["assessment"])

    # (e) unrecovered file kept as lead, NOT draft_work
    assert any("Exhibit_B_pickup_log.pdf" in lead["exact_text"] and lead["payload"]["work_product"]["artifact_resolution"] == "unrecovered_reference"
               for lead in by_type["lead"])


def test_recovered_file_digest_verification_and_eyecite_or_fallback():
    """Verify verified package artifact match and both eyecite & deterministic fallback citation paths."""
    draft_inner = "BRIEF IN SUPPORT\nSee Smith v. Jones, 123 Mich. App. 456 (1983) for details."
    fenced = f"```markdown\n{draft_inner}\n```"
    digest = hashlib.sha256(draft_inner.encode("utf-8")).hexdigest()
    pieces = [{
        "conversation_id": "conv_1",
        "turn_id": "t_asst_9",
        "field_pointer": "/chat_messages/8/text",
        "turn": 9,
        "role": "assistant",
        "text": fenced,
        "start": 0,
        "end": len(fenced),
        "turn_start": 0,
        "turn_end": len(fenced),
    }]
    opened = _opened_from_pieces(pieces)
    part = partition_piece_spans(pieces, citation=PIN)
    units = extract_assistant_and_work_product_units(
        opened,
        part,
        recovered_works={"revisions": [{
            "turn_id": "t_asst_9",
            "artifact_id": "art_1",
            "revision_ref": "rev_1",
            "sha256": digest,
            "path": "created-works/conv_1/art_1/rev_1.txt",
            "title": "Brief in Support",
            "native_type": "text/markdown",
        }]},
    )
    assert units[0]["candidate_type"] == "draft_work"
    assert units[0]["extra_payload"]["verified_recovered_file"] is True
    assert units[0]["extra_payload"]["artifact_id"] == "art_1"

    # Test offset mapping across Unicode & collapsed whitespace with deterministic fallback & real eyecite
    text = "See \u201cMarbury v. Madison\u201d \u2014 5\u00a0\u00a0U.S.   137 (1803) and MCL 722.23 and Roe v. Wade."
    cleaned, _ = clean_with_offset_map(text)
    assert '"Marbury v. Madison" - 5 U.S. 137 (1803)' in cleaned
    fallback_cites = extract_legal_citations(text, use_eyecite=False)
    assert any(c["parser_backend"] == "deterministic_fallback" for c in fallback_cites)
    assert any(c["parse_status"] == "unresolved_statute_or_rule" and text[c["local_start"]:c["local_end"]] == "MCL 722.23"
               for c in fallback_cites)
    assert any(c["parse_status"] == "unresolved" and text[c["local_start"]:c["local_end"]] == "Roe v. Wade"
               for c in fallback_cites)
    if HAS_EYECITE:
        eye_cites = extract_legal_citations(text, use_eyecite=True)
        assert any(c["parser_backend"] == "eyecite" and c["validated"] is True for c in eye_cites)
        for c in eye_cites:
            if c["local_start"] is not None:
                assert text[c["local_start"]:c["local_end"]] == c["citation_as_written"]


def test_doc369_5c_evolving_retellings_fuzzy_dates_and_no_semantic_dedup():
    """Verify §5.C 3-turn evolving retellings, fuzzy relative dates, no dedup, and conflict retention."""
    t1_text = "About two weeks before today, Katrina took the child from school without notice."
    t_asst_spec = "Maybe that happened on February 28, 2025."
    t2_text = "It was between February 12, 2025 and February 20, 2025 at West Elementary; I partly agree with your motion strategy, except the date."
    t3_text = "Actually Katrina never went to West Elementary; that happened on March 30, 2025 at North Clinic."
    t4_repeat = t1_text  # Identical wording in a distinct turn must remain a separate occurrence!
    t5_unanchored = "She texted after the call."

    pieces = [
        {
            "conversation_id": "conv_1", "turn_id": "t1", "field_pointer": "/chat_messages/0/text",
            "turn": 1, "role": "user", "text": t1_text, "start": 0, "end": len(t1_text),
            "turn_start": 0, "turn_end": len(t1_text), "time": {"said_at": "2025-03-01T12:00:00-05:00"},
        },
        {
            "conversation_id": "conv_1", "turn_id": "t1_asst", "field_pointer": "/chat_messages/1/text",
            "turn": 2, "role": "assistant", "text": t_asst_spec, "start": 0, "end": len(t_asst_spec),
            "turn_start": 0, "turn_end": len(t_asst_spec), "time": {"said_at": "2025-03-01T12:01:00-05:00"},
        },
        {
            "conversation_id": "conv_1", "turn_id": "t2", "field_pointer": "/chat_messages/2/text",
            "turn": 3, "role": "user", "text": t2_text, "start": 0, "end": len(t2_text),
            "turn_start": 0, "turn_end": len(t2_text), "time": {"said_at": "2025-03-05T12:00:00-05:00"},
        },
        {
            "conversation_id": "conv_1", "turn_id": "t3", "field_pointer": "/chat_messages/3/text",
            "turn": 4, "role": "user", "text": t3_text, "start": 0, "end": len(t3_text),
            "turn_start": 0, "turn_end": len(t3_text), "time": {"said_at": "2025-03-31T12:00:00-04:00"},
        },
        {
            "conversation_id": "conv_1", "turn_id": "t4", "field_pointer": "/chat_messages/4/text",
            "turn": 5, "role": "user", "text": t4_repeat, "start": 0, "end": len(t4_repeat),
            "turn_start": 0, "turn_end": len(t4_repeat), "time": {"said_at": "2025-04-02T12:00:00-04:00"},
        },
        {
            "conversation_id": "conv_1", "turn_id": "t5", "field_pointer": "/chat_messages/5/text",
            "turn": 6, "role": "user", "text": t5_unanchored, "start": 0, "end": len(t5_unanchored),
            "turn_start": 0, "turn_end": len(t5_unanchored), "time": {"said_at": "2025-04-02T12:05:00-04:00"},
        },
    ]

    # 1. Fuzzy relative date yields bounded range (never midpoint!), and assistant spec is excluded as anchor
    r1 = resolve_temporal_expression(
        {"text": "About two weeks before"},
        said_at="2025-03-01T12:00:00-05:00",
        anchor_times=[{"source_role": "assistant", "start": "2025-02-28T00:00:00-05:00", "ref": "asst"}],
    )
    assert r1["precision"] == "relative"
    assert r1["start"] < r1["end"]
    assert "2025-02-11" in r1["start"] and "2025-02-19" in r1["end"]

    # 2. Unanchored "after the call" stays open
    r_open = resolve_temporal_expression({"text": "after the call"}, said_at="2025-04-02T12:05:00-04:00")
    assert r_open["start"] is None and r_open["end"] is None
    assert r_open["precision"] == "relative"

    # 3. Unzoned statement timestamp keeps relative expression unresolved
    r_unzoned = resolve_temporal_expression({"text": "yesterday"}, said_at="2025-04-02T12:05:00")
    assert r_unzoned["start"] is None and r_unzoned["end"] is None

    # 4. Separate occurrence IDs for identical wording across turns + idempotent replay
    opened = _opened_from_pieces(pieces)
    run_id = runs.run_key(PIN, runs.RECIPE)
    first = first_read(pieces)
    extra = [
        [0, 0, len(t1_text), "event_candidate"],
        [2, 0, len(t2_text), "event_candidate"],
        [3, 0, len(t3_text), "event_candidate"],
        [4, 0, len(t4_repeat), "event_candidate"],
    ]
    cands_1 = runs.source_candidates(
        opened, PIN, run_id,
        passes={
            "recipe": runs.RECIPE,
            "read_chat_units": {"pin": runs._fingerprint(opened), "units": first},
            "find_chat_omissions": {"extra": extra, "mentions": []},
        },
    )
    cands_2 = runs.source_candidates(
        opened, PIN, run_id,
        passes={
            "recipe": runs.RECIPE,
            "read_chat_units": {"pin": runs._fingerprint(opened), "units": first},
            "find_chat_omissions": {"extra": extra, "mentions": []},
        },
    )
    assert [c["id"] for c in cands_1] == [c["id"] for c in cands_2]
    events = [c for c in cands_1 if c["content"]["candidate_type"] == "event_candidate"]
    assert len(events) == 4  # t1, t2, t3, t4 ALL kept; NO semantic dedup!
    assert len({e["id"] for e in events}) == 4

    # 5. Compatible intersection vs incompatible conflict retention
    reconciled = propose_event_reconciliations([
        {
            "candidate_id": "e1",
            "exact_text": "Katrina took the child from West Elementary",
            "mentions": [{"label": "FAC", "text": "West Elementary"}],
            "occurred_stated": r1,
        },
        {
            "candidate_id": "e2",
            "exact_text": "Katrina picked up the child early at West Elementary",
            "mentions": [{"label": "FAC", "text": "West Elementary"}],
            "occurred_stated": {"start": "2025-02-13T00:00:00Z", "end": "2025-02-16T23:59:59Z"},
        },
        {
            "candidate_id": "e3",
            "exact_text": "Katrina never went to West Elementary; that happened at North Clinic",
            "mentions": [{"label": "FAC", "text": "North Clinic"}],
            "occurred_stated": {"start": "2025-03-30T00:00:00Z", "end": "2025-03-30T23:59:59Z"},
        },
    ])
    pair_1_2 = next(r for r in reconciled if r["compared_event_refs"] == ["e1", "e2"])
    assert pair_1_2["proposed_resolution"] == "same_event"
    assert pair_1_2["proposed_interval_intersection"] is not None
    assert pair_1_2["proposed_interval_intersection"]["start"].startswith("2025-02-13")

    pair_1_3 = next(r for r in reconciled if r["compared_event_refs"] == ["e1", "e3"])
    assert pair_1_3["proposed_resolution"] == "defer"
    assert pair_1_3["proposed_interval_intersection"] is None
    assert pair_1_3["conflict_features"]

    # 6. Ambiguous similar person names stay unresolved / multi-option
    people = {
        "p_alex_1": {"name": "Alex Smith", "revision": 1, "names": {"alex smith": "registered name", "alex": "registered name"}},
        "p_alex_2": {"name": "Alex Jones", "revision": 1, "names": {"alex jones": "registered name", "alex": "registered name"}},
    }
    mentions = resolve_mentions("Alex called later.", 0, [{"label": "PERSON", "text": "Alex", "start": 0, "end": 4}], people)
    assert len(mentions) == 1 and len(mentions[0]["options"]) == 2


def test_doc369_5b_coverage_honesty_and_reuse_alternative(monkeypatch):
    """Verify partial/failed extraction is never marked completed and changed interpretations don't collapse."""
    text = "I paid $1,000 rent for 16 months."
    pieces = [{
        "conversation_id": "conv_1", "turn_id": "t1", "field_pointer": "/chat_messages/0/text",
        "turn": 1, "role": "user", "text": text, "start": 0, "end": len(text),
        "turn_start": 0, "turn_end": len(text), "time": {"said_at": "2025-01-10T10:00:00-05:00"},
    }]
    opened = _opened_from_pieces(pieces)
    settings = {
        "active_mode": "clean-first-pass",
        "revision": 8,
        "fresh": False,
        "exclamations": [],
        "passes": [{"id": "details", "kind": "extraction", "task": "extraction"}],
        "tasks": {"extraction": {"provider": "direct", "model": "test-model"}},
    }
    run_id = runs.run_key(PIN, runs.SEMANTIC, settings)
    saved_receipts = []

    class FakeDB:
        def query(self, sql, args=None):
            if "FROM analysis_candidate WHERE source_kind = 'ai_conversation'" in sql:
                return SimpleNamespace(first=lambda: [{
                    "id": runs.record_id("analysis_candidate", "existing1"),
                    "source_role": "user",
                    "candidate_type": "assertion",
                    "exact_text": text,
                    "spans": [{"conversation_id": "conv_1", "turn_id": "t1", "field_pointer": "/chat_messages/0/text", "start": 0, "end": len(text)}],
                    "reading": "assertion",
                    "semantic": [{"form": "assertion", "speaker": "turn_author", "subject": "unspecified", "recipient": "unspecified", "times": []}],
                    "status": "pending",
                }])
            if "SELECT count() AS total" in sql:
                return SimpleNamespace(first=lambda: [{"total": 1}])
            if "SELECT id FROM analysis_candidate" in sql:
                return SimpleNamespace(first=lambda: [])
            return SimpleNamespace(first=lambda: [])

    monkeypatch.setattr(runs, "_open_extraction_source", lambda _p: opened)
    monkeypatch.setattr(runs, "_checked_query", lambda _db, _sql, args: saved_receipts.append(args["receipt"]))
    monkeypatch.setattr(runs, "_registry_mentions", lambda _db, _c: None)

    receipt = runs.extract_approved_chat_claims(
        {
            "citation": PIN,
            "run_id": run_id,
            "recipe": runs.SEMANTIC,
            "settings": settings,
            "read_chat_units": {
                "pin": runs._fingerprint(opened),
                "units": [[0, 0, len(text), "assertion"]],
                "semantic": {
                    "metadata": [],
                    "sentiment": [],
                    "passes": [{"id": "details", "kind": "extraction"}],
                    "calls": 1,
                    "issues": ["details: Unrecoverable or invalid response format"],
                    "failed_spans": [[0, 0, len(text)]],
                    "limited_spans": [],
                },
            },
            "find_chat_omissions": {"extra": [], "mentions": []},
        },
        connection=nullcontext(FakeDB()),
    )
    assert receipt["coverage_outcome"] == "partial"
    assert saved_receipts[0]["outcome"] == "partial"
    assert len(saved_receipts[0]["coverage"]["failed_source_refs"]) == 1

    # Changed semantic form on same span must NOT collapse into existing1
    new_cand = runs.source_candidates(
        opened, PIN, run_id,
        passes={
            "recipe": runs.SEMANTIC,
            "settings": settings,
            "read_chat_units": {
                "pin": runs._fingerprint(opened),
                "units": [[0, 0, len(text), "assertion"]],
                "semantic": {
                    "metadata": [{
                        "unit": [0, 0, len(text), "assertion"],
                        "form": "admission",
                        "speaker": "turn_author",
                        "subject": "unspecified",
                        "recipient": "unspecified",
                        "times": [],
                    }],
                    "sentiment": [],
                },
            },
            "find_chat_omissions": {"extra": [], "mentions": []},
        },
    )
    fresh, _supplements, reused, _links = runs._reuse_readings(FakeDB(), new_cand, PIN, run_id)
    assert not reused
    assert any(item["content"]["payload"].get("alternative_of") == "existing1" for item in fresh)


def test_annotated_ner_and_span_precision_recall():
    """Verify annotated NER mentions across PERSON/GPE/FAC/ORG/DATE/MONEY and exact span precision/recall."""
    class FakeEnt:
        def __init__(self, start_char, end_char, label_):
            self.start_char = start_char
            self.end_char = end_char
            self.label_ = label_

    class FakeSent:
        def __init__(self, start_char, end_char):
            self.start_char = start_char
            self.end_char = end_char

    sample = "I saw Katrina at Oak Clinic in Flint on 2024-05-14 and paid $500 to Acme Legal."
    expected_entities = [
        ("PERSON", "Katrina"),
        ("FAC", "Oak Clinic"),
        ("GPE", "Flint"),
        ("DATE", "2024-05-14"),
        ("MONEY", "$500"),
        ("ORG", "Acme Legal"),
    ]
    ents = [FakeEnt(sample.index(tok), sample.index(tok) + len(tok), lbl) for lbl, tok in expected_entities]

    def fake_nlp(_txt):
        return SimpleNamespace(ents=ents, sents=[FakeSent(0, len(sample))])
    pieces = [{"conversation_id": "conv_1", "turn_id": "t1", "field_pointer": "/chat_messages/0/text", "role": "user", "text": sample}]
    first = first_read(pieces)
    res = omissions(pieces, first, fake_nlp)
    found = {(lbl, sample[a:b]) for _, a, b, lbl in res["mentions"]}
    for pair in expected_entities:
        assert pair in found
    assert any(lbl == "EVENT_PHRASE" and sample[a:b] == "paid" for _, a, b, lbl in res["mentions"])
