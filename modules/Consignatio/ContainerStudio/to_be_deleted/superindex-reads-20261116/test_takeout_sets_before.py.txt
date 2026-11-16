# Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
"""Google Takeout part sets across the vault: one container per export, wherever its parts sit.

> _Byline: Claude Code · Opus 5.5 · 2026-11-04_
"""
from __future__ import annotations

import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from propria_containerkit.api import create_app
from propria_containerkit.catalog import SuperindexCatalog
from propria_containerkit.preview import locate, prefix_base
from propria_containerkit.takeout_sets import propose_takeout_set, takeout_census
from test_workspace import config, store

PREFIX = "archive/vault/v1/"
STAMP = "20250604T201016Z"


def scattered_set(vault: Path) -> list[dict]:
    """One export split over two folders and the vault top: parts 1, 2 and 4 (3 lost), part 2 copied, plus a tiny part
    of another job and an unrelated file. Returns the Superindex rows for every object written."""
    (vault / "Takeout [gdrive]").mkdir(parents=True)
    (vault / "Google Takeout").mkdir()
    with zipfile.ZipFile(vault / "Takeout [gdrive]" / f"takeout-{STAMP}-1-001.zip", "w") as z:
        z.writestr("Takeout/archive_browser.html",
                   '<p>matt.salem85@gmail.com</p><a href="Takeout/Drive/a.txt">Drive</a><a href="Takeout/Mail/All.mbox">Mail</a>')
        z.writestr("Takeout/Drive/a.txt", "drive payload")
    with zipfile.ZipFile(vault / "Google Takeout" / f"takeout-{STAMP}-1-002.zip", "w") as z:
        z.writestr("Takeout/Mail/All.mbox", "From x")
    (vault / "Google Takeout" / f"takeout-{STAMP}-1-002 (copy 1).zip").write_bytes(
        (vault / "Google Takeout" / f"takeout-{STAMP}-1-002.zip").read_bytes())
    with zipfile.ZipFile(vault / f"takeout-{STAMP}-1-004.zip", "w") as z:
        z.writestr("Takeout/Photos/p.jpg", "jpg")
    (vault / "Google Takeout" / f"takeout-{STAMP}-2-001.zip").write_bytes(b"x" * 174)
    (vault / "Google Takeout" / "notes.txt").write_text("not a part")
    return [{"key": PREFIX + f.relative_to(vault).as_posix(), "size": f.stat().st_size,
             "object_version_id": "v-" + f.name, "sha1": None}
            for f in sorted(vault.rglob("*")) if f.is_file()]


def test_census_lists_each_set_with_gaps_copies_and_suspect_parts(tmp_path):
    rows = scattered_set(tmp_path / "v1")
    census = {e["set"]: e for e in takeout_census(rows, key_prefix=PREFIX)}
    assert sorted(census) == [f"{STAMP}-1", f"{STAMP}-2"]
    one = census[f"{STAMP}-1"]
    assert one["parts"] == 3 and one["highest_part"] == 4 and one["copies"] == 1
    assert one["missing_parts"] == [f"takeout-{STAMP}-1-003.zip"]
    assert one["folders"] == [".", "Google Takeout", "Takeout [gdrive]"]
    assert census[f"{STAMP}-2"]["suspect_parts"] == [f"Google Takeout/takeout-{STAMP}-2-001.zip"]


