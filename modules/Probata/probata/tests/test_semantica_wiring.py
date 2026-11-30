"""Tests for governed Semantica worker and held projector wiring.

Byline: Claude Code · Fable 5 · 2026-07-29 (rewritten for the ADR-0040 cutover — the previous version tested the
retired Milvus lane and imported the deleted server.analysis.milvus_forensic).
Byline: Claude Code · Opus 5.5 · 2026-11-25 (the vector projector config and its tests removed; that store is dead).
Byline: Claude Code · Sonnet 5.5 · 2026-11-29 (the Neo4j graph projector config and its tests removed; Neo4j is dead).

The worker is credential-free and candidate-only. Secret references are names only.
"""

from __future__ import annotations

import importlib
from types import ModuleType
from typing import Callable, Iterator

import pytest

import server.analysis.semantica_wiring as sw


@pytest.fixture
def wiring(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., ModuleType]]:
    """Reload the wiring under a controlled env; teardown restores and reloads."""

    def load(**env: str) -> ModuleType:
        for key, val in env.items():
            monkeypatch.setenv(key, val)
        return importlib.reload(sw)

    yield load
    monkeypatch.undo()
    importlib.reload(sw)


# ---- worker boundary + downstream projection ------------------------------------


def test_seed_config_seeds_from_postgres_ontology(wiring: Callable[..., ModuleType]) -> None:
    cfg = wiring().seed_config()
    assert cfg["seed_from"] == "postgres"
    assert set(cfg["ontology_tables"]) == {
        "reference.behavior_category",
        "reference.detection_pattern",
        "reference.pattern_lexicon",
    }
    assert cfg["entity_tables"] == ["registry.entity", "registry.entity_alias"]
    assert cfg["seal_policy"] == "skip_sealed_lexicon"  # sealed REDACTED rows never enter the graph
    assert cfg["extend_not_replace"] is True


def test_full_wiring_is_candidate_only_and_credential_free(wiring: Callable[..., ModuleType]) -> None:
    m = wiring()
    w = m.full_wiring()
    assert w == m.worker_wiring()
    assert w["mode"] == "candidate_only"
    assert w["store_credentials"] == []
    assert w["fabricated_adjacency"] is False
    assert set(w["candidate_tables"]) == {
        "working.candidate_entity",
        "working.candidate_fact",
        "working.candidate_event",
    }
    assert "vector_store" not in w and "graph_store" not in w


def test_projection_wiring_is_separate_and_approval_gated(wiring: Callable[..., ModuleType]) -> None:
    m = wiring()
    w = m.projection_wiring()
    assert "vector_store" not in w
    assert "graph_store" not in w
    assert w["seed"] == m.seed_config()
    assert "approval" in w["deploy"].lower()


# ---- secrets: referenced by NAME, never inlined ----------------------------------


def test_no_secrets_referenced(wiring: Callable[..., ModuleType]) -> None:
    m = wiring()
    assert m.secrets_referenced() == []
    assert not hasattr(m, "graph_store_config")
    assert not hasattr(m, "projection_secrets_referenced")
