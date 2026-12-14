"""Parity and unified DB-client tests for analysis/main schema reconciliation (Stele TASK-310 / T2)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from server.analysis.surreal_client import (
    AnalysisDBConfig,
    AnalysisDBConfigError,
    load_analysis_db_config,
)
from server.contracts.intermediate import IntermediateBundle
from server.contracts.intermediate_graph import BehaviorObservation
from server.contracts.intermediate_payloads import RecordEffectiveInterval

PROBATA_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_ROOT = PROBATA_ROOT / "sql" / "surreal" / "analysis-main" / "database" / "schema"
SEEDS_ROOT = PROBATA_ROOT / "sql" / "surreal" / "analysis-main" / "database" / "seed"
FIXTURES_ROOT = PROBATA_ROOT / "tests" / "fixtures" / "intermediate"


def _extract_surql_string_union(surql: str, field_name: str) -> set[str]:
    match = re.search(rf"DEFINE FIELD OVERWRITE {re.escape(field_name)} ON [A-Za-z0-9_]+ TYPE ([^;]+);", surql)
    assert match, f"Missing DEFINE FIELD {field_name}"
    type_expr = match.group(1)
    # Strip trailing ASSERT / DEFAULT / COMMENT / PERMISSIONS clauses
    type_expr = re.split(r"\b(?:ASSERT|DEFAULT|COMMENT|PERMISSIONS|READONLY|VALUE)\b", type_expr)[0]
    return set(re.findall(r"'([^']+)'", type_expr))


def test_behavior_observation_knowledge_basis_matches_pydantic_and_fixture():
    surql = (SCHEMA_ROOT / "tables" / "behavior_observation.surql").read_text(encoding="utf-8")
    surql_values = _extract_surql_string_union(surql, "knowledge_basis")
    expected = {
        "recorded_communication",
        "reported_firsthand_observation",
        "recollection",
        "reported_by_another",
        "unknown",
    }
    assert surql_values == expected

    bundle = IntermediateBundle.model_validate(json.loads((FIXTURES_ROOT / "behavior.json").read_text(encoding="utf-8")))
    observations = [r for r in bundle.records if isinstance(r, BehaviorObservation)]
    assert observations
    for obs in observations:
        assert obs.knowledge_basis in surql_values


def test_time_bound_precision_matches_record_effective_interval():
    types_surql = (SCHEMA_ROOT / "00_types.surql").read_text(encoding="utf-8")
    m = re.search(r"precision:\s*([^,}]+)", types_surql)
    assert m
    surql_precisions = set(re.findall(r"'([^']+)'", m.group(1)))
    assert {"season", "relative"} <= surql_precisions

    for prec in surql_precisions:
        interval = RecordEffectiveInterval(start=None, end=None, precision=prec, timezone=None, basis="stated text")
        assert interval.precision == prec

    with pytest.raises(ValidationError):
        RecordEffectiveInterval(start=None, end=None, precision="decade", timezone=None, basis="invalid")  # type: ignore[arg-type]


def test_draft_revision_is_correctable_and_disposition_journal_is_retained():
    draft_rev = (SCHEMA_ROOT / "tables" / "draft_revision.surql").read_text(encoding="utf-8")
    draft_disp = (SCHEMA_ROOT / "tables" / "draft_revision_disposition.surql").read_text(encoding="utf-8")
    assert "draft_revision_immutable" not in draft_rev
    assert "draft_revision_disposition_immutable" in draft_disp
    assert "This retained revision is immutable" in draft_disp


def test_review_decision_decided_by_accepts_authenticated_principals():
    surql = (SCHEMA_ROOT / "tables" / "review_decision.surql").read_text(encoding="utf-8")
    assert "ASSERT $value = 'matt'" not in surql
    assert "DEFINE FIELD OVERWRITE decided_by ON review_decision TYPE string READONLY ASSERT string::len(string::trim($value)) > 0" in surql
    assert "DEFINE EVENT OVERWRITE review_decision_locked" in surql


def test_analysis_candidate_schema_covers_ai_chats_and_human_messaging():
    surql = (SCHEMA_ROOT / "tables" / "analysis_candidate.surql").read_text(encoding="utf-8")
    assert "DEFINE TABLE OVERWRITE analysis_candidate TYPE NORMAL SCHEMAFULL" in surql
    for required in (
        "extraction_run_id",
        "candidate_type",
        "statement",
        "status",
        "source_kind",
        "exact_text",
        "payload",
        "edited_payload",
        "anchors",
        "anchors.*.source",
        "anchor_sources",
        "context_anchors",
        "context_anchors.*.conversation",
        "context_anchors.*.export",
        "context_anchors.*.turn",
        "decision",
        "published_target",
        "relevance",
        "decided_by",
        "decided_at",
    ):
        assert f"DEFINE FIELD OVERWRITE {required} ON analysis_candidate" in surql


def test_behavior_definitions_seed_has_18_versioned_records():
    seed = (SEEDS_ROOT / "01_behavior_definitions.surql").read_text(encoding="utf-8")
    ids = re.findall(r"type::record\('behavior_definition',\s*\['([^']+)',\s*'([^']+)'\]\)", seed)
    assert len(ids) == 18
    assert len(set(ids)) == 18
    assert seed.count('kind: "descriptive_category"') == 12
    assert seed.count('kind: "broader_hypothesis"') == 6
    assert seed.count("reference_revision:") == 18
    assert "USE NS reference DB case" not in seed


def test_load_analysis_db_config_all_four_conventions(tmp_path: Path):
    # 1. SURREAL_ANALYSIS_* (canonical)
    cfg = load_analysis_db_config(
        {
            "SURREAL_ANALYSIS_URL": "http://analysis.example:8000",
            "SURREAL_ANALYSIS_USER": "root",
            "SURREAL_ANALYSIS_PASSWORD": "secret-value",
            "SURREAL_ANALYSIS_NS": "analysis",
            "SURREAL_ANALYSIS_DB": "main",
        }
    )
    assert cfg.convention == "SURREAL_ANALYSIS"
    assert cfg.http_url == "http://analysis.example:8000"
    assert cfg.rpc_url == "ws://analysis.example:8000/rpc"
    assert cfg.namespace == "analysis"
    assert cfg.database == "main"
    assert cfg.auth_level == "root"
    assert cfg.auth_headers == {}
    assert "secret-value" not in repr(cfg)
    assert cfg.bucket_url("ctr_abc123", "sms/foo.xml") == (
        "http://analysis.example:8000/ns/analysis/db/main/bucket/ctr_abc123/sms/foo.xml"
    )

    # 2. ANALYSIS_SURREAL_*
    cfg2 = load_analysis_db_config(
        {
            "ANALYSIS_SURREAL_URL": "wss://surreal.int.example:443",
            "ANALYSIS_SURREAL_USER": "worker",
            "ANALYSIS_SURREAL_PASSWORD": "pw2",
            "ANALYSIS_SURREAL_NS": "analysis",
            "ANALYSIS_SURREAL_DB": "main",
        }
    )
    assert cfg2.convention == "ANALYSIS_SURREAL"
    assert cfg2.http_url == "https://surreal.int.example:443"
    assert cfg2.rpc_url == "wss://surreal.int.example:443/rpc"
    assert cfg2.auth_level == "database"
    assert cfg2.auth_headers == {"Surreal-Auth-NS": "analysis", "Surreal-Auth-DB": "main"}
    assert cfg2.signin_params() == {
        "username": "worker",
        "password": "pw2",
        "namespace": "analysis",
        "database": "main",
    }

    # 3. PACKAGE_ANALYSIS_SURREAL_* with *_FILE
    user_file = tmp_path / "user"
    pass_file = tmp_path / "pass"
    user_file.write_text("proj_writer\n", encoding="utf-8")
    pass_file.write_text("pw3\n", encoding="utf-8")
    cfg3 = load_analysis_db_config(
        {
            "ANALYSIS_SURREAL_URL": "http://analysis-reader:8000",
            "PACKAGE_ANALYSIS_SURREAL_URL": "ws://surreal-analysis:8000",
            "PACKAGE_ANALYSIS_SURREAL_USER_FILE": str(user_file),
            "PACKAGE_ANALYSIS_SURREAL_PASSWORD_FILE": str(pass_file),
            "PACKAGE_ANALYSIS_SURREAL_AUTH_LEVEL": "database",
        },
        convention="PACKAGE_ANALYSIS_SURREAL",
    )
    assert cfg3.convention == "PACKAGE_ANALYSIS_SURREAL"
    assert cfg3.username == "proj_writer"
    assert cfg3.password == "pw3"
    assert cfg3.namespace == "analysis"
    assert cfg3.database == "main"

    # 4. PLATFORM_STORE + PROPRIA_PLATFORM_SURREAL_*
    cfg4 = load_analysis_db_config(
        {
            "ANALYSIS_SURREAL_URL": "http://analysis-reader:8000",
            "PLATFORM_STORE": "analysis/main",
            "PROPRIA_PLATFORM_SURREAL_URL": "https://surreal.example",
            "PROPRIA_PLATFORM_SURREAL_USER": "plat",
            "PROPRIA_PLATFORM_SURREAL_PASSWORD_FILE": str(pass_file),
        },
        convention="PLATFORM_STORE",
    )
    assert cfg4.convention == "PLATFORM_STORE"
    assert cfg4.namespace == "analysis"
    assert cfg4.database == "main"
    assert cfg4.username == "plat"
    assert cfg4.password == "pw3"

    # 5. SURREALDB_* (SurrealKit)
    cfg5 = load_analysis_db_config(
        {
            "SURREALDB_HOST": "http://127.0.0.1:8000",
            "SURREALDB_USER": "root",
            "SURREALDB_PASSWORD": "pw5",
            "SURREALDB_NAMESPACE": "analysis",
            "SURREALDB_NAME": "main",
        },
        convention="SURREALDB",
    )
    assert cfg5.convention == "SURREALDB"
    assert cfg5.namespace == "analysis"
    assert cfg5.database == "main"


def test_load_analysis_db_config_precedence_and_errors():
    cfg = load_analysis_db_config(
        {
            "SURREAL_ANALYSIS_URL": "http://canonical:8000",
            "SURREAL_ANALYSIS_USER": "u1",
            "SURREAL_ANALYSIS_PASSWORD": "p1",
            "ANALYSIS_SURREAL_URL": "http://fallback:8000",
            "ANALYSIS_SURREAL_USER": "u2",
            "ANALYSIS_SURREAL_PASSWORD": "p2",
        }
    )
    assert isinstance(cfg, AnalysisDBConfig)
    assert cfg.convention == "SURREAL_ANALYSIS"
    assert cfg.http_url == "http://canonical:8000"

    with pytest.raises(AnalysisDBConfigError):
        load_analysis_db_config({})

    with pytest.raises(AnalysisDBConfigError):
        load_analysis_db_config({"SURREAL_ANALYSIS_URL": "ftp://bad:8000", "SURREAL_ANALYSIS_USER": "u", "SURREAL_ANALYSIS_PASSWORD": "p"})

    with pytest.raises(AnalysisDBConfigError):
        load_analysis_db_config({"PLATFORM_STORE": "invalid-format"}, convention="PLATFORM_STORE")
