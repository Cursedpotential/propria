"""catalog_dsn reads the catalog password from a mounted file (owner, 2026-11-01: no secret in env)."""

from casebible_index.catalog_source import catalog_dsn


def test_password_file_fills_the_dsn_password(monkeypatch, tmp_path):
    secret = tmp_path / "pw"
    secret.write_text("p@ss:w/rd\n")
    monkeypatch.setenv("INTAKE_CATALOG_DSN", "postgresql://metabase_ro@casebible-pg:5432/casebible")
    monkeypatch.setenv("INTAKE_CATALOG_PASSWORD_FILE", str(secret))
    assert catalog_dsn() == "postgresql://metabase_ro:p%40ss%3Aw%2Frd@casebible-pg:5432/casebible"


def test_without_a_password_file_the_dsn_is_returned_as_is(monkeypatch):
    monkeypatch.setenv("INTAKE_CATALOG_DSN", "postgresql://u:x@h:5433/db")
    monkeypatch.delenv("INTAKE_CATALOG_PASSWORD_FILE", raising=False)
    assert catalog_dsn() == "postgresql://u:x@h:5433/db"


def test_unset_dsn_means_no_catalog(monkeypatch):
    monkeypatch.delenv("INTAKE_CATALOG_DSN", raising=False)
    assert catalog_dsn() == ""
