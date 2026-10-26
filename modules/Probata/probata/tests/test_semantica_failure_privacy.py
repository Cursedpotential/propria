"""Keep literal support in results and source text out of extraction errors."""

from __future__ import annotations

import json
import traceback
from hashlib import sha256

import pytest
from pydantic import ValidationError

from server.analysis.semantica_contracts import EventSourceSupport, ExtractionBatch, ExtractionRecord
from server.analysis.semantica_worker import SemanticaPatternWorker
from server.tools.extractors.entity_events.pages import Message
from server.tools.extractors.entity_events.semantica_extractor import extract_page

SENTINEL = "SECRET42_UNMISTAKABLE_SOURCE_93b8"


def _record(key: str, text: str) -> ExtractionRecord:
    return ExtractionRecord(
        source_raw_id=key,
        content=text,
        content_sha256=sha256(text.encode()).hexdigest(),
        provenance_ref=f"fixture://failure-privacy/{key}",
    )


def _batch(*records: ExtractionRecord) -> ExtractionBatch:
    return ExtractionBatch(batch_id="privacy", matter_id="synthetic", records=records)


@pytest.mark.parametrize("mode", ("validation", "upstream", "unformattable"))
def test_source_never_enters_worker_or_adapter_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    mode: str,
) -> None:
    bad = _record("failed-id", f"{SENTINEL} Acme Corp acquired Apple Inc. in 2024.")
    good = _record("successful-id", f"😀 Acme Corp acquired Apple Inc. in 2023. {SENTINEL}")
    worker = SemanticaPatternWorker()
    expected = worker.extract(_batch(good))
    original = SemanticaPatternWorker._events

    class UnformattableError(Exception):
        def __str__(self) -> str:
            raise AssertionError("exception text must never be inspected")

    def fail(self: SemanticaPatternWorker, record: ExtractionRecord):
        result = original(self, record)
        if record.source_raw_id != bad.source_raw_id:
            return result
        if mode == "upstream":
            raise RuntimeError(f"upstream leaked input_value={record.content}")
        if mode == "unformattable":
            raise UnformattableError(record.content)
        support = result[0][0].source_support.model_dump()
        support["raw_time"] = "absent raw time"
        EventSourceSupport.model_validate(support)
        raise AssertionError("invalid support unexpectedly passed")

    monkeypatch.setattr(SemanticaPatternWorker, "_events", fail)
    partial = worker.extract(_batch(bad, good))
    assert len(partial.failures) == 1 and partial.source_count == 2
    assert partial.failures[0].error == "semantica_record_extraction_failed"
    for family in ("entities", "facts", "events", "rejections"):
        assert getattr(partial, family) == getattr(expected, family)
    assert partial.events[0].source_support.source.evidence_quote == good.content
    assert SENTINEL in partial.events[0].source_support.source.evidence_quote
    failure_json = json.dumps([failure.model_dump() for failure in partial.failures])
    assert SENTINEL not in failure_json and "input_value" not in failure_json
    assert worker.extract(_batch(bad, good)) == partial

    with pytest.raises(RuntimeError) as caught:
        extract_page([Message(bad.source_raw_id, 1, None, bad.content)], 0)
    assert str(caught.value) == "semantica failed on failed-id: semantica_record_extraction_failed"
    assert caught.value.__cause__ is None and caught.value.__context__ is None
    error_channel = json.dumps({"error": str(caught.value), "trace": traceback.format_exception(caught.value)})
    assert SENTINEL not in error_channel and "input_value" not in error_channel
    captured = capsys.readouterr()
    assert SENTINEL not in captured.out + captured.err + caplog.text


def test_support_validation_message_hides_pydantic_input() -> None:
    record = _record("support", f"{SENTINEL} Acme Corp acquired Apple Inc. in 2024.")
    event = SemanticaPatternWorker().extract(_batch(record)).events[0]
    support = event.source_support.model_dump()
    support["raw_time"] = "not in source"
    with pytest.raises(ValidationError) as caught:
        EventSourceSupport.model_validate(support)
    assert SENTINEL not in str(caught.value)
    assert "input_value" not in str(caught.value)
    # This is defense in depth only: do not serialize errors()/exception objects.
