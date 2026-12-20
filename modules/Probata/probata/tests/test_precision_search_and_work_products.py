"""Unit tests for natural-language precision search + exclusion funnel and
GET /v1/work-products (WP01–WP08 status).

These are unit-level: they exercise pure logic and handler functions with
monkeypatched dependencies — no live SurrealDB, LiteLLM proxy, or container
studio required.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from server.api import precision_search
from server.api.precision_search import (
    PrecisionSearchRequest,
    damerau_levenshtein,
    fuzzy_token_match,
)

# Ensure the Workbench API package (which provides app.config.settings etc.)
# is importable when tests run outside the full server process.
import sys
from pathlib import Path
_TEST_REPO_ROOT = Path(__file__).resolve().parents[1]
for _candidate in (
    _TEST_REPO_ROOT,
    _TEST_REPO_ROOT / "modules" / "workbench" / "api",
):
    _candidate_str = str(_candidate)
    if _candidate.is_dir() and _candidate_str not in sys.path:
        sys.path.insert(0, _candidate_str)


def _make_request(subject="matt", principal="matt"):
    return SimpleNamespace(
        state=SimpleNamespace(subject_uid=subject, principal=principal),
        app=SimpleNamespace(
            state=SimpleNamespace(
                container_studio=SimpleNamespace(workspace=SimpleNamespace()),
            )
        ),
    )


# ---------------------------------------------------------------------------
# Stage 0: Damerau-Levenshtein + fuzzy token matching
# ---------------------------------------------------------------------------

def test_damerau_levenshtein_identical_is_zero():
    assert damerau_levenshtein("faggot", "faggot") == 0
    assert damerau_levenshtein("", "") == 0


def test_damerau_levenshtein_transposition_distance_one():
    # 'fagget' vs 'faggot': one transposition (ge <-> gg) -> distance 1
    assert damerau_levenshtein("faggot", "fagget") == 1
    assert damerau_levenshtein("fagget", "faggot") == 1


def test_damerau_levenshtein_insertion_distance_one():
    # 'faggott' vs 'faggot': one extra t -> distance 1
    assert damerau_levenshtein("faggot", "faggott") == 1
    assert damerau_levenshtein("faggott", "faggot") == 1


def test_damerau_levenshtein_unrelated_words_rejected():
    assert damerau_levenshtein("dog", "cat") == 3
    assert damerau_levenshtein("hello", "world") >= 4


def test_fuzzy_token_match_faggot_recalls_fagget_and_faggott():
    assert fuzzy_token_match("faggot", "he is a fagget", max_distance=2) is True
    assert fuzzy_token_match("faggot", "that faggott word", max_distance=2) is True
    assert fuzzy_token_match("faggot", "faggot", max_distance=2) is True


def test_fuzzy_token_match_benign_unrelated_words_rejected():
    assert fuzzy_token_match("faggot", "the weather is nice today", max_distance=2) is False
    assert fuzzy_token_match("die", "apple banana cherry", max_distance=2) is False
    assert fuzzy_token_match("xylophone", "quantum physics", max_distance=2) is False


def test_fuzzy_token_match_empty_query_rejected():
    assert fuzzy_token_match("", "anything at all", max_distance=2) is False
    assert fuzzy_token_match("faggot", "", max_distance=2) is False


def test_fuzzy_token_match_distance_zero_exact_only():
    assert fuzzy_token_match("faggot", "faggot", max_distance=0) is True
    assert fuzzy_token_match("faggot", "fagget", max_distance=0) is False


# ---------------------------------------------------------------------------
# Stage 2: decision-model classification + exclusion filter
# ---------------------------------------------------------------------------

def _candidate(snippet: str, mid: str = "msg-1") -> dict:
    return {"id": mid, "path": mid, "snippet": snippet, "source_ref": {}}


def _fake_decide(label: str, reason: str | None = None):
    def _decide(model, state, questions, *, timeout=None):
        return {"label": label, "reason": reason or f"decided {label}"}
    return _decide


def test_stage2_classify_go_die_is_match(monkeypatch):
    monkeypatch.setattr(precision_search, "decide", _fake_decide("match"))
    monkeypatch.setattr(precision_search, "_decision_bulk_model", lambda settings: "bulk_free")
    monkeypatch.setattr(precision_search, "_decision_verify_model", lambda settings: None)

    matched, unclear, excluded, receipts = precision_search._stage2_classify(
        [_candidate("she told me to go die")],
        positive_criteria="death threats directed at the user",
        exclusion_criteria=None,
        bulk_model="bulk_free",
        verify_model=None,
        escalate_unclear=False,
    )
    assert len(matched) == 1
    assert matched[0]["decision"] == "match"
    assert matched[0]["evidence_promoted"] is False
    assert len(unclear) == 0
    assert len(excluded) == 0
    assert len(receipts) == 1
    assert receipts[0]["decision"] == "match"


def test_stage2_classify_phone_die_is_excluded_other_sense(monkeypatch):
    monkeypatch.setattr(precision_search, "decide", _fake_decide("excluded_other_sense", "battery dying"))
    monkeypatch.setattr(precision_search, "_decision_bulk_model", lambda settings: "bulk_free")
    monkeypatch.setattr(precision_search, "_decision_verify_model", lambda settings: None)

    matched, unclear, excluded, receipts = precision_search._stage2_classify(
        [_candidate("my phone is going to die")],
        positive_criteria="death threats",
        exclusion_criteria=None,
        bulk_model="bulk_free",
        verify_model=None,
        escalate_unclear=False,
    )
    assert len(matched) == 0
    assert len(unclear) == 0
    assert len(excluded) == 1
    assert excluded[0]["decision"] == "excluded_other_sense"
    assert excluded[0]["reason"] == "battery dying"
    assert excluded[0]["evidence_promoted"] is False
    assert receipts[0]["decision"] == "excluded_other_sense"


def test_stage2_classify_dying_laughing_is_excluded_other_sense(monkeypatch):
    monkeypatch.setattr(precision_search, "decide", _fake_decide("excluded_other_sense", "idiom"))
    monkeypatch.setattr(precision_search, "_decision_bulk_model", lambda settings: "bulk_free")
    monkeypatch.setattr(precision_search, "_decision_verify_model", lambda settings: None)

    matched, unclear, excluded, receipts = precision_search._stage2_classify(
        [_candidate("that joke had me dying laughing")],
        positive_criteria="death threats",
        exclusion_criteria=None,
        bulk_model="bulk_free",
        verify_model=None,
        escalate_unclear=False,
    )
    assert len(excluded) == 1
    assert excluded[0]["decision"] == "excluded_other_sense"
    assert excluded[0]["reason"] == "idiom"


def test_stage2_classify_unclear_escalates_to_verify_cheap(monkeypatch):
    calls = []

    def _decide(model, state, questions, *, timeout=None):
        calls.append(model)
        if model == "bulk_free":
            return {"label": "unclear", "reason": "not enough context"}
        if model == "verify_cheap":
            return {"label": "match", "reason": "confirmed on escalation"}
        return {"label": "unclear"}

    monkeypatch.setattr(precision_search, "decide", _decide)
    monkeypatch.setattr(precision_search, "_decision_bulk_model", lambda settings: "bulk_free")
    monkeypatch.setattr(precision_search, "_decision_verify_model", lambda settings: "verify_cheap")

    matched, unclear, excluded, receipts = precision_search._stage2_classify(
        [_candidate("she said something about dying")],
        positive_criteria="death threats",
        exclusion_criteria=None,
        bulk_model="bulk_free",
        verify_model="verify_cheap",
        escalate_unclear=True,
    )
    # Escalated to match: moved from unclear to matched.
    assert len(matched) == 1
    assert matched[0]["decision"] == "match"
    assert len(unclear) == 0
    # Receipts should show both the bulk and verify_cheap calls.
    assert any(r["model"] == "bulk_free" for r in receipts)
    assert any(r.get("escalated_model") == "verify_cheap" for r in receipts)


def test_stage2_classify_unclear_stays_unclear_without_verify_model(monkeypatch):
    monkeypatch.setattr(precision_search, "decide", _fake_decide("unclear", "ambiguous"))
    monkeypatch.setattr(precision_search, "_decision_bulk_model", lambda settings: "bulk_free")
    monkeypatch.setattr(precision_search, "_decision_verify_model", lambda settings: None)

    matched, unclear, excluded, receipts = precision_search._stage2_classify(
        [_candidate("unclear message")],
        positive_criteria="death threats",
        exclusion_criteria=None,
        bulk_model="bulk_free",
        verify_model=None,
        escalate_unclear=True,
    )
    assert len(matched) == 0
    assert len(unclear) == 1
    assert unclear[0]["decision"] == "unclear"
    assert len(excluded) == 0


def test_stage2_classify_directed_at_recipient_is_match(monkeypatch):
    monkeypatch.setattr(precision_search, "decide", _fake_decide("directed_at_recipient", "targeted slur"))
    monkeypatch.setattr(precision_search, "_decision_bulk_model", lambda settings: "bulk_free")
    monkeypatch.setattr(precision_search, "_decision_verify_model", lambda settings: None)

    matched, unclear, excluded, _ = precision_search._stage2_classify(
        [_candidate("slur directed at the recipient")],
        positive_criteria="targeted slurs",
        exclusion_criteria=None,
        bulk_model="bulk_free",
        verify_model=None,
        escalate_unclear=False,
    )
    assert len(matched) == 1
    assert matched[0]["decision"] == "match"
    assert matched[0].get("match_subtype") == "directed_at_recipient"


def test_stage2_classify_third_party_or_quoted_is_excluded(monkeypatch):
    monkeypatch.setattr(precision_search, "decide", _fake_decide("third_party_or_quoted", "quoted in news"))
    monkeypatch.setattr(precision_search, "_decision_bulk_model", lambda settings: "bulk_free")
    monkeypatch.setattr(precision_search, "_decision_verify_model", lambda settings: None)

    matched, unclear, excluded, _ = precision_search._stage2_classify(
        [_candidate("news article quotes a slur")],
        positive_criteria="targeted slurs",
        exclusion_criteria=None,
        bulk_model="bulk_free",
        verify_model=None,
        escalate_unclear=False,
    )
    assert len(matched) == 0
    assert len(excluded) == 1
    assert excluded[0]["decision"] == "excluded_other_sense"
    assert "third-party" in excluded[0]["reason"].lower() or "quoted" in excluded[0]["reason"].lower()


def test_stage2_classify_no_bulk_model_all_unclear(monkeypatch):
    monkeypatch.setattr(precision_search, "_decision_bulk_model", lambda settings: None)
    monkeypatch.setattr(precision_search, "_decision_verify_model", lambda settings: None)

    matched, unclear, excluded, receipts = precision_search._stage2_classify(
        [_candidate("some message")],
        positive_criteria=None,
        exclusion_criteria=None,
        bulk_model=None,
        verify_model=None,
        escalate_unclear=False,
    )
    assert len(matched) == 0
    assert len(unclear) == 1
    assert unclear[0]["decision"] == "unclear"
    assert "No decision model configured" in unclear[0]["reason"]
    assert len(excluded) == 0
    assert receipts[0]["model"] is None


# ---------------------------------------------------------------------------
# Stage 3: ontology_class save + reuse
# ---------------------------------------------------------------------------

def test_ontology_class_create_and_reuse(monkeypatch):
    written = {}

    def _fake_query_sql_sync(query, variables=None):
        if query.strip().upper().startswith("CREATE"):
            written["data"] = variables["data"]
            return [{"status": "OK", "result": [{"id": "ontology_class:abc"}] }]
        if "WHERE class_id" in query:
            cid = variables.get("id") if variables else None
            if cid == "my-class":
                return [{
                    "class_id": "my-class",
                    "name": "Death Threat",
                    "description": "{\"positive_criteria\": \"direct threats to kill\", \"exclusion_criteria\": \"idioms\", \"fuzzy_match\": true}",
                    "kind": "action",
                }]
            return []
        return []

    monkeypatch.setattr(precision_search, "query_sql_sync", _fake_query_sql_sync)

    # Create via the request model.
    body = PrecisionSearchRequest(
        query="die",
        ontology_class_id="my-class",
        context_turns=0,
        fuzzy_edit_distance=0,
        limit=10,
    )
    positive, exclusion, fuzzy = precision_search._load_ontology_criteria("my-class")
    assert positive == "direct threats to kill"
    assert exclusion == "idioms"
    assert fuzzy is True

    # Create a new ontology class row.
    created = precision_search._ontology_class_create(
        type("OCR", (), {
            "class_id": "new-class", "name": "New Class", "description": "desc",
            "kind": "action", "domain": None, "positive_criteria": "pc",
            "exclusion_criteria": "ec", "surface_hints": "sh", "fuzzy_match": False,
            "required_scope": "rs",
        })()
    )
    assert created["class_id"] == "new-class"
    assert created["name"] == "New Class"
    assert "pc" in created["description"]
    assert written["data"]["class_id"] == "new-class"

    # Unknown class id degrades gracefully.
    pos, exc, fz = precision_search._load_ontology_criteria("does-not-exist")
    assert pos is None and exc is None and fz is True


def test_ontology_class_create_degrades_without_db(monkeypatch):
    def _raise(*args, **kwargs):
        raise precision_search.AnalysisDBConfigError("no url")

    monkeypatch.setattr(precision_search, "query_sql_sync", _raise)
    # Degrades to empty list instead of raising.
    rows = precision_search._ontology_class_rows()
    assert rows == []


# ---------------------------------------------------------------------------
# GET /v1/work-products returns all 8 WP01-WP08 statuses
# ---------------------------------------------------------------------------

def test_work_products_returns_eight_wps(monkeypatch):
    from server.api import intermediate_routes

    monkeypatch.setattr(
        intermediate_routes, "_principal",
        lambda request, **kw: ("matt", "matter-1"),
    )

    class FakeStore:
        def list_publications(self, *, matter_ref, container_ref, package_ids):
            return {"items": [], "truncated": False}

        def read(self, publication_id, *, matter_ref, container_ref):
            raise LookupError("no saved publication yet")

    monkeypatch.setattr("server.analysis.intermediate.store.IntermediateStore", FakeStore)

    request = _make_request()
    result = intermediate_routes.work_products(request)

    assert result["count"] == 8
    wp_ids = [item["wp_id"] for item in result["items"]]
    assert wp_ids == ["WP01", "WP02", "WP03", "WP04", "WP05", "WP06", "WP07", "WP08"]
    expected_keys = [
        "evidence_assertions", "chronology_events", "people_witnesses",
        "parenting_orders", "issues_proof", "investigation_discovery",
        "case_strategy", "litigation_package",
    ]
    assert [item["key"] for item in result["items"]] == expected_keys
    for item in result["items"]:
        assert item["evidence_promoted"] is False
        assert item["record_count"] == 0
        assert item["open_items"] == 0


def test_work_products_reports_live_counts_when_publication_exists(monkeypatch):
    from server.api import intermediate_routes

    monkeypatch.setattr(
        intermediate_routes, "_principal",
        lambda request, **kw: ("matt", "matter-1"),
    )

    class FakeStore:
        def __init__(self, workspace):
            self.ws = workspace

        def list_publications(self, *, matter_ref, container_ref, package_ids):
            return {"items": [{"publication_id": "pub-1", "digest": "digest-1"}], "truncated": False}

        def read(self, publication_id, *, matter_ref, container_ref):
            class FakeBundle:
                phase = "context"
                records = []
            return {
                "publication_id": "pub-1",
                "digest": "digest-1",
                "bundle": FakeBundle(),
            }

    monkeypatch.setattr("server.analysis.intermediate.store.IntermediateStore", FakeStore)
    import server.analysis.intermediate.views as views_mod
    monkeypatch.setattr(
        views_mod,
        "render_living_views",
        lambda bundle: [
            {"id": "evidence_assertions", "title": "Evidence and Assertions",
             "records": [{"type": "assertion"}, {"type": "recollection"}],
             "evidence_promoted": False},
            {"id": "chronology_events", "title": "Chronology and Events",
             "records": [], "evidence_promoted": False},
            {"id": "people_witnesses", "title": "People and Witnesses",
             "records": [], "evidence_promoted": False},
            {"id": "parenting_orders", "title": "Parenting and Orders",
             "records": [], "evidence_promoted": False},
            {"id": "issues_proof", "title": "Issues and Proof",
             "records": [], "evidence_promoted": False},
            {"id": "investigation_discovery", "title": "Investigation and Discovery",
             "records": [], "evidence_promoted": False},
            {"id": "case_strategy", "title": "Case Strategy",
             "records": [], "evidence_promoted": False},
            {"id": "litigation_package", "title": "Litigation and Hearing Package",
             "records": [], "evidence_promoted": False},
        ],
    )

    request = _make_request()
    result = intermediate_routes.work_products(request)

    assert result["count"] == 8
    by_key = {item["key"]: item for item in result["items"]}
    assert by_key["evidence_assertions"]["record_count"] == 2
    assert by_key["evidence_assertions"]["updated_at"] == "digest-1"
    assert by_key["chronology_events"]["record_count"] == 0
