"""Check the canonical database and real mounted-file configuration boundary."""

import os
from contextlib import contextmanager

import pytest

from casebible_index.platform_connection import PlatformConnection, platform_connection


@contextmanager
def settings(values):
    keys = [
        key
        for key in os.environ
        if key == "PLATFORM_STORE"
        or key.startswith(("PROPRIA_PLATFORM_SURREAL_", "SEARCH_SURREAL_", "PROPRIA_WORKSPACE_"))
    ]
    old = {key: os.environ.pop(key) for key in keys}
    os.environ.update(values)
    try:
        yield
    finally:
        for key in values:
            os.environ.pop(key, None)
        os.environ.update(old)


def test_legacy_workspace_coordinates_cannot_redirect_new_context_into_intake(tmp_path):
    password = tmp_path / "password"
    password.write_text("synthetic-mounted-credential")
    with settings(
        {
            "PLATFORM_STORE": "analysis/main",
            "PROPRIA_WORKSPACE_ENDPOINT": "ws://existing-surreal:8000/rpc",
            "PROPRIA_WORKSPACE_USERNAME": "processing",
            "PROPRIA_WORKSPACE_PASSWORD_FILE": str(password),
            "PROPRIA_WORKSPACE_NAMESPACE": "intake",
            "PROPRIA_WORKSPACE_DATABASE": "context",
        }
    ):
        connection = platform_connection()
    assert (connection.namespace, connection.database, connection.auth_level) == (
        "analysis",
        "main",
        "database",
    )
    assert (
        connection.signin()["namespace"] == "analysis"
        and connection.signin()["database"] == "main"
    )


def test_explicit_platform_mounts_take_priority_and_keep_database_auth_scope(tmp_path):
    user, password = tmp_path / "user", tmp_path / "password"
    user.write_text("existing_projection_account\n")
    password.write_text("synthetic-mounted-credential\n")
    with settings(
        {
            "PLATFORM_STORE": "analysis/main",
            "PROPRIA_PLATFORM_SURREAL_URL": "http://existing-surreal:8000",
            "PROPRIA_PLATFORM_SURREAL_USER_FILE": str(user),
            "PROPRIA_PLATFORM_SURREAL_PASSWORD_FILE": str(password),
            "PROPRIA_PLATFORM_SURREAL_AUTH_LEVEL": "database",
            "SEARCH_SURREAL_URL": "http://unselected:8000",
        }
    ):
        connection = platform_connection()
    assert connection.endpoint == "ws://existing-surreal:8000/rpc"
    assert connection.username == "existing_projection_account"
    assert connection.signin() == {
        "namespace": "analysis",
        "database": "main",
        "username": "existing_projection_account",
        "password": "synthetic-mounted-credential",
    }
    assert "synthetic-mounted-credential" not in repr(connection)


def test_root_login_does_not_accidentally_send_database_scope():
    connection = PlatformConnection("ws://existing:8000/rpc", "existing_admin", "synthetic", "root", "analysis", "main")
    assert connection.signin() == {"username": "existing_admin", "password": "synthetic"}


@pytest.mark.parametrize(
    "endpoint",
    [
        "file:///server/file",
        "http://user:password@existing:8000",
        "http://existing:8000?token=secret",
    ],
)
def test_invalid_or_credential_bearing_endpoint_fails_before_network_io(endpoint):
    with settings({"PLATFORM_STORE": "analysis/main", "PROPRIA_PLATFORM_SURREAL_URL": endpoint}), pytest.raises(RuntimeError):
        platform_connection()
