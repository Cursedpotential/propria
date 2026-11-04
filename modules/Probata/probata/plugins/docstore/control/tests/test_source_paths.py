"""source_paths.resolve_source against a real registry and real files (no mocks).

Builds every scope.ROOTS root the way the live registry declares them (a containing
root excludes the roots inside it), then checks that both accepted input forms resolve
to the same canonical path the worker's snapshot_sources produces.
Byline: Claude Code · Opus 5.5 · 2026-11-04.
"""
import json

import pytest

from cdc_verify import snapshot_sources
from scope import ROOTS
from source_paths import configured_sources, is_canonical, relative_to_prefix, resolve_source


@pytest.fixture
def monorepo(tmp_path, monkeypatch):
    projects = []
    for name, (path, prefix) in ROOTS.items():
        (tmp_path / path).mkdir(parents=True, exist_ok=True)
        projects.append({
            "project_id": name, "source_root": path, "canonical_prefix": prefix,
            "domains": ["docs"], "registration_status": "active",
            "ingestion_status": "current-full-source" if name == "probata" else "pending-multi-root-cdc",
            "included_patterns": ["**/*.md"],
            "excluded_patterns": ["private/**", "**/to_be_deleted/**"] + [
                other[0][len(path) + 1:] + "/**" for other_name, other in ROOTS.items()
                if other_name != name and other[0].startswith(path + "/")],
        })
    registry = tmp_path / "docs" / "docstore-source-registry.json"
    registry.write_text(json.dumps({"schema": "propria-docstore-source-registry-v1",
                                    "monorepo_root": str(tmp_path), "projects": projects}))
    (tmp_path / "docs/reviews").mkdir()
    (tmp_path / "docs/reviews/report.md").write_text("# Report\n")
    (tmp_path / "docs/probata/planning").mkdir()
    (tmp_path / "docs/probata/planning/plan.md").write_text("# Plan\n")
    (tmp_path / "docs/consignatio/notes.md").write_text("# Notes\n")
    (tmp_path / "docs/private").mkdir()
    (tmp_path / "docs/private/secret.md").write_text("# Secret\n")
    monkeypatch.setenv("DOCSTORE_PROJECT_REGISTRY", str(registry))
    monkeypatch.setenv("DOCSTORE_MULTI_ROOT_ENABLED", "1")
    return tmp_path


@pytest.mark.parametrize("given,canonical,file", [
    ("propria/docs/reviews/report.md", "propria/docs/reviews/report.md", "docs/reviews/report.md"),
    ("reviews/report.md", "propria/docs/reviews/report.md", "docs/reviews/report.md"),
    ("docs/planning/plan.md", "docs/planning/plan.md", "docs/probata/planning/plan.md"),
    ("probata/planning/plan.md", "docs/planning/plan.md", "docs/probata/planning/plan.md"),
    ("consignatio/docs/notes.md", "consignatio/docs/notes.md", "docs/consignatio/notes.md"),
    ("consignatio/notes.md", "consignatio/docs/notes.md", "docs/consignatio/notes.md"),
])
def test_both_forms_resolve_to_the_worker_path(monorepo, given, canonical, file):
    got, path = resolve_source(given, monorepo / "docs")
    assert got == canonical
    assert path == (monorepo / file).resolve()
    worker_paths = {row.source_path for row in snapshot_sources()[0]}
    assert canonical in worker_paths


@pytest.mark.parametrize("given", ["private/secret.md", "propria/docs/private/secret.md",
                                   "reviews/missing.md", "propria/docs/probata/planning/plan.md"])
def test_excluded_missing_or_wrong_root_is_not_a_source(monorepo, given):
    with pytest.raises(LookupError):
        resolve_source(given, monorepo / "docs")


@pytest.mark.parametrize("given", ["/abs.md", "../x.md", "a\\b.md", "a.txt", "a/./b.md", "x.md:s"])
def test_malformed_paths_are_refused(monorepo, given):
    with pytest.raises(ValueError):
        resolve_source(given, monorepo / "docs")


def test_without_a_registry_the_single_root_rule_holds(tmp_path, monkeypatch):
    monkeypatch.delenv("DOCSTORE_PROJECT_REGISTRY", raising=False)
    (tmp_path / "note.md").write_text("# Note\n")
    assert configured_sources() is None
    assert resolve_source("note.md", tmp_path) == ("docs/note.md", tmp_path / "note.md")
    assert resolve_source("docs/note.md", tmp_path) == ("docs/note.md", tmp_path / "note.md")


def test_canonical_shape_uses_registered_prefixes():
    assert is_canonical("propria/docs/reviews/x.md") and is_canonical("docs/a.md")
    assert not is_canonical("other/a.md") and not is_canonical("docs/") and not is_canonical("docs/../a.md")
    assert relative_to_prefix("consignatio/Intake/docs/a/b.md") == "a/b.md"
    assert relative_to_prefix("propria/docs/x.md") == "x.md"
