"""Separate native Drive account credentials and source pins without changing canonical placement."""
import asyncio
import json

import pytest

from propria_containerkit.membership import MembershipError
from propria_containerkit.storage_config import (authorized_drive_source, drive_source_roots,
                                                  parse_object_stores, source_credential_path)
from server.api.cell_apply import _apply_storage
from server.studio import source_location


@pytest.fixture
def accounts(monkeypatch):
    env = {
        "PROPRIA_PRIMARY_STORAGE_SCHEME": "gdrive",
        "PROPRIA_PRIMARY_STORAGE_BUCKET": "fixture-primary",
        "PROPRIA_PRIMARY_STORAGE_VOLUME_NAME": "fixture-volume",
        "PROPRIA_UPLOAD_STORAGE_SCHEME": "linode",
        "PROPRIA_UPLOAD_STORAGE_BUCKET": "fixture-upload",
        "OBJECT_STORES_JSON": json.dumps({"gdrive": "/fixture/primary.json",
                                           "gdrive://fixture-secondary": "/fixture/secondary.json"}),
        "SOURCE_ROOTS_JSON": json.dumps([
            {"id": "primary", "label": "Primary", "url": "gdrive://fixture-primary/"},
            {"id": "secondary", "label": "Secondary", "url": "gdrive://fixture-secondary/allowed/"},
            {"id": "unbound", "label": "Unbound", "url": "gdrive://fixture-unbound/"},
        ]),
        "CS_SCAN_ROOTS_JSON": json.dumps({"primary": "/fixture/primary", "secondary": "/fixture/secondary"}),
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return env


def test_account_credentials_do_not_fall_back(accounts):
    assert source_credential_path("gdrive", env=accounts) == "/fixture/primary.json"
    assert source_credential_path("gdrive", "fixture-primary", env=accounts) == "/fixture/primary.json"
    assert source_credential_path("gdrive", "fixture-secondary", env=accounts) == "/fixture/secondary.json"
    for bucket in ("fixture-unbound", "fixture-unknown"):
        with pytest.raises(ValueError):
            source_credential_path("gdrive", bucket, env=accounts)
    assert set(drive_source_roots(accounts)) == {"primary", "secondary"}
    assert authorized_drive_source("fixture-secondary", "allowed/a.zip", env=accounts)
    assert not authorized_drive_source("fixture-secondary", "outside/a.zip", env=accounts)
    assert not authorized_drive_source("fixture-secondary", "allowed/../a.zip", env=accounts)
    assert not authorized_drive_source("fixture-unbound", "a.zip", env=accounts)
    with pytest.raises(ValueError):
        parse_object_stores('{"gdrive://fixture-secondary/extra":"/fixture/secondary.json"}')


def test_identical_key_in_two_accounts_preserves_each_pin(accounts, monkeypatch):
    calls = []

    async def head(keys, env, *, scheme, bucket):
        calls.append((scheme, bucket, tuple(keys.values())))
        return {key: {"version": f"{bucket}:revision", "size": 8, "sha256": bucket}
                for key in keys.values()}

    monkeypatch.setattr(source_location, "_heads", head)
    result = source_location.resolve_selected([
        {"observation_id": "p", "source_locator": "gdrive://fixture-primary/allowed/a.zip"},
        {"observation_id": "s", "source_locator": "gdrive://fixture-secondary/allowed/a.zip"},
        {"observation_id": "x", "source_locator": "gdrive://fixture-secondary/outside/a.zip"},
        {"observation_id": "u", "source_locator": "gdrive://fixture-unbound/allowed/a.zip"},
    ], accounts)
    assert result["p"]["object_version_id"] == "fixture-primary:revision"
    assert result["s"]["object_version_id"] == "fixture-secondary:revision"
    assert result["s"]["bucket"] == "fixture-secondary"
    assert "error" in result["x"] and "error" in result["u"]
    assert calls == [("gdrive", "fixture-primary", ("allowed/a.zip",)),
                     ("gdrive", "fixture-secondary", ("allowed/a.zip",))]


def test_native_apply_accepts_one_registered_account_only(accounts):
    primary = {"storage_scheme": "gdrive", "bucket": "fixture-primary", "key": "allowed/a.zip"}
    secondary = dict(primary, bucket="fixture-secondary")
    assert _apply_storage([primary])["volume_name"] == "fixture-volume"
    assert _apply_storage([secondary]) == {"storage_scheme": "gdrive", "bucket": "fixture-secondary"}
    assert _apply_storage([secondary, dict(secondary, key="allowed/b.zip")])["bucket"] == "fixture-secondary"
    for rows in ([primary, secondary], [dict(secondary, bucket="fixture-unbound")],
                 [dict(secondary, key="outside/a.zip")], [secondary, {"storage_scheme": "seafile", "bucket": "library"}]):
        with pytest.raises(MembershipError):
            _apply_storage(rows)


def test_no_qualified_credentials_preserves_legacy_primary_only(accounts):
    legacy = dict(accounts, OBJECT_STORES_JSON='{"gdrive":"/fixture/primary.json"}')
    assert source_credential_path("gdrive", "fixture-primary", env=legacy) == "/fixture/primary.json"
    assert set(drive_source_roots(legacy)) == {"primary"}
    with pytest.raises(ValueError):
        source_credential_path("gdrive", "fixture-secondary", env=legacy)


def test_worker_never_substitutes_primary_profile_for_secondary(monkeypatch, tmp_path):
    from server.studio import vault_transfer

    profiles = tmp_path / "profiles.json"
    profiles.write_text(json.dumps([{"Bucket": "fixture-primary", "Backend": "gdrive"},
                                    {"Bucket": "fixture-secondary", "Backend": "gdrive"}]))
    monkeypatch.setenv("PROPRIA_FILESTASH_PROFILES", str(profiles))
    monkeypatch.setattr(vault_transfer, "DriveSource", lambda client, profile, source: profile)
    source = {"storage_scheme": "gdrive", "bucket": "fixture-secondary"}
    assert vault_transfer.source_store(None, source, "fixture-primary") == "fixture-secondary"
    with pytest.raises(ValueError, match="no unique native profile"):
        vault_transfer.source_store(None, dict(source, bucket="unregistered"), "fixture-primary")


def test_heads_and_apply_preflight_pass_exact_account_to_reader(accounts, monkeypatch):
    from casebible_index import object_store
    from server.studio.placement import PlacementService

    calls = []

    def credentials(scheme, bucket):
        calls.append((scheme, bucket))
        return source_credential_path(scheme, bucket)

    class Store:
        async def head_optional(self, key):
            return {"version": "secondary-file:revision", "size": 8, "sha256": "fixture-hash"}

    def store(path, bucket, client, *, vault):
        assert vault and path == "/fixture/secondary.json" and bucket == "fixture-secondary"
        return Store()

    monkeypatch.setattr(object_store, "configured_credentials", credentials)
    monkeypatch.setattr(object_store, "open_object_store", store)
    heads = asyncio.run(source_location._heads({"s": "allowed/a.zip"}, accounts,
                                              scheme="gdrive", bucket="fixture-secondary"))
    assert heads["allowed/a.zip"]["version"] == "secondary-file:revision"

    async def preflight():
        service = PlacementService(None, accounts)
        async with service.object_store("gdrive", "fixture-secondary") as reader:
            assert isinstance(reader, Store)
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as error:
            async with service.object_store("gdrive", "fixture-unbound"):
                pytest.fail("unbound account was opened")
        assert error.value.status_code == 409

    asyncio.run(preflight())
    assert calls == [("gdrive", "fixture-secondary"), ("gdrive", "fixture-secondary")]


def test_filestash_selection_link_cannot_substitute_another_account(accounts):
    from fastapi import HTTPException
    from server.studio.file_browser import _validate_linked_source

    # Existing deployments use human-readable WebDAV labels, not native profile aliases.
    assert _validate_linked_source("Google Drive Primary", "primary", accounts) == "primary"
    assert _validate_linked_source("fixture-secondary", "secondary", accounts) == "secondary"
    assert _validate_linked_source("Google Drive Secondary", {"root_id": "secondary", "profile": "fixture-secondary"}, accounts) == "secondary"
    with pytest.raises(HTTPException) as error:
        _validate_linked_source("Google Drive Secondary", {"root_id": "secondary", "profile": "fixture-primary"}, accounts)
    assert error.value.status_code == 409
    with pytest.raises(HTTPException):
        _validate_linked_source("Google Drive Secondary", "secondary", accounts)
    with pytest.raises(HTTPException):
        _validate_linked_source("fixture-unbound", "unbound", accounts)
    with pytest.raises(HTTPException):
        _validate_linked_source("fixture-unbound", "unknown", accounts)


def test_saved_apply_pin_and_preflight_refuse_cross_account_substitution(accounts, monkeypatch):
    from contextlib import asynccontextmanager
    from fastapi import HTTPException
    from propria_containerkit.pins import PINNED
    from server.api import cell_apply

    source = {"observation_id": "observed", "source_version_id": "secondary-file:revision",
              "source_locator": "gdrive://fixture-secondary/allowed/a.zip", "provider_version": "secondary-file:revision",
              "size": 8, "internal_locator": None, "version_state": PINNED}
    monkeypatch.setattr(cell_apply, "_saved_occurrence", lambda ws, oid: ({"kind": "file"}, dict(source)))
    checks = []

    class Reader:
        async def require_move_source(self, key, version, size):
            checks.append((key, version, size))
            return "exact-source-hash"

    @asynccontextmanager
    async def read(service, scheme, bucket):
        checks.append((scheme, bucket))
        yield Reader()

    monkeypatch.setattr(cell_apply.PlacementService, "object_store", read)
    selected = [cell_apply.ApplyMember(occurrence_id="occurrence", shown_version_id=source["source_version_id"])]
    saved = cell_apply._saved_members(None, selected)
    assert saved[0]["sha256"] == "exact-source-hash"
    assert saved[0]["bucket"] == "fixture-secondary"
    assert checks == [("gdrive", "fixture-secondary"), ("allowed/a.zip", "secondary-file:revision", 8)]
    for locator in ("gdrive://fixture-unbound/allowed/a.zip", "gdrive://fixture-secondary/outside/a.zip"):
        source["source_locator"] = locator
        with pytest.raises(HTTPException) as error:
            cell_apply._saved_members(None, selected)
        assert error.value.status_code == 409
    assert len(checks) == 2
