"""Check lossless browser revisions without rewriting arbitrary source metadata."""

import copy
import json

import pytest
from app.types.placement import PlanRequest, UnitEdit
from app.types.placement_revisions import placement_browser_record, revision_input
from pydantic import ValidationError


@pytest.mark.parametrize("value", [1, 2**53 - 1, "1", "9007199254740993", "9223372036854775807"])
def test_exact_browser_input_emits_integer_for_existing_go_contract(value):
    """Canonical decimal text survives decoding and becomes an exact Go JSON integer."""
    request = PlanRequest(
        operation_id="operation",
        unit_id="unit",
        content_version="version",
        member_revision=value,
        expected_revision=value,
    )
    payload = request.model_dump(mode="json")
    assert type(payload["expected_revision"]) is int
    assert payload["expected_revision"] == int(value)
    assert json.loads(json.dumps(payload))["member_revision"] == int(value)


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        1.0,
        9007199254740993,
        "1.0",
        "01",
        "+1",
        " 1",
        "1 ",
        "1e3",
        "-1",
        "9223372036854775808",
        "",
        None,
        "0",
        0,
    ],
)
def test_invalid_or_rounded_revision_fails_before_engine_dispatch(value):
    """Preserve positive field semantics while refusing rounded legacy numeric JSON."""
    with pytest.raises(ValidationError):
        PlanRequest(
            operation_id="operation",
            unit_id="unit",
            content_version="version",
            member_revision=value,
            expected_revision=value,
        )


def test_optional_member_revision_and_zero_transport_semantics_remain_distinct():
    """Nullable CAS input stays nullable; zero transport decoding does not relax field bounds."""
    edit = UnitEdit(unit_id="unit", expected_revision="1", expected_member_revision=None, decision_ref="decision")
    assert edit.expected_member_revision is None
    assert revision_input("0") == 0
    assert placement_browser_record("/units/unit", {"revision": 0}) == {"revision": "0"}


def test_known_dto_positions_only_and_browser_wire_precision():
    """Nested source/provider metadata stays unchanged even when it contains revision keys."""
    high = 9007199254740993
    metadata = {"revision": high, "member_revision": high, "provider": {"revision": high}, "bytes": high}
    unit = {"revision": high, "member_revision": high, "members": [copy.deepcopy(metadata)]}
    operation = {
        "revision": high,
        "plan": {
            "unit": unit,
            "request": {"member_revision": high, "expected_revision": high},
            "members": [copy.deepcopy(metadata)],
        },
        "metadata": copy.deepcopy(metadata),
    }
    original = copy.deepcopy(operation)
    for path in ["/plans", "/operations/operation", "/operations/operation/recover"]:
        wire = json.loads(json.dumps(placement_browser_record(path, operation)))
        assert wire["revision"] == str(high)
        assert wire["plan"]["unit"]["revision"] == str(high)
        assert wire["plan"]["unit"]["member_revision"] == str(high)
        assert wire["plan"]["request"]["member_revision"] == str(high)
        assert wire["plan"]["request"]["expected_revision"] == str(high)
        assert wire["metadata"] == metadata
        assert wire["plan"]["members"] == [metadata]
        assert wire["plan"]["unit"]["members"] == [metadata]
    assert operation == original
    assert placement_browser_record("/receipts/receipt", {"member_revision": high}) == {"member_revision": str(high)}
    assert placement_browser_record("/admission", {"receipt": {"member_revision": high}, "members": [metadata]}) == {
        "receipt": {"member_revision": str(high)},
        "members": [metadata],
    }


@pytest.mark.parametrize("value", [True, 1.0, "1", -1, 2**63])
def test_invalid_engine_revision_is_not_silently_stringified(value):
    """Do not turn a malformed engine number into apparently authoritative revision text."""
    with pytest.raises(ValueError):
        placement_browser_record("/units/unit", {"revision": value})


def test_actual_bff_route_serializes_losslessly_before_browser_json_parse(monkeypatch):
    """The real request/response boundary carries large CAS fields without numeric browser JSON."""
    from app.runtime import placement
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    high = 9007199254740993
    seen = []

    async def engine(method, path, body, **kwargs):
        seen.append(body)
        return {"revision": high, "plan": {"unit": {"revision": high, "member_revision": high}, "request": body}}

    monkeypatch.setattr(placement, "placement_request", engine)
    app = FastAPI()
    app.include_router(placement.router)
    body = {
        "operation_id": "operation",
        "unit_id": "unit",
        "content_version": "version",
        "member_revision": str(high),
        "expected_revision": str(high),
    }
    with TestClient(app) as client:
        response = client.post("/placement/plans", json=body)
        assert response.status_code == 201
        assert b'"revision":"9007199254740993"' in response.content
        assert b'"expected_revision":"9007199254740993"' in response.content
        assert seen[0]["expected_revision"] == high
        body["expected_revision"] = high
        assert client.post("/placement/plans", json=body).status_code == 422
        assert len(seen) == 1
