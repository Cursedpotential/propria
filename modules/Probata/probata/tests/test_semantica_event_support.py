"""Literal event support and unsupported-time preservation without a model or store."""

from __future__ import annotations

from hashlib import sha256

import pytest

from server.analysis.semantica_contracts import CandidateBatch, ExtractionBatch, ExtractionRecord
from server.analysis.semantica_worker import SemanticaPatternWorker
from server.vendored.semantica.semantica.semantic_extract.event_detector import Event


def _record(content: str, key: str = "event-source") -> ExtractionRecord:
    return ExtractionRecord(
        source_raw_id=key,
        content=content,
        content_sha256=sha256(content.encode()).hexdigest(),
        provenance_ref=f"fixture://u13-event-support/{key}",
    )


def _batch(*records: ExtractionRecord) -> ExtractionBatch:
    return ExtractionBatch(batch_id="u13-event-support", matter_id="synthetic", records=records)


@pytest.mark.parametrize(
    ("phrase", "raw_time", "interval_days"),
    (
        ("in 2024", "2024", 366),
        ("on January 2, 2024", "January 2, 2024", 1),
        ("on 01/02/2024", "01/02/2024", 1),
        ("yesterday", None, None),
        ("at an unknown time", None, None),
    ),
)
def test_real_detector_preserves_complete_literal_support(
    phrase: str, raw_time: str | None, interval_days: int | None
) -> None:
    record = _record(f"😀 e\u0301 Acme Corp acquired Apple Inc. {phrase}.\nUnverified source assertion.")
    worker = SemanticaPatternWorker()
    result = worker.extract(_batch(record))
    assert result.ok
    items = result.events if interval_days is not None else tuple(r for r in result.rejections if r.stage == "event")
    assert len(items) == 1
    support = items[0].source_support
    assert support is not None
    assert support.raw_time == raw_time
    assert support.trigger_text == "acquired"
    assert record.content[support.trigger_start : support.trigger_end] == support.trigger_text
    assert support.source.evidence_quote == record.content
    assert support.source.span_start == 0 and support.source.span_end == len(record.content)
    assert support.source.source_content_sha256 == record.content_sha256
    assert support.source.source_raw_id == record.source_raw_id
    assert support.source.source_provenance_ref == record.provenance_ref
    assert support.source.extractor_version == result.extractor_version
    if interval_days is not None:
        event = result.events[0]
        assert event.occurred_at is None
        assert (event.valid_to - event.valid_from).days == interval_days
    else:
        assert not result.events
        assert items[0].reason == "unresolved_event_time"
    assert CandidateBatch.model_validate_json(result.model_dump_json()) == result
    assert worker.extract(_batch(record)) == result


def test_relative_phrase_outside_detector_window_survives_without_guessed_time() -> None:
    content = "😀 Acme Corp acquired Apple Inc. " + "unspecified detail " * 15 + "the day after our meeting."
    record = _record(content)
    result = SemanticaPatternWorker().extract(_batch(record))
    assert result.ok and not result.events
    rejection = next(r for r in result.rejections if r.stage == "event")
    assert rejection.source_support.raw_time is None
    assert rejection.source_support.source.evidence_quote == content
    assert "the day after our meeting" in rejection.source_support.source.evidence_quote


@pytest.mark.parametrize("raw_time", ("yesterday", "2024-01-02T10:30:00Z", "sometime later", None))
def test_recorded_detector_values_are_retained_without_new_temporal_interpretation(
    monkeypatch: pytest.MonkeyPatch, raw_time: str | None
) -> None:
    # The actual detector does not identify relative or ISO point expressions.
    # Recorded Event outputs test adapter preservation, not extra donor coverage.
    record = _record(f"😀 Acme Corp acquired Apple Inc. {raw_time or 'time unstated'}.")
    start = record.content.index("acquired")
    event = Event("acquired", "acquisition", start, start + 8, time=raw_time)
    worker = SemanticaPatternWorker()
    monkeypatch.setattr(worker._event_detector, "detect_events", lambda _text: [event])
    result = worker.extract(_batch(record))
    assert result.ok and not result.events
    rejection = next(r for r in result.rejections if r.stage == "event")
    assert rejection.source_support.raw_time == raw_time
    assert rejection.source_support.source.evidence_quote == record.content
    assert rejection.reason == "unresolved_event_time"


@pytest.mark.parametrize("defect", ("trigger_text", "trigger_bounds", "raw_time"))
def test_invalid_literal_support_fails_atomically_and_keeps_neighbor(
    monkeypatch: pytest.MonkeyPatch, defect: str
) -> None:
    worker = SemanticaPatternWorker()
    bad = _record("Acme Corp acquired Apple Inc. in 2024.", "bad")
    good = _record("😀 Acme Corp acquired Apple Inc. in 2023.", "good")
    original = worker._event_detector.detect_events
    expected = worker.extract(_batch(good))

    def corrupt(text: str) -> list[Event]:
        events = original(text)
        if text == bad.content:
            if defect == "trigger_text":
                events[0].text = "invented"
            elif defect == "trigger_bounds":
                events[0].end_char = len(text) + 1
            else:
                events[0].time = "yesterday"
        return events

    monkeypatch.setattr(worker._event_detector, "detect_events", corrupt)
    result = worker.extract(_batch(bad, good))
    assert result.source_count == 2 and len(result.failures) == 1
    assert result.failures[0].source_raw_id == "bad"
    for family in ("entities", "facts", "events", "rejections"):
        assert getattr(result, family) == getattr(expected, family)
    assert worker.extract(_batch(bad, good)) == result


def test_old_event_and_rejection_payloads_remain_readable() -> None:
    worker = SemanticaPatternWorker()
    result = worker.extract(_batch(_record("Acme Corp acquired Apple Inc. in 2024.")))
    payload = result.model_dump(mode="json")
    for family in ("events", "rejections"):
        for item in payload[family]:
            item.pop("source_support")
    restored = CandidateBatch.model_validate(payload)
    assert restored.events[0].source_support is None
    assert restored.events[0].key == result.events[0].key
    assert restored.events[0].content_sha256 == result.events[0].content_sha256