def test_a_scattered_set_becomes_one_container_with_each_part_one_whole_package(tmp_path):
    vault = tmp_path / "v1"
    rows = scattered_set(vault)
    report, stats = propose_takeout_set(rows, set_name=f"{STAMP}-1", key_prefix=PREFIX, bucket="salem-data",
                                        opener=lambda rel: open(vault / rel, "rb"), lookup=lambda name: [],
                                        identity="vault:vault-v1#takeout-sets")
    assert len(report.containers) == 1
    c = report.containers[0]
    assert c.provider == "google_takeout"
    assert sorted(c.members) == sorted([f"Takeout [gdrive]/takeout-{STAMP}-1-001.zip",
                                        f"Google Takeout/takeout-{STAMP}-1-002.zip",
                                        f"Google Takeout/takeout-{STAMP}-1-002 (copy 1).zip",
                                        f"takeout-{STAMP}-1-004.zip"])
    # HARD RULES (Matt, 2026-11-16 02:05; S5b): the parts are stitched into one candidate container; each ZIP part
    # is one whole package (never cut or pointed into) and names the products inside it as metadata.
    assert sorted(m.path for p in report.packages for m in p.members) == sorted(c.members)
    assert all(len(p.members) == 1 and p.members[0].record_pointer is None for p in report.packages)
    products = {p.group_key: p.identity["products"] for p in report.packages}
    assert products == {f"takeout-{STAMP}-1-001.zip": ["Drive"], f"takeout-{STAMP}-1-002.zip": ["Mail"],
                        f"takeout-{STAMP}-1-002 (copy 1).zip": ["Mail"], f"takeout-{STAMP}-1-004.zip": ["Photos"]}
    assert c.metadata["takeout_products"] == ["Drive", "Mail", "Photos"]
    assert c.metadata["account_email_signals"][0]["email"] == "matt.salem85@gmail.com"
    finding = next(u for u in report.unresolved if u["code"] == "takeout_set")
    assert finding["container_id"] == c.id and finding["missing_parts"] == [f"takeout-{STAMP}-1-003.zip"]
    assert stats["folders"] == 3
    # Proposing the same set again lands on the same container.
    again, _ = propose_takeout_set(rows, set_name=f"{STAMP}-1", key_prefix=PREFIX, bucket="salem-data",
                                   opener=lambda rel: open(vault / rel, "rb"), lookup=lambda name: [],
                                   identity="vault:vault-v1#takeout-sets")
    assert again.containers[0].id == c.id
    with pytest.raises(KeyError):
        propose_takeout_set(rows, set_name="20990101T000000Z-1", key_prefix=PREFIX, bucket="salem-data",
                            opener=lambda rel: open(vault / rel, "rb"), lookup=lambda name: [], identity="x")


def test_expanded_vault_roots_still_reach_files_at_the_vault_top(tmp_path):
    vault = tmp_path / "v1"
    scattered_set(vault)
    roots = {f"vault-v1/{d.name}": d.resolve() for d in vault.iterdir() if d.is_dir()}
    assert prefix_base(roots, "vault-v1") == vault.resolve()
    top = locate(f"b2://salem-data/{PREFIX}takeout-{STAMP}-1-004.zip", roots, {"vault-v1": PREFIX})
    assert top == (vault / f"takeout-{STAMP}-1-004.zip").resolve()
    with pytest.raises(PermissionError):
        locate(f"b2://salem-data/{PREFIX}../../outside.txt", roots, {"vault-v1": PREFIX})


def test_takeout_routes_list_sets_and_propose_one(tmp_path, monkeypatch):
    vault = tmp_path / "v1"
    rows = scattered_set(vault)
    monkeypatch.setenv("CS_SUPERINDEX_DSN", "postgresql://reader@example.invalid/casebible")
    monkeypatch.setenv("CS_SUPERINDEX_PREFIXES_JSON", '{"vault-v1": "%s"}' % PREFIX)
    monkeypatch.setattr(SuperindexCatalog, "takeout_parts", lambda self, limit=20_000: rows)
    monkeypatch.setattr(SuperindexCatalog, "find_name", lambda self, name, limit=20: [])
    ws, _ = store(tmp_path)
    roots = {f"vault-v1/{d.name}": d for d in vault.iterdir() if d.is_dir()}
    app = create_app(config=config(tmp_path), workspace=ws, scan_roots=roots)
    with TestClient(app) as client:
        listing = client.get("/api/takeout/sets").json()
        assert listing["count"] == 2 and listing["parts"] == 4
        assert "keys" not in listing["sets"][0]
        made = client.post("/api/takeout/sets/propose", json={"set": f"{STAMP}-1"})
        assert made.status_code == 200, made.text
        body = made.json()
        assert body["candidate_containers"] == 1 and body["candidate_packages"] == 4  # one per ZIP part (S5b)
        # The proposed set is a candidate, so only the workspace reads it back (the container routes answer 404).
        assert client.get(f"/api/containers/{body['candidate_container_ids'][0]}/view").status_code == 404
        view = ws.container_view(body["candidate_container_ids"][0])
        assert view["container"]["member_count"] == 4
        assert any(f["code"] == "takeout_set" for f in view["findings"])
        assert client.post("/api/takeout/sets/propose", json={"set": "20990101T000000Z-1"}).status_code == 404
        assert client.post("/api/takeout/sets/propose", json={"set": "../etc"}).status_code == 422
# Byline: Claude Code · Opus 5.5 · 2026-11-12 (fixtures follow the B2 prefix rename consignatio/ -> archive/)
