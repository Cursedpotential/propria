"""S5's one pack mapping, its writer selection and the native Brain commit (TASK-22).

Byline: Claude Code · Opus 5.5 · 2026-11-29. The mapping is the real file in the Brain fork; the Brain is a recorder
of the review route and audit view. Live proof needs Matt's P3 decision on the deployed run.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("temporalio")
from temporalio.exceptions import ApplicationError

from server.temporal.package_analysis_mapping import MAPPING_ENV, load_mapping
from server.temporal.package_analysis_projection import selected_type
from server.temporal.package_brain_commit import COMMIT_KEY_ENV, commit_client, commit_reviewed

MAPPING = Path(__file__).resolve().parents[1] / "modules/forks/inite-brain/propria/pack-mapping.json"


def _mapping():
    return load_mapping({MAPPING_ENV: str(MAPPING)})


def test_a_general_run_maps_by_the_namespaced_predicate_it_emitted() -> None:
    mapping = _mapping()
    fact = {"kind": "fact", "payload": {"predicate": "ai_personal_history__alleges"}}
    rule = mapping.rule(mapping.predicate_of(fact, "_general"))
    assert rule is not None and (rule.record_type, rule.table) == ("assertion", "analysis/main.claim")
    assert rule.field("statement_kind", {}) == "allegation"  # a quoted literal in the file
    assert rule.field("proposition", {"statement": "she said so"}) == "she said so"  # a named payload key
    bare = {"kind": "fact", "payload": {"predicate": "said"}}
    assert mapping.predicate_of(bare, "_general") == "_general__said" and mapping.rule("_general__said") is None
    assert mapping.predicate_of({"kind": "entity", "payload": {"name": "x"}}, "_general") is None
    assert mapping.version.startswith("2:")


def test_writer_selection_follows_the_mapping_and_holds_what_has_no_writer() -> None:
    mapping = _mapping()
    claim = {"rule": mapping.rule("ai_personal_history__asserts")}
    event = {"rule": mapping.rule("ai_personal_history__event_occurred")}
    issue = {"rule": mapping.rule("ai_legal_strategy__raises_issue")}
    assert selected_type(claim, {}) == ("claim", "claim", None)
    assert selected_type(event, {}) == ("event", None, None)
    kind, _, reason = selected_type(issue, {})
    assert kind is None and "issue" in reason and "analysis/main.issue" in reason
    assert selected_type(issue, {"kind": "ai_context"}) == ("claim", "ai_context", None)  # Matt's relabel wins


def test_missing_mapping_or_commit_key_refuses_s5() -> None:
    with pytest.raises(ApplicationError, match=MAPPING_ENV):
        load_mapping({})
    with pytest.raises(ApplicationError, match=COMMIT_KEY_ENV) as refused:
        commit_client({})
    assert refused.value.non_retryable


class Brain:
    """Records review posts; the audit view reflects what each review committed or rejected."""

    def __init__(self, rows: dict[str, dict[str, Any]]) -> None:
        self.rows, self.posts = rows, []

    def get(self, path: str) -> dict[str, Any]:
        assert path.endswith("/candidates")
        return {"candidates": [{"id": cid, **row} for cid, row in self.rows.items()]}

    def review(self, document_id: str, body: dict[str, Any]) -> dict[str, Any]:
        self.posts.append((document_id, body))
        for cid in body["approve"]:
            self.rows[cid] = {"status": "committed", "commitRef": f"fact:{cid}"}
        for cid in body["reject"]:
            self.rows[cid] = {"status": "rejected"}
        return {"replayed": False}


def test_commit_reviews_once_per_document_reads_commit_refs_back_and_replays_safely() -> None:
    brain = Brain({"a": {"status": "pending"}, "b": {"status": "pending"}, "c": {"status": "pending"}})
    first = commit_reviewed(brain, "dec_1", "keycloak:matt", {"source_document:x": (["a"], ["b"])})
    assert first["source_document:x"]["a"] == {"status": "committed", "commitRef": "fact:a"}
    assert first["source_document:x"]["b"]["status"] == "rejected"
    assert brain.posts == [("source_document:x", {"decisionId": "dec_1/source_document:x", "approve": ["a"],
                                                  "reject": ["b"], "decidedBy": "keycloak:matt"})]
    again = commit_reviewed(brain, "dec_1", "keycloak:matt", {"source_document:x": (["a"], ["b"])})
    assert again == first and len(brain.posts) == 1  # a retried S5 does not post settled candidates again
    assert brain.rows["c"]["status"] == "pending"  # Not now: never listed, stays held
