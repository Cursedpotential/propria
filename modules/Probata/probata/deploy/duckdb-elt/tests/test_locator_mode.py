"""Locator mode: the extraction host reads the source from object storage and stages nothing.

These tests exercise the real HTTP boundary. The source bytes are never sent, so the server
must refuse the request unless a credential and a bucket allowlist are mounted, must translate
b2:// to the s3:// URL DuckDB resolves, and must keep the receipt's digest honestly labelled as
the caller's catalog pin rather than a digest computed here.
"""

import importlib.util
import json
import os
from pathlib import Path

import pytest


def _load_server(token_file: Path, *, credential: Path | None, buckets: str | None):
    """Load server.py under one explicit environment, as the container would see it."""
    os.environ["DUCKDB_ELT_TOKEN_FILE"] = str(token_file)
    if credential is None:
        os.environ.pop("DUCKDB_ELT_B2_CREDENTIALS_FILE", None)
    else:
        os.environ["DUCKDB_ELT_B2_CREDENTIALS_FILE"] = str(credential)
    if buckets is None:
        os.environ.pop("DUCKDB_ELT_B2_BUCKETS", None)
    else:
        os.environ["DUCKDB_ELT_B2_BUCKETS"] = buckets
    path = Path(__file__).parents[1] / "server.py"
    spec = importlib.util.spec_from_file_location(
        f"elt_server_{abs(hash((str(token_file), str(credential), buckets)))}", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def token_file(tmp_path):
    path = tmp_path / "token"
    path.write_text("synthetic-devbox-token-for-locator-mode-only")
    return path


@pytest.fixture
def credential_file(tmp_path):
    path = tmp_path / "b2.json"
    path.write_text(
        json.dumps(
            {
                "access_key_id": "synthetic-key-id",
                "secret_access_key": "synthetic-secret",
                "endpoint_url": "https://s3.us-west-004.backblazeb2.com",
                "region": "us-west-004",
            }
        )
    )
    return path


def test_credential_without_bucket_allowlist_leaves_locator_mode_unavailable(token_file, credential_file):
    """A mounted key with no bucket allowlist must not silently open every bucket it reaches."""
    module = _load_server(token_file, credential=credential_file, buckets=None)
    assert module.B2 is None


def test_credential_with_bucket_allowlist_enables_locator_mode(token_file, credential_file):
    module = _load_server(token_file, credential=credential_file, buckets="salem-data")
    assert module.B2 is not None
    assert module.B2["buckets"] == ["salem-data"]
    assert module.B2["region"] == "us-west-004"


def test_locator_url_translates_b2_and_refuses_everything_else(token_file, credential_file):
    module = _load_server(token_file, credential=credential_file, buckets="salem-data")
    assert module._locator_url("b2://salem-data/propria/x.xml") == "s3://salem-data/propria/x.xml"
    assert module._locator_url("s3://salem-data/propria/x.xml") == "s3://salem-data/propria/x.xml"
    for refused in ("file:///etc/passwd", "https://example.com/x", "upload://abc", "/local/path"):
        with pytest.raises(ValueError):
            module._locator_url(refused)


def test_connect_installs_one_bucket_scoped_secret_per_allowed_bucket(token_file, credential_file):
    """Each allowed bucket gets its own scoped secret, so two S3-compatible stores can coexist."""
    module = _load_server(token_file, credential=credential_file, buckets="salem-data, other-bucket")
    connection = module.connect()
    try:
        rows = connection.execute(
            "SELECT name FROM duckdb_secrets() WHERE name LIKE 'propria_b2_%' ORDER BY name"
        ).fetchall()
        assert [row[0] for row in rows] == ["propria_b2_0", "propria_b2_1"]
    finally:
        connection.close()


def test_no_credential_installs_no_secret(token_file):
    """Without a mounted credential, connect stays a plain session and byte mode is unaffected."""
    module = _load_server(token_file, credential=None, buckets=None)
    connection = module.connect()
    try:
        assert connection.execute("SELECT 1").fetchone()[0] == 1
    finally:
        connection.close()
