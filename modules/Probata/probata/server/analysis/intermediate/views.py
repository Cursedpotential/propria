"""Project the eight living outputs and exact dependency impact without model calls."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from server.contracts.intermediate import ExternalObject, IntermediateBundle, RevisionRef
from server.analysis.intermediate.validation import ref_key, references

LIVING_OUTPUTS = (
    (
        "evidence_assertions",
        "Evidence and Assertions",
        {
            "source_account",
            "assertion",
            "recollection",
            "behavior_observation",
            "behavior_annotation",
            "evidence_relation",
            "evidence_assessment",
            "review",
            "correction",
        },
    ),
    (
        "chronology_events",
        "Chronology and Events",
        {"event_candidate", "event_reconciliation", "association_candidate"},
    ),
    (
        "people_witnesses",
        "People and Witnesses",
        {"source_account", "assertion", "recollection", "behavior_observation"},
    ),
    ("parenting_orders", "Parenting and Orders", {"event_candidate", "issue", "condition", "assertion"}),
    (
        "issues_proof",
        "Issues and Proof",
        {"issue", "issue_analysis", "evidence_assessment", "evidence_relation", "pattern_hypothesis"},
    ),
    (
        "investigation_discovery",
        "Investigation and Discovery",
        {"question", "interest", "lead", "investigation_gap", "task"},
    ),
    (
        "case_strategy",
        "Case Strategy",
        {"theory", "interpretation", "assessment", "strategy", "condition", "decision", "draft_work", "draft_revision"},
    ),
    ("litigation_package", "Litigation and Hearing Package", {"report", "draft_work", "draft_revision", "review"}),
)


def render_living_views(bundle: IntermediateBundle) -> list[dict[str, Any]]:
    """Render bounded record views, retaining context phase and factual uncertainty.

    Input is an already authorized/validated selected bundle. Output has all eight
    homes, exact record revisions and explicit selection coverage. No persistence,
    model call, evidence promotion, release decision or completeness inference.
    """

    def selected(key: str, record: Any, kinds: set[str]) -> bool:
        if record.type not in kinds:
            return False
        if key == "parenting_orders":
            return bool(set(record.topics) & {"parenting", "parenting_time", "court_order", "custody"})
        return True

    return [
        {
            "id": key,
            "title": title,
            "phase": bundle.phase,
            "records": [record.model_dump(mode="json") for record in bundle.records if selected(key, record, kinds)],
            "coverage": "selected_bundle",
            "evidence_promoted": False,
            "status": "context_material" if bundle.phase == "context" else "analysis_material",
        }
        for key, title, kinds in LIVING_OUTPUTS
    ]


def affected_revisions(
    bundle: IntermediateBundle,
    external: list[ExternalObject],
    changed: list[RevisionRef],
    *,
    max_nodes: int = 5000,
) -> dict[str, Any]:
    """Find exact dependent revisions after a changed input, without rewriting them.

    Inputs: selected revision graph, resolved inputs and changed revisions. Output:
    shortest explicit dependency paths plus truncation state. Effects: none.
    Definitions, source spans, draft parents and typed semantic links all count.
    """
    reverse: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    local = {(record.item_id, record.revision_id) for record in bundle.records}
    nodes = [(ref_key(obj.ref), obj.payload) for obj in external]
    nodes += [((r.item_id, r.revision_id), r.model_dump(mode="json")) for r in bundle.records]
    for own, data in nodes:
        for ref in references(data):
            if ref_key(ref) != own:
                reverse[ref_key(ref)].add(own)
    starts = sorted({ref_key(ref) for ref in changed})
    queue = deque((key, [key]) for key in starts)
    seen = set(starts)
    paths = []
    while queue and len(seen) <= max_nodes:
        node, path = queue.popleft()
        for target in sorted(reverse[node]):
            if target in seen:
                continue
            seen.add(target)
            next_path = path + [target]
            queue.append((target, next_path))
            if target in local:
                paths.append(
                    {
                        "target_ref": {"item_id": target[0], "revision_id": target[1]},
                        "dependency_path": [{"item_id": a, "revision_id": b} for a, b in next_path],
                        "proposed_action": "recheck",
                    }
                )
    return {"affected": paths, "truncated": bool(queue), "history_rewritten": False}
