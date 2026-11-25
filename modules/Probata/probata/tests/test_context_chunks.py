"""Unit tests for server/context_chunks: chunk spans, the overlap rule, the chunk text guards and the NIM embedder.

Byline: Claude Code · Sonnet 5.5 · 2026-10-02
Updated: Claude Code · Opus 5.5 · 2026-11-25 — the chunk publication path (store, service, source, rechunk,
removal) and its tests are removed (its store is dead, owner 2026-11-24); the embedder takes its own EmbedConfig.

The chunker's model is replaced by a fake that cuts at known offsets (the span arithmetic is what is tested); the real
distilbert run is opt-in (CONTEXT_CHUNKS_TEST_NEURAL=1).
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import pairwise

import httpx
import pytest

from server.context_chunks.chunker import (
    CHUNKERS,
    chunk_spans,
    chunker_version,
    firsts_from_offsets,
    line_starts,
    spans_from_firsts,
    widen,
)
from server.context_chunks.config import EMBED_DIMENSIONS, EmbedConfig, load_embed_config
from server.context_chunks.embed import EmbedError, NimEmbedder
from server.context_chunks.render import BLANK_PLACEHOLDER, nim_input, one_line, render_line
from server.core.embedding_model import embedding_settings

T0 = datetime(2026, 1, 5, 14, 30, tzinfo=UTC)


@dataclass
class FakeChunk:
    start_index: int


class CutAt:
    """A chunker that starts a new chunk at every message index in ``cuts`` (offsets from the joined text)."""

    def __init__(self, cuts: list[int], lines_ref: list[str]):
        self.cuts, self.lines = cuts, lines_ref

    def chunk(self, text: str):
        starts = line_starts(self.lines)
        return [FakeChunk(starts[c]) for c in self.cuts]


def test_render_line_is_one_line_per_message_in_utc():
    assert render_line(T0, "Alice", "hi\nthere  you") == "[2026-01-05 14:30] Alice: hi there you"
    detroit = T0.astimezone(timezone_east())
    assert render_line(detroit, "Bob", "x") == "[2026-01-05 14:30] Bob: x"
    assert render_line(None, "", "") == "[unknown time] Unknown: (attachment)"
    assert "\n" not in render_line(T0, "A\nB", "a\r\nb")


def timezone_east():
    from datetime import timezone

    return timezone(timedelta(hours=-5))


def test_nim_input_guards():
    assert nim_input("see data:image/png;base64,AAA") == "see data: image/png;base64,AAA"
    assert nim_input("   \n") == BLANK_PLACEHOLDER
    assert nim_input("") == BLANK_PLACEHOLDER
    assert len(nim_input("x" * 9000)) == 8000
    assert one_line(None) == ""


def test_firsts_from_offsets_maps_to_messages_and_merges_mid_message_cuts():
    lines = ["aaaa", "bbbb", "cccc", "dddd"]
    starts = line_starts(lines)  # 0, 5, 10, 15
    assert firsts_from_offsets([0, 5, 15], starts) == [0, 1, 3]
    assert firsts_from_offsets([7, 12], starts) == [0, 1, 2]  # cuts inside messages 1 and 2; 0 is added
    assert firsts_from_offsets([5, 6, 7], starts) == [0, 1]  # three cuts in one message merge
    assert firsts_from_offsets([], starts) == [0]


def test_spans_partition_the_thread_then_widen_forward():
    spans = spans_from_firsts([0, 4, 9], 12)
    assert spans == [(0, 3), (4, 8), (9, 11)]
    assert widen(spans, 12, 2) == [(0, 5), (4, 10), (9, 11)]
    assert widen(spans, 12, 0) == spans


@pytest.mark.parametrize("seed", range(40))
def test_every_chunk_overlaps_the_next_by_at_least_two_messages(seed):
    rng = random.Random(seed)
    n = rng.randint(2, 80)
    cuts = sorted({0, *rng.sample(range(1, n), k=rng.randint(0, min(n - 1, 25)))})
    lines = [f"line {i}" for i in range(n)]
    spans = chunk_spans(lines, chunker=CutAt(cuts, lines), overlap=2)
    assert spans[0][0] == 0 and spans[-1][1] == n - 1
    covered = {i for a, b in spans for i in range(a, b + 1)}
    assert covered == set(range(n))  # nothing dropped
    for (a1, b1), (a2, b2) in pairwise(spans):
        shared = len(set(range(a1, b1 + 1)) & set(range(a2, b2 + 1)))
        assert shared >= min(2, n - a2), (spans, shared)
        assert a1 < a2  # chunk starts still advance


def test_chunk_spans_edge_cases():
    assert chunk_spans([], chunker=object()) == []
    assert chunk_spans(["one"], chunker=object()) == [(0, 0)]
    lines = ["a", "b"]
    assert chunk_spans(lines, chunker=CutAt([0, 1], lines), overlap=2) == [(0, 1), (1, 1)]


def test_toolbox_keeps_the_other_chonkie_chunkers_selectable_and_versions_name_the_construction():
    assert {
        "neural_distilbert",
        "neural_modernbert",
        "token_1000",
        "fast_1000",
        "sentence_1000",
        "recursive_1000",
    } <= set(CHUNKERS)
    v = chunker_version("neural_distilbert", 2)
    assert v.startswith("neural_distilbert|mirth/chonky_distilbert_base_uncased_1|chonkie-") and "overlap=2" in v
    assert chunker_version("neural_distilbert", 3) != v
    with pytest.raises(ValueError):
        chunker_version("nope")


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _cfg(**kw) -> EmbedConfig:
    return EmbedConfig(api_key="secret-key", **kw)


def test_embedder_batches_applies_the_input_guards_and_never_leaks_the_key():
    requests = []

    def handler(request):
        body = json.loads(request.content)
        requests.append((request, body))
        data = [{"index": i, "embedding": [0.0] * EMBED_DIMENSIONS} for i in range(len(body["input"]))]
        return httpx.Response(200, json={"data": list(reversed(data))})  # out of order: sorted back by index

    emb = NimEmbedder(_cfg(embed_batch=2), http=_client(handler), sleep=lambda s: None)
    out = emb.embed(["a data:image/png;base64,X", "", "plain", "x" * 9000, "last"])
    assert len(out) == 5 and emb.calls == 3 and emb.texts == 5
    inputs = [i for _, b in requests for i in b["input"]]
    assert inputs[0] == "a data: image/png;base64,X" and inputs[1] == BLANK_PLACEHOLDER and len(inputs[3]) == 8000
    body = requests[0][1]
    assert (
        body["model"] == embedding_settings().model and body["input_type"] == "passage" and body["truncate"] == "END"
    )
    assert requests[0][0].headers["authorization"] == "Bearer secret-key"
    assert "secret-key" not in repr(_cfg())


def test_embedder_retries_transient_errors_then_fails_without_the_key():
    attempts = []

    def flaky(request):
        attempts.append(1)
        return (
            httpx.Response(503, text="busy")
            if len(attempts) < 3
            else httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.0] * EMBED_DIMENSIONS}]})
        )

    assert len(NimEmbedder(_cfg(), http=_client(flaky), sleep=lambda s: None).embed(["x"])) == 1 and len(attempts) == 3
    dead = NimEmbedder(_cfg(), http=_client(lambda r: httpx.Response(500)), sleep=lambda s: None, retries=2)
    with pytest.raises(EmbedError) as caught:
        dead.embed(["x"])
    assert "secret-key" not in str(caught.value)
    short = NimEmbedder(_cfg(), http=_client(lambda r: httpx.Response(200, json={"data": []})), sleep=lambda s: None)
    with pytest.raises(EmbedError, match="0 vectors"):
        short.embed(["x"])


def test_load_embed_config_reads_the_registry_and_requires_a_key(tmp_path):
    with pytest.raises(RuntimeError, match="no NIM API key"):
        load_embed_config({})
    key = tmp_path / "k"
    key.write_text("abc\n", encoding="utf-8")
    cfg = load_embed_config({"CONTEXT_CHUNKS_EMBED_API_KEY_FILE": str(key)})
    settings = embedding_settings()
    assert cfg.api_key == "abc" and cfg.embed_model == settings.model and cfg.embed_dimensions == settings.dimensions
    assert cfg.embed_input_type == settings.input_type("passage") and "abc" not in repr(cfg)


@pytest.mark.skipif(os.environ.get("CONTEXT_CHUNKS_TEST_NEURAL") != "1", reason="downloads the distilbert model")
def test_neural_distilbert_cuts_a_real_thread_and_keeps_the_overlap():
    lines = [
        render_line(T0 + timedelta(minutes=i * (1 if i < 40 else 600)), "A" if i % 2 else "B", t)
        for i, t in enumerate(
            ["ok see you at six", "sounds good", "did you eat?", "yes thanks"] * 10
            + [
                "Court hearing is on the 14th about the custody order",
                "I got the notice",
                "Can you bring the papers",
                "Yes I will",
            ]
            * 10
        )
    ]
    spans = chunk_spans(lines, "neural_distilbert", 2)
    assert spans[0][0] == 0 and spans[-1][1] == len(lines) - 1
    for (a1, b1), (a2, b2) in pairwise(spans):
        assert len(set(range(a1, b1 + 1)) & set(range(a2, b2 + 1))) >= 2


class FakeNeural:
    """Behaves like the real Neural chunker on this stack: it only classifies the first ~600 characters it is given
    (about 512 tokens), and splits at every line that says NEWTOPIC."""

    class tokenizer:
        @staticmethod
        def count_tokens_batch(lines):
            return [len(line) // 3 + 1 for line in lines]

    def chunk(self, text):
        starts, position = [], 0
        for line in text.split("\n"):
            if "NEWTOPIC" in line and position < 600:
                starts.append(position)
            position += len(line) + 1
        return [FakeChunk(s) for s in starts] or [FakeChunk(0)]


def _topic_lines(n=600, every=37):
    return [f"[2026-01-05 14:{i % 60:02d}] A: {'NEWTOPIC ' if i and i % every == 0 else ''}msg {i}" for i in range(n)]


def test_unwindowed_neural_misses_every_split_past_the_first_window_and_windowing_finds_them():
    from server.context_chunks.chunker import TextEngine, WindowedNeural

    lines = _topic_lines()
    wanted = [i for i in range(len(lines)) if i and i % 37 == 0]
    whole = TextEngine(FakeNeural()).firsts(lines)
    assert max(whole) < 40 and len(whole) < 4  # the failure that was measured on the real model
    windowed = WindowedNeural(FakeNeural(), budget=150).firsts(lines)
    assert windowed == [0, *wanted]  # every split, exactly once, nothing invented


def test_windows_overlap_by_half_and_respect_the_token_budget():
    from server.context_chunks.chunker import WindowedNeural

    windows = WindowedNeural(FakeNeural(), budget=100).windows([10] * 95)
    assert windows[0] == (0, 10) and windows[1][0] == 5 and windows[-1][1] == 95
    assert all(e - s <= 10 for s, e in windows)
    assert WindowedNeural(FakeNeural(), budget=5).windows([10, 10, 10]) == [(0, 1), (1, 2), (2, 3)]  # one message each
    assert WindowedNeural(FakeNeural(), budget=500).windows([10, 10, 10]) == [(0, 3)]


def test_oversize_chunks_are_cut_evenly_at_message_boundaries():
    from server.context_chunks.chunker import split_oversize

    lines = ["x" * 99] * 40  # 100 characters each with the newline
    assert split_oversize([(0, 39)], lines, 1000) == [(0, 9), (10, 19), (20, 29), (30, 39)]
    assert split_oversize([(0, 39)], lines, 0) == [(0, 39)]  # disabled
    assert split_oversize([(0, 0)], ["y" * 5000], 1000) == [(0, 0)]  # one message is never cut
    assert split_oversize([(0, 3)], lines, 1000) == [(0, 3)]


def test_chunk_spans_cuts_an_oversize_chunk_before_widening_and_keeps_the_overlap():
    lines = ["z" * 199] * 60  # one 12000-character chunk
    spans = chunk_spans(lines, chunker=CutAt([0], lines), overlap=2, max_chars=5000)
    assert len(spans) >= 3 and all(sum(len(lines[i]) + 1 for i in range(a, b + 1)) <= 5000 + 3 * 200 for a, b in spans)
    for (a1, b1), (a2, b2) in pairwise(spans):
        assert len(set(range(a1, b1 + 1)) & set(range(a2, b2 + 1))) >= 2
