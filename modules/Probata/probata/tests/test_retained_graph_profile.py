"""Check exact graph profile and source coverage; synthetic in-memory data, no I/O."""

from __future__ import annotations

import copy
import hashlib
import json

import pytest

from server.analysis.retained_graph_profile import adapt
from server.analysis.retained_result_io import ResultInvalid


def fixture():
    """Return actual v2-shaped literal support; no inputs/effects, output result object."""
    span = {
        "master_id": "master:a",
        "generation": 1,
        "unit_id": "unit:a",
        "source_refs": [{"source_id": "native:a", "locator": "/mapping/a"}],
        "content_pointer": "/content/0/text",
        "text_length": 10,
        "start": 0,
        "end": 4,
        "span_unit": "unicode_codepoint",
    }
    return {
        "extractor": "go-kimi-k3",
        "extractor_version": "retained-window/v2",
        "classification": "ai_context",
        "status": "partial",
        "people": [
            {
                "name": "Alex",
                "aliases": [],
                "mentions": [{"record_id": "unit:a", "text": "Alex", "source_spans": [span]}],
            }
        ],
        "places": [],
        "organizations": [],
        "events": [],
        "statements": [],
        "relationships": [],
        "family_coverage": {"graph_endpoint_mapping": "unsupported"},
        "outcomes": [{"unit_id": "unit:a", "status": "processed", "shown_codepoints": 6, "total_codepoints": 10}],
        "model_id": "pinned-model",
        "reason": "partial_body",
        "attempts": 1,
        "predicate_vocabulary": {"opaque": ["reports"]},
        "unknown_future_metadata": {"keep": True},
    }


def convert(body, **overrides):
    """Call adapter with exact raw pins; inputs body/overrides, output adapter, no effects."""
    raw = json.dumps(body, indent=2).encode()
    return adapt(
        raw,
        **{
            "profile": "retained-window/v2",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "byte_length": len(raw),
            **overrides,
        },
    )


def test_lossless_metadata_and_distinct_digests():
    """Preserve every field and distinguish raw bytes; no inputs/effects, output assertions."""
    body = fixture()
    result = convert(body)
    assert json.loads(result.payload) == body
    assert result.payload_sha256 == hashlib.sha256(result.payload).hexdigest()
    assert result.raw_sha256 != result.payload_sha256
    assert body["outcomes"][0]["shown_codepoints"] == 6


@pytest.mark.parametrize(
    "change",
    [
        "missing_family",
        "missing_support",
        "outside_prefix",
        "foreign_unit",
        "duplicate_outcome",
        "wrong_classification",
    ],
)
def test_reject_incompatible_coverage(change):
    """Reject unsupported profiles without fabrication; inputs scenario, output assertions, no effects."""
    body = copy.deepcopy(fixture())
    span = body["people"][0]["mentions"][0]["source_spans"][0]
    if change == "missing_family":
        del body["relationships"]
    elif change == "missing_support":
        body["people"][0]["mentions"][0]["source_spans"] = []
    elif change == "outside_prefix":
        span["end"] = 8
    elif change == "foreign_unit":
        span["unit_id"] = "unit:foreign"
    elif change == "duplicate_outcome":
        body["outcomes"].append(body["outcomes"][0])
    else:
        body["classification"] = "evidence"
    with pytest.raises(ResultInvalid):
        convert(body)


def test_refuse_page_envelope_and_wrong_raw_pin():
    """Refuse incompatible page and pin; no inputs/effects, output assertions."""
    with pytest.raises(ResultInvalid, match="unsupported graph result profile"):
        convert({"page": {}, "support": {}}, profile="retained-page-v3")
    with pytest.raises(ResultInvalid):
        convert(fixture(), sha256="0" * 64)
    raw = b" " * (4 * 1024 * 1024 + 1)
    with pytest.raises(ResultInvalid):
        adapt(raw, profile="retained-window/v2", sha256=hashlib.sha256(raw).hexdigest(), byte_length=len(raw))


def test_partial_source_prefix_remains_partial():
    """Accept grounded prefix while retaining partial coverage; no inputs/effects, output assertions."""
    body = fixture()
    body["outcomes"][0].update(status="partial", code="prefix_only")
    assert json.loads(convert(body).payload)["outcomes"] == body["outcomes"]


def test_ambiguous_json_is_not_losslessly_adaptable():
    """Reject duplicate keys rather than drop one; no inputs/effects, output assertions."""
    raw = b'{"extractor":"one","extractor":"two"}'
    with pytest.raises(ResultInvalid, match="duplicate"):
        adapt(raw, profile="retained-window/v2", sha256=hashlib.sha256(raw).hexdigest(), byte_length=len(raw))
