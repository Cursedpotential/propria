"""Record-level failure isolation over the actual vendored Semantica methods.

Synthetic human and raw AI-shaped text exercises only the existing pure worker
contract. These fixtures do not authorize normalized AI rows or prove a native
retained-source adapter, persistence, or live extraction acceptance.
"""

from __future__ import annotations

from hashlib import sha256

import pytest

from server.analysis.semantica_contracts import ExtractionBatch, ExtractionRecord
from server.analysis.semantica_worker import SemanticaPatternWorker

FAMILIES = ("entities", "facts", "events", "rejections")


def _record(key: str, content: str) -> ExtractionRecord:
    return ExtractionRecord(
        source_raw_id=key,
        content=content,
        content_sha256=sha256(content.encode("utf-8")).hexdigest(),
        provenance_ref=f"fixture://u13/{key}",
    )


def _batch(records: tuple[ExtractionRecord, ...]) -> ExtractionBatch:
    return ExtractionBatch(batch_id="u13-atomicity", matter_id="synthetic", records=records)


@pytest.fixture
def records() -> tuple[ExtractionRecord, ...]:
    return (
        _record("human", "😀 Acme Corp was acquired by Apple Inc. in 2024."),
        _record("failure", "Acme Corp was acquired by Apple Inc. in 2023."),
        _record("raw-ai-text", "user: Apple Inc. was founded by Steve Jobs in 1976.\nassistant: Unverified account."),
    )


@pytest.mark.parametrize("stage", ("_entities", "_relations", "_events"))
@pytest.mark.parametrize("failed_position", (0, 1, 2))
def test_failed_record_publishes_no_products_and_preserves_successes(
    monkeypatch: pytest.MonkeyPatch,
    records: tuple[ExtractionRecord, ...],
    stage: str,
    failed_position: int,
) -> None:
    worker = SemanticaPatternWorker()
    good = (records[0], records[2])
    ordered = list(good)
    ordered.insert(failed_position, records[1])
    complete = worker.extract(_batch(tuple(ordered)))
    expected = worker.extract(_batch(good))
    assert complete.ok and expected.ok
    assert all(getattr(expected, family) for family in FAMILIES)
    original = getattr(worker, stage)
    visits: list[str] = []

    def fail_after_extract(record: ExtractionRecord, *args: object) -> object:
        products = original(record, *args)
        visits.append(record.source_raw_id)
        if record.source_raw_id == "failure":
            raise RuntimeError(f"injected after {stage}")
        return products

    with monkeypatch.context() as patch:
        patch.setattr(worker, stage, fail_after_extract)
        partial = worker.extract(_batch(tuple(ordered)))
        retry = worker.extract(_batch(tuple(ordered)))

    assert partial.model_dump(mode="json") == retry.model_dump(mode="json")
    assert partial.ok is False
    assert partial.source_count == 3
    assert len(partial.failures) == 1
    assert partial.failures[0].model_dump() == {
        "source_raw_id": "failure",
        "stage": "extract",
        "error": "semantica_record_extraction_failed",
    }
    assert visits == [record.source_raw_id for record in ordered] * 2
    for family in FAMILIES:
        # Equality includes order, exact provenance, keys, quotes and all spans.
        assert getattr(partial, family) == getattr(expected, family)
    assert worker.extract(_batch(tuple(ordered))) == complete
    recovered = worker.extract(_batch((records[1],)))
    assert recovered.ok and recovered.source_count == 1
    for family in FAMILIES:
        expected_recovered = tuple(
            product
            for product in getattr(complete, family)
            if (product.source_raw_id if family == "rejections" else product.provenance.source_raw_id) == "failure"
        )
        assert getattr(recovered, family) == expected_recovered


def test_all_failed_records_have_only_failure_accounting(
    monkeypatch: pytest.MonkeyPatch, records: tuple[ExtractionRecord, ...]
) -> None:
    worker = SemanticaPatternWorker()
    original = worker._events

    def fail_after_events(record: ExtractionRecord) -> None:
        original(record)
        raise RuntimeError("event conversion failed")

    monkeypatch.setattr(worker, "_events", fail_after_events)
    result = worker.extract(_batch(records))
    assert result.source_count == len(result.failures) == 3
    assert [failure.source_raw_id for failure in result.failures] == [record.source_raw_id for record in records]
    assert not result.ok
    assert all(getattr(result, family) == () for family in FAMILIES)


def test_successful_unicode_spans_and_unresolved_event_rejection_are_preserved() -> None:
    record = _record("unicode", "😀 Acme Corp was acquired by Apple Inc. yesterday.")
    result = SemanticaPatternWorker().extract(_batch((record,)))
    assert result.ok and result.source_count == 1
    assert result.entities and result.facts
    assert result.events == ()
    assert any(rejection.reason == "unresolved_event_time" for rejection in result.rejections)
    for candidate in result.entities:
        provenance = candidate.provenance
        assert record.content[provenance.span_start : provenance.span_end] == provenance.evidence_quote
        assert provenance.source_provenance_ref == record.provenance_ref
        assert provenance.source_content_sha256 == record.content_sha256
