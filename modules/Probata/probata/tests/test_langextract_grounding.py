"""U14 strict occurrence grounding with synthetic messages and recorded providers.

Uses the real pinned LangExtract data/provider/resolver and shared page builder.
No model endpoint, real credentials, database or Temporal server is contacted.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from langextract import data
from langextract.core import exceptions

from server.tools.extractors.entity_events import langextract_extractor as lx
from server.tools.extractors.entity_events import pages
from tests.test_entity_event_extractors import FakeClient, message


@pytest.fixture(autouse=True)
def no_ambient_config(monkeypatch):
    """Require explicit synthetic configuration instead of reading a mounted key."""

    def refuse():
        raise AssertionError("test attempted ambient model configuration")

    monkeypatch.setattr(lx, "config_from_env", refuse)


def render(window, extractions, after=-1):
    """Exercise the actual adapter and page builder for a synthetic window."""
    text, spans = lx.window_text(window)
    return lx.page_from_extractions(extractions, window, text, spans, after, version="1.7.0", model_id="fixture")


def extraction(surface, interval=None, kind="person"):
    """Build a real library extraction; intervals may intentionally be malformed."""
    return data.Extraction(extraction_class=kind, extraction_text=surface, char_interval=interval)


@pytest.mark.parametrize(
    "bounds",
    [
        (4, 0),
        (0, 0),
        (-1, 3),
        (0, 10**30),
        (True, 4),
        (0, False),
        (0.0, 4),
        (0, 4.0),
        ("0", 4),
        (0, "4"),
        (None, 4),
        (0, None),
        (None, None),
    ],
)
def test_invalid_supplied_interval_never_relocates(bounds):
    window = [message(0, "Emma Zoe"), message(1, "Emma")]
    _, spans = lx.window_text(window)
    start, end = bounds
    # Keep malformed types unchanged; valid integers are body-relative except negative.
    start = spans[0][0] + start if type(start) is int and start >= 0 else start
    end = spans[0][0] + end if type(end) is int and end >= 0 else end
    page = render(window, [extraction("Emma", data.CharInterval(start, end)), extraction("Zoe")])
    assert [p["name"] for p in page["people"]] == ["Zoe"]
    assert page["messages"] == 2 and page["last_ordinal"] == 1


@pytest.mark.parametrize("interval", [object(), {}, {"start_pos": 0}, SimpleNamespace(start_pos=0)])
def test_malformed_interval_is_not_absent(interval):
    assert render([message(0, "Emma")], [extraction("Emma", interval)])["people"] == []


@pytest.mark.parametrize("kind", ["person", "event"])
def test_mismatched_supplied_interval_cannot_move_to_another_message(kind):
    window = [message(0, "Else"), message(1, "Emma")]
    _, spans = lx.window_text(window)
    page = render(window, [extraction("Emma", data.CharInterval(*spans[0][:2]), kind)])
    assert page["people"] == [] and page["events"] == []


def test_mismatched_supplied_interval_cannot_move_within_message():
    window = [message(0, "Else Emma")]
    _, spans = lx.window_text(window)
    assert render(window, [extraction("Emma", data.CharInterval(spans[0][0], spans[0][0] + 4))])["people"] == []


@pytest.mark.parametrize("boundary", ["header", "recipient", "cross-message", "outside"])
def test_non_body_intervals_are_rejected(boundary):
    window = [message(0, "Emma", sender="Emma", recipients=("Emma",)), message(1, "Emma")]
    text, spans = lx.window_text(window)
    start, end = {
        "header": (0, 4),
        "recipient": (8, 12),
        "cross-message": (spans[0][0], spans[1][1]),
        "outside": (len(text), len(text) + 4),
    }[boundary]
    surface = text[start:end] if boundary != "outside" else "Emma"
    assert render(window, [extraction(surface, data.CharInterval(start, end))])["people"] == []


@pytest.mark.parametrize(
    "bodies,surface",
    [
        (["Emma Emma"], "Emma"),
        (["Emma", "Emma"], "Emma"),
        (["aaa"], "aa"),
        (["hello"], "hallucinated"),
        (["hello"], "self"),
        (["hello"], "+18105550101"),
    ],
)
def test_absent_interval_requires_one_exact_body_occurrence(bodies, surface):
    assert render([message(i, body) for i, body in enumerate(bodies)], [extraction(surface)])["people"] == []


def test_header_repeat_does_not_make_unique_body_ambiguous():
    window = [message(0, "Emma", sender="Emma", recipients=("Emma",))]
    assert render(window, [extraction("Emma")])["people"][0]["mentions"] == [
        {"record_id": window[0].record_id, "text": "Emma"}
    ]


@pytest.mark.parametrize("surface", ["😀", "e\u0301", "Emma", " Emma "])
def test_exact_unicode_codepoint_interval_preserves_literal_surface(surface):
    body = "😀 e\u0301 before " + surface + " after"
    window = [message(0, "unrelated"), message(1, body)]
    _, spans = lx.window_text(window)
    start = spans[1][0] + body.index(surface, len("😀 e\u0301 before "))
    page = render(window, [extraction(surface, data.CharInterval(start, start + len(surface)))])
    assert page["people"][0]["mentions"] == [{"record_id": window[1].record_id, "text": surface}]


def test_aligned_second_repeat_stays_in_supplied_message():
    window = [message(0, "Emma"), message(1, "Emma Emma")]
    _, spans = lx.window_text(window)
    start = spans[1][0] + 5
    page = render(window, [extraction("Emma", data.CharInterval(start, start + 4))])
    assert page["people"][0]["mentions"][0]["record_id"] == window[1].record_id


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16-le"])
def test_byte_or_utf16_offsets_are_not_codepoint_offsets(encoding):
    window = [message(0, "😀 e\u0301 Emma tail")]
    text, spans = lx.window_text(window)
    prefix = text[: spans[0][0] + window[0].body.index("Emma")]
    start = len(prefix.encode(encoding)) // (2 if encoding == "utf-16-le" else 1)
    assert render(window, [extraction("Emma", data.CharInterval(start, start + 4))])["people"] == []


def test_missing_interval_attribute_uses_unique_literal_body():
    item = SimpleNamespace(extraction_class="person", extraction_text="Emma")
    assert render([message(0, "Emma")], [item])["people"][0]["name"] == "Emma"


@pytest.mark.parametrize("aligned", [True, False])
def test_normalized_newline_is_not_an_original_quote(aligned):
    window = [message(0, "Emma\nJones met Zoe")]
    _, spans = lx.window_text(window)
    start = spans[0][0]
    interval = data.CharInterval(start, start + 10) if aligned else None
    page = render(window, [extraction("Emma Jones", interval), extraction("Zoe")])
    assert [p["name"] for p in page["people"]] == ["Zoe"]


def test_changed_newline_occurrence_cannot_relocate_to_literal_repeat():
    window = [message(0, "Emma\nJones; Emma Jones")]
    _, spans = lx.window_text(window)
    start = spans[0][0]
    assert render(window, [extraction("Emma Jones", data.CharInterval(start, start + 10))])["people"] == []


def test_absent_interval_can_ground_literal_multiline_original():
    page = render([message(0, "Emma\nJones")], [extraction("Emma\nJones")])
    assert page["people"][0]["mentions"][0]["text"] == "Emma\nJones"


def test_aligned_quote_after_newline_keeps_codepoint_position():
    window = [message(0, "😀\nEmma\r\nZoe")]
    _, spans = lx.window_text(window)
    start = spans[0][0] + window[0].body.index("Zoe")
    assert render(window, [extraction("Zoe", data.CharInterval(start, start + 3))])["people"][0]["name"] == "Zoe"


@pytest.mark.parametrize("surface", [None, 42, "", "   "])
def test_invalid_surface_is_omitted_without_losing_neighbor(surface):
    page = render([message(0, "Zoe")], [extraction(surface), extraction("Zoe")])
    assert [p["name"] for p in page["people"]] == ["Zoe"]


@pytest.mark.parametrize("count", [0, 1, pages.PAGE_MESSAGES])
def test_page_accounting_and_schema_are_unchanged(count):
    window = [message(i + 8, "hello") for i in range(count)]
    page = render(window, [extraction("hallucinated")], after=7)
    assert page == pages.PageBuilder("langextract", "1.7.0", model_id="fixture").page(window, 7)


def recorded_model(replies):
    """Reuse the existing recording client with an explicit synthetic key/config."""
    config = lx.Config("https://fixture.invalid/v1", "fixture", "synthetic-key-only", 6000)
    model = lx.build_model(config)
    model._client = FakeClient(replies)
    return config, model


def test_real_library_resolver_and_provider_feed_grounded_page():
    reply = json.dumps(
        {
            "extractions": [
                {"person": "Emma", "person_attributes": {}},
                {"place": "Atlantis", "place_attributes": {}},
                {"event": "met Zoe", "event_attributes": {"title": "Meeting", "when": "today"}},
            ]
        }
    )
    config, model = recorded_model([(reply, "stop")])
    window = [message(0, "😀 e\u0301 Emma met Zoe today")]
    page = lx.extract_page(window, -1, config=config, model=model)
    assert page["extractor_version"] == "1.7.0"
    assert page["people"][0]["mentions"] == [{"record_id": window[0].record_id, "text": "Emma"}]
    assert page["places"] == []
    assert page["events"][0]["record_id"] == window[0].record_id
    assert len(model._client.requests) == 1


def test_real_resolver_normalized_newline_quote_is_rejected_with_neighbor_preserved():
    reply = json.dumps(
        {
            "extractions": [
                {"person": "Emma Jones", "person_attributes": {}},
                {"person": "Zoe", "person_attributes": {}},
            ]
        }
    )
    config, model = recorded_model([(reply, "stop")])
    page = lx.extract_page([message(0, "Emma\nJones met Zoe")], -1, config=config, model=model)
    assert [p["name"] for p in page["people"]] == ["Zoe"]
    assert len(model._client.requests) == 1


@pytest.mark.parametrize(
    "content,finish",
    [
        ("", "stop"),
        ("!!!!", "stop"),
        ('{"extractions": []}', "length"),
        ("{broken", "stop"),
        ("[]", "stop"),
    ],
)
def test_existing_invalid_reply_retry_remains_bounded(content, finish):
    good = '{"extractions": []}'
    _, model = recorded_model([(content, finish), (good, "stop")])
    assert model._process_single_prompt("short", {}).output == good
    assert len(model._client.requests) == 2
    assert model._client.requests[1]["extra_body"]["chat_template_kwargs"]["thinking"] is True


def test_timeout_propagates_without_extra_retry():
    _, model = recorded_model([])
    calls = []

    def timeout(**params):
        calls.append(params)
        raise TimeoutError("synthetic timeout")

    model._client.chat.completions.create = timeout
    with pytest.raises(exceptions.InferenceRuntimeError, match="synthetic timeout"):
        model._process_single_prompt("short", {})
    assert len(calls) == 1
