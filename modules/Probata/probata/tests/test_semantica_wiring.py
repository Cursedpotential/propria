"""Tests for governed Semantica worker and held projector wiring.

Byline: Claude Code · Fable 5 · 2026-07-29 (rewritten for the ADR-0040 cutover — the previous version tested the
retired Milvus lane and imported the deleted server.analysis.milvus_forensic).
Byline: Claude Code · Opus 5.5 · 2026-11-25 (the vector projector config and its tests removed; that store is dead).

The worker is credential-free and candidate-only. A separately approval-gated, platform-owned graph projector config
never crosses into Semantica. Secret references are names only.
"""

from __future__ import annotations

import importlib
import json
from types import ModuleType
from typing import Callable, Iterator

import pytest

import server.analysis.semantica_wiring as sw

_ENV_VARS = (
    "NEO4J_URI",
    "PLATFORM_NEO4J_PROJECTOR_DATABASE",
    "PLATFORM_NEO4J_PROJECTOR_USER",
    "PLATFORM_NEO4J_PROJECTOR_PASSWORD",
)


@pytest.fixture
def wiring(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., ModuleType]]:
    """Reload the wiring under a controlled env; teardown restores and reloads."""

    def load(**env: str) -> ModuleType:
        for var in _ENV_VARS:
            monkeypatch.delenv(var, raising=False)
        for key, val in env.items():
            monkeypatch.setenv(key, val)
        return importlib.reload(sw)

    yield load
    monkeypatch.undo()
    importlib.reload(sw)


# ---- held graph lane: platform-owned projector, never Semantica ----------------


def test_graph_store_defaults_and_isolation(wiring: Callable[..., ModuleType]) -> None:
    # uri asserted AGAINST the module's own default constant, not a second
    # hardcoded IP literal, so a host move needs zero test edits.
    m = wiring()
    cfg = m.graph_store_config()
    assert cfg["backend"] == "neo4j"  # DozerDB = Neo4j Community + multi-DB/RBAC
    assert cfg["uri"] == f"bolt://{m._DEFAULT_NEO4J_HOST}:7687"
    assert cfg["database"] == "evidence"  # ADR-0036 split — NOT graphiti's memory DB
    assert cfg["user"] == "platform_projector"
    assert cfg["password_env"] == "PLATFORM_NEO4J_PROJECTOR_PASSWORD"
    assert cfg["role"] == "writer"
    assert "0036" in cfg["isolation"]


def test_graph_store_reads_env_overrides(wiring: Callable[..., ModuleType]) -> None:
    cfg = wiring(
        NEO4J_URI="bolt://other-host:7688",
        PLATFORM_NEO4J_PROJECTOR_USER="svc",
        PLATFORM_NEO4J_PROJECTOR_DATABASE="forensics",
    ).graph_store_config()
    assert (cfg["uri"], cfg["user"], cfg["database"]) == ("bolt://other-host:7688", "svc", "forensics")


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
    assert w["graph_store"] == m.graph_store_config()
    assert w["seed"] == m.seed_config()
    assert "approval" in w["deploy"].lower()


# ---- secrets: referenced by NAME, never inlined ----------------------------------


def test_secrets_referenced_by_name_and_values_never_inlined(wiring: Callable[..., ModuleType]) -> None:
    m = wiring(PLATFORM_NEO4J_PROJECTOR_PASSWORD="NEO4J-SECRET-VALUE-3q1")
    assert m.secrets_referenced() == []
    assert m.projection_secrets_referenced() == ["PLATFORM_NEO4J_PROJECTOR_PASSWORD"]

    for dump in (json.dumps(m.full_wiring()), json.dumps(m.projection_wiring())):
        assert "NEO4J-SECRET-VALUE-3q1" not in dump, "secret value leaked into wiring config"

    w = m.projection_wiring()
    assert w["graph_store"]["password_env"] == "PLATFORM_NEO4J_PROJECTOR_PASSWORD"

    # Honest pin: the identifier half (user) IS embedded — it's an identifier,
    # not the secret; the password/key values never are.
    assert w["graph_store"]["user"] == "platform_projector"
