"""The approval Activities accept only exact references and register under the names the Go workflow calls.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S4). Pure checks, no network.
"""

import re
from pathlib import Path

import pytest

from casebible_index import temporal_worker as tw
from casebible_index.investigation.container_proposal_activities import (
    EXECUTE_ACTIVITY,
    REMIND_ACTIVITY,
    proposal_reference,
)

PROPOSAL = "prop_" + "a" * 32
DECISION = "dec_" + "b" * 32
ENGINE = Path(__file__).resolve().parents[4] / "Probata" / "probata" / "modules" / "engine"
GO = ENGINE / "studioproposal" / "workflow.go"


def test_references_are_returned_exactly():
    both = {"proposal_id": PROPOSAL, "decision_id": DECISION}
    assert proposal_reference(both, decision=True) == (PROPOSAL, DECISION)
    assert proposal_reference({"proposal_id": PROPOSAL}, decision=False) == (PROPOSAL, None)


@pytest.mark.parametrize(
    "command,decision",
    [
        ({"proposal_id": PROPOSAL}, True),
        ({"proposal_id": PROPOSAL, "decision_id": DECISION}, False),
        ({"proposal_id": PROPOSAL + "/../x", "decision_id": DECISION}, True),
        ({"proposal_id": PROPOSAL, "decision_id": "dec_" + "B" * 32}, True),
        ({"proposal_id": PROPOSAL, "decision_id": DECISION, "actor": "matt"}, True),
        ("prop", True),
    ],
)
def test_anything_else_is_refused(command, decision):
    with pytest.raises(ValueError):
        proposal_reference(command, decision=decision)


def test_names_match_the_go_workflow_and_are_registered():
    registered = {fn.__temporal_activity_definition.name for fn in tw.ACTIVITIES}
    assert {EXECUTE_ACTIVITY, REMIND_ACTIVITY} <= registered
    if GO.is_file():
        source = GO.read_text(encoding="utf-8")
        go = set(re.findall(r'(?:Execute|Remind)Activity\s*=\s*"([a-z_]+)"', source))
        assert go == {EXECUTE_ACTIVITY, REMIND_ACTIVITY}
        assert re.search(r'ActivityQueue\s*=\s*"superindex"', source)
