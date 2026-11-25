"""Tests for the read-only Matter activation preflight.

Byline: Codex · GPT-5 · 2026-08-15; native vector-store amendment 2026-08-18 (removed 2026-11-25);
Platform API bearer-file cutover 2026-08-29
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace


SCRIPT = Path(__file__).parents[1] / "scripts" / "_matter_activation_preflight.py"
SPEC = importlib.util.spec_from_file_location("matter_activation_preflight", SCRIPT)
assert SPEC and SPEC.loader
preflight = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = preflight
SPEC.loader.exec_module(preflight)


def _snapshot(*, present: bool = False):
    return {
        "server_version_num": 180004,
        "extensions": ["pg_duckdb", "pgcrypto", "postgis", "vector"],
        "markers": {f"{number:04d}": present for number in range(26, 31)},
        "horizon_uses_visible_from": present,
    }


def test_static_release_contract_is_current() -> None:
    checks = preflight.static_checks()
    assert checks
    assert {check.status for check in checks} == {"PASS"}


def test_static_scope_does_not_invoke_database_credentials_or_services(monkeypatch) -> None:
    monkeypatch.setattr(preflight, "static_checks", lambda: [])
    monkeypatch.setattr(preflight, "git_checks", lambda: [])
    monkeypatch.setattr(preflight, "database_snapshot", lambda dsn: (_ for _ in ()).throw(AssertionError("database")))
    monkeypatch.setattr(preflight, "credential_checks", lambda: (_ for _ in ()).throw(AssertionError("credentials")))
    monkeypatch.setattr(preflight, "service_checks", lambda args: (_ for _ in ()).throw(AssertionError("services")))

    checks, exit_code = preflight.run(
        SimpleNamespace(
            scope="static",
            database_dsn_env="MATTER_PREFLIGHT_DATABASE_URL",
            expected_migrations=None,
            workbench_url="https://workbench.invalid",
            platform_api_url="https://platform-api.invalid",
            platform_api_bearer_file="/run/secrets/platform-api-bearer",
            )
    )

    assert checks == []
    assert exit_code == 0


def test_credentials_require_runtime_platform_api_bearer_file(tmp_path) -> None:
    bearer_file = tmp_path / "platform-api-bearer"
    bearer_file.write_text("platform-secret", encoding="utf-8")
    good = preflight.credential_checks(bearer_file)
    assert all(check.status == "PASS" for check in good)

    missing = preflight.credential_checks(tmp_path / "missing")
    assert all(check.status == "FAIL" for check in missing)

    bearer_file.write_text("secret-with-newline\n", encoding="utf-8")
    invalid = preflight.credential_checks(bearer_file)
    assert all(check.status == "FAIL" for check in invalid)


def test_database_snapshot_requires_uniform_migration_state() -> None:
    absent = preflight.evaluate_database_snapshot(_snapshot(), "absent")
    assert all(check.status == "PASS" for check in absent)

    present = preflight.evaluate_database_snapshot(_snapshot(present=True), "present")
    assert all(check.status == "PASS" for check in present)

    partial = _snapshot()
    partial["markers"]["0026"] = True
    checks = preflight.evaluate_database_snapshot(partial, "absent")
    assert next(check for check in checks if check.check_id == "database.migration_state").status == "FAIL"


def test_database_snapshot_fails_wrong_engine_or_extensions() -> None:
    snapshot = _snapshot()
    snapshot["server_version_num"] = 170009
    snapshot["extensions"] = ["pgcrypto"]
    checks = preflight.evaluate_database_snapshot(snapshot, "absent")
    assert next(check for check in checks if check.check_id == "database.postgres18").status == "FAIL"
    assert next(check for check in checks if check.check_id == "database.extensions").status == "FAIL"


def test_service_checks_cover_matter_knowledge_and_platform(monkeypatch, tmp_path) -> None:
    calls = []
    bearer_file = tmp_path / "platform-api-bearer"
    bearer_file.write_text("platform-key", encoding="utf-8")

    def fake_probe(check_id, base_url, path, token=None):
        calls.append((check_id, base_url, path, token))
        return preflight.Check(check_id, "PASS", "fixture")

    monkeypatch.setattr(preflight, "_probe", fake_probe)
    args = SimpleNamespace(
        workbench_url="https://workbench.invalid",
        platform_api_url="https://platform-api.invalid",
        platform_api_bearer_file=str(bearer_file),
    )
    checks = preflight.service_checks(args)

    assert all(check.status == "PASS" for check in checks)
    assert [call[0] for call in calls] == [
        "service.workbench_health",
        "service.workbench_matter",
        "service.workbench_knowledge_prefilter",
        "service.platform_api_matter",
    ]
    assert "case_id=primary&lane=evidence" in calls[2][2]
    assert calls[1][3] is None
    assert calls[3][3] == "platform-key"

    bearer_file.write_text("rotated-platform-key", encoding="utf-8")
    calls.clear()
    preflight.service_checks(args)
    assert calls[3][3] == "rotated-platform-key"


def test_service_checks_fail_closed_without_platform_bearer(monkeypatch, tmp_path) -> None:
    calls = []

    def fake_probe(check_id, base_url, path, token=None):
        calls.append((check_id, base_url, path, token))
        return preflight.Check(check_id, "PASS", "fixture")

    monkeypatch.setattr(preflight, "_probe", fake_probe)
    args = SimpleNamespace(
        workbench_url="https://workbench.invalid",
        platform_api_url="https://platform-api.invalid",
        platform_api_bearer_file=str(tmp_path / "missing"),
    )

    checks = preflight.service_checks(args)

    assert next(check for check in checks if check.check_id == "service.platform_api_matter").status == "FAIL"
    assert not any(call[0] == "service.platform_api_matter" for call in calls)


def test_database_and_activation_scopes_default_to_honest_migration_states(monkeypatch) -> None:
    monkeypatch.setenv("MATTER_PREFLIGHT_DATABASE_URL", "fixture-dsn")
    monkeypatch.setattr(preflight, "static_checks", lambda: [])
    monkeypatch.setattr(preflight, "git_checks", lambda: [])
    monkeypatch.setattr(preflight, "credential_checks", lambda bearer_file: [])
    monkeypatch.setattr(preflight, "service_checks", lambda args: [])

    database_args = SimpleNamespace(
        scope="database",
        database_dsn_env="MATTER_PREFLIGHT_DATABASE_URL",
        expected_migrations=None,
        workbench_url="",
        platform_api_url="",
        platform_api_bearer_file="/run/secrets/platform-api-bearer",
    )
    monkeypatch.setattr(preflight, "database_snapshot", lambda dsn: _snapshot(present=False))
    database_checks, database_code = preflight.run(database_args)
    assert database_code == 0
    assert next(check for check in database_checks if check.check_id == "database.migration_state").status == "PASS"

    activation_args = SimpleNamespace(
        scope="activation",
        database_dsn_env="MATTER_PREFLIGHT_DATABASE_URL",
        expected_migrations=None,
        workbench_url="https://workbench.invalid",
        platform_api_url="https://platform-api.invalid",
        platform_api_bearer_file="/run/secrets/platform-api-bearer",
    )
    monkeypatch.setattr(preflight, "database_snapshot", lambda dsn: _snapshot(present=True))
    activation_checks, activation_code = preflight.run(activation_args)
    assert activation_code == 0
    assert next(check for check in activation_checks if check.check_id == "database.migration_state").status == "PASS"


def test_static_cli_report_contains_no_secret_values(capsys) -> None:
    exit_code = preflight.main(["--scope", "static", "--json"])
    report = capsys.readouterr().out
    assert exit_code in {0, 2}  # the test itself makes git dirty before commit
    assert "AGENTOS_API_TOKEN" not in report
    assert "platform-secret" not in report
