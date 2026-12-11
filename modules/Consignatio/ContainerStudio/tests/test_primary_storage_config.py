"""Tests for env-configurable primary storage settings across ContainerStudio."""

from __future__ import annotations

import pytest

from propria_containerkit import documents, listing, locations, pins

_ENV_VARS = (
    "PROPRIA_PRIMARY_STORAGE_SCHEME",
    "PROPRIA_PRIMARY_STORAGE_BUCKET",
    "CS_SOURCE_BUCKET",
    "PROPRIA_PRIMARY_STORAGE_HOME_PREFIX",
    "PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES",
    "PROPRIA_PRIMARY_STORAGE_VOLUME_NAME",
    "PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT",
)


@pytest.fixture
def clean_storage_env(monkeypatch):
    """Ensure all primary storage env vars start unset."""
    for name in _ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def _assert_defaults():
    assert locations.primary_storage_scheme() == "b2"
    assert locations.primary_storage_bucket() == "salem-data"
    assert locations.primary_storage_home_prefix() == "vault/propria-containers/"
    assert locations.primary_storage_home_root() == "vault/propria-containers"
    assert locations.primary_storage_source_prefixes() == ("archive/", "consignatio/")
    assert locations.primary_storage_volume_name() == "casevault.placement.vault"
    assert locations.primary_storage_volume_root() == "s3://salem-data/vault"
    assert locations.accepted_storage_schemes() == ("b2", "s3")


def test_primary_storage_defaults_when_unset(clean_storage_env):
    _assert_defaults()
    assert documents.where_it_is("ctr_123", None) == {
        "volume": "casevault.placement.vault",
        "bucket": "salem-data",
        "prefix": "vault/propria-containers/ctr_123/",
        "found_at": None,
    }


def test_primary_storage_env_overrides_and_restore_defaults(clean_storage_env):
    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")
    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", "salem85-drive")
    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_HOME_PREFIX", "Propria/vault/cells")
    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES", "*")
    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_VOLUME_NAME", "custom.vol")
    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT", "s3://salem85-drive/vault")

    assert locations.primary_storage_scheme() == "gdrive"
    assert locations.primary_storage_bucket() == "salem85-drive"
    assert locations.primary_storage_home_prefix() == "Propria/vault/cells/"
    assert locations.primary_storage_home_root() == "Propria/vault/cells"
    assert locations.primary_storage_source_prefixes() == ("",)
    assert locations.primary_storage_volume_name() == "custom.vol"
    assert locations.primary_storage_volume_root() == "s3://salem85-drive/vault"
    assert locations.accepted_storage_schemes() == ("gdrive", "b2", "s3")

    assert documents.where_it_is("ctr_123", {"home_folder": "Case__ctr_123"}) == {
        "volume": "custom.vol",
        "bucket": "salem85-drive",
        "prefix": "Propria/vault/cells/Case__ctr_123/",
        "found_at": None,
    }

    for name in _ENV_VARS:
        clean_storage_env.delenv(name, raising=False)
    _assert_defaults()


def test_pins_accept_configured_scheme_and_legacy_b2(clean_storage_env):
    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_SCHEME", "gdrive")

    assert pins.primary_uri("salem85-drive", "folder/file name.json") == (
        "gdrive://salem85-drive/folder/file%20name.json"
    )
    assert pins.primary_uri("salem-data", "folder/file.json", scheme="b2") == (
        "b2://salem-data/folder/file.json"
    )

    assert pins.is_pinned({
        "source_locator": "gdrive://salem85-drive/folder/file.json",
        "provider_version": "ver-1",
        "version_state": pins.PINNED,
    })
    assert pins.is_pinned({
        "source_locator": "b2://salem-data/folder/file.json",
        "provider_version": "ver-1",
        "version_state": pins.PINNED,
    })
    assert not pins.is_pinned({
        "source_locator": "file:///mnt/folder/file.json",
        "provider_version": "ver-1",
        "version_state": pins.PINNED,
    })


def test_listing_home_of_reflects_runtime_env_changes(clean_storage_env):
    default_home = listing.home_of("ctr_123", "Case__ctr_123")
    assert default_home["bucket"] == "salem-data"
    assert default_home["prefix"] == "vault/propria-containers/Case__ctr_123/"
    assert default_home["manifest_key"] == "vault/propria-containers/Case__ctr_123/.CELL/manifest.json"

    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_BUCKET", "salem85-drive")
    clean_storage_env.setenv("PROPRIA_PRIMARY_STORAGE_HOME_PREFIX", "Propria/vault/cells")

    updated_home = listing.home_of("ctr_123", "Case__ctr_123")
    assert updated_home["bucket"] == "salem85-drive"
    assert updated_home["prefix"] == "Propria/vault/cells/Case__ctr_123/"
    assert updated_home["manifest_key"] == "Propria/vault/cells/Case__ctr_123/.CELL/manifest.json"
