"""Bounded repository/staged projection regression tests; no live store."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_projection import build_projection
from scope import ROOTS, REPOSITORY_ROOTS, validate_registry
from source_registry import load_sources
from cdc_verify import _matches


class RepositoryLayoutTest(unittest.TestCase):
    def test_physical_roots_preserve_staged_identity_and_exclude_history(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repository"
            staged = Path(temp) / "staged"
            registry = Path(temp) / "registry.json"
            entries = []
            for project, (mirror, prefix) in ROOTS.items():
                directory = root / REPOSITORY_ROOTS[project]
                directory.mkdir(parents=True)
                (directory / "current.md").write_text(project, encoding="utf-8")
                for path in ("archive/old.md", "nested/archive/old.md",
                             "adr/generated/old.md", "adr/0001-old.md",
                             "DECISION_LOG.md", "agents-md-restructure/old.md"):
                    file = directory / path
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text("Historical only", encoding="utf-8")
                entries.append({
                    "project_id": project, "source_root": REPOSITORY_ROOTS[project],
                    "canonical_prefix": prefix, "domains": ["docs"],
                    "included_patterns": ["**/*.md"],
                    "excluded_patterns": ["private/**", "**/to_be_deleted/**"] + [
                        other[0][len(mirror) + 1:] + "/**"
                        for name, other in ROOTS.items()
                        if name != project and other[0].startswith(mirror + "/")
                    ],
                    "registration_status": "active",
                    "ingestion_status": "current-full-source" if project == "probata" else "pending-multi-root-cdc",
                    "required": True,
                })
            payload = {"schema": "propria-docstore-source-registry-v1",
                       "layout": "repository", "monorepo_root": str(root),
                       "projects": entries}
            registry.write_text(json.dumps(payload), encoding="utf-8")
            sources, _ = load_sources(registry, root / "docs", multi_root_enabled=True)
            self.assertEqual(len(sources), 7)
            for source in sources:
                self.assertEqual(source.root, root / REPOSITORY_ROOTS[source.project_id])
                self.assertEqual(source.canonical_prefix, ROOTS[source.project_id][1])
                self.assertFalse(_matches("nested/archive/old.md", source))
                self.assertFalse(_matches("archive/old.md", source))
            result = build_projection(registry, staged, str(staged))
            self.assertEqual(result["total_kept"], 7)
            generated = staged / "docstore-source-registry.json"
            projected = json.loads(generated.read_text(encoding="utf-8"))
            self.assertEqual(projected["layout"], "staged")
            validate_registry(projected)
            for entry in projected["projects"]:
                mirror, prefix = ROOTS[entry["project_id"]]
                self.assertEqual((entry["source_root"], entry["canonical_prefix"]), (mirror, prefix))
                self.assertTrue((staged / mirror / "current.md").is_file())
                self.assertFalse((staged / mirror / "archive/old.md").exists())
            loaded, _ = load_sources(generated, staged / "docs", multi_root_enabled=True)
            self.assertEqual(len(loaded), 7)
            payload["projects"][1]["source_root"] = ROOTS["probata"][0]
            with self.assertRaises(ValueError):
                validate_registry(payload)


if __name__ == "__main__":
    unittest.main()
