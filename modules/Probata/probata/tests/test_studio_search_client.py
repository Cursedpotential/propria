"""Inside the Platform API, Container Studio's copy-quality and copies lookups run in this process (Matt 2026-11-25
00:02: "125 kb shouldn't take 90 seconds to open"); only name search and status go over HTTP, to PLATFORM_API_URL.
The search module's own functions are replaced by recorders here: their Delta reads are tested in the Workbench API.
> _Byline: Claude Code · Opus 5.5 · 2026-11-25_
"""
from __future__ import annotations

import pytest

pytest.importorskip("propria_containerkit")
pytest.importorskip("app.service.search_copies")

from propria_containerkit import catalog  # noqa: E402
from propria_containerkit.quality import QUALITY_FIELDS  # noqa: E402
from server.studio.search_client import InProcessSearchClient  # noqa: E402


def test_quality_and_copies_never_leave_the_process(monkeypatch):
    monkeypatch.setenv(catalog.PLATFORM_API_ENV, "http://127.0.0.1:8000")
    monkeypatch.delenv("CS_SOURCE_BUCKET", raising=False)
    client = InProcessSearchClient()
    batches: list[tuple[str, int]] = []

    def quality(bucket, keys):
        batches.append((bucket, len(keys)))
        return [{"key": k, "copy_quality": "empty", "quality_basis": "b", "good_copy_sha1": None, "extra": 1}
                for k in keys if k.endswith("0")]

    client._quality = quality
    client._copies = lambda sha1, md5, limit, include_bad: {"items": [{"key": "x"}], "omitted_bad": 0}
    assert client._search_module() == (client._copies, quality)  # once set, never re-imported
    keys = [f"k{i}" for i in range(catalog.QUALITY_BATCH + 10)]
    answer = client.quality(keys)
    assert [n for _b, n in batches] == [catalog.QUALITY_BATCH, 10]
    assert {b for b, _n in batches} == {catalog.WorkbenchSearchClient.quality.__defaults__[0]}
    assert all(set(row) == set(QUALITY_FIELDS) for row in answer.values()) and "k0" in answer and "k1" not in answer
    assert client.copies_answer(sha1="ab" * 20)["count"] == 1


def test_the_mount_registers_the_in_process_client(monkeypatch):
    monkeypatch.setenv(catalog.PLATFORM_API_ENV, "http://127.0.0.1:8000")
    monkeypatch.setattr(catalog, "_client_factory", None)
    catalog.use_search_client(InProcessSearchClient)
    assert isinstance(catalog.search_client(), InProcessSearchClient)
