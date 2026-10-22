"""Verify the bounded registry-classification manifest and its generated SQL contract.

Inputs: the sibling classification generator and proposed SQL artifact.
Outputs: focused unittest assertions.
Side effects: none; no database connection or filesystem writes occur.
Choose this test over the registry builder tests because this patch must remain narrow and non-destructive.

Byline: Codex · GPT-6 · 2026-10-06.
"""

from __future__ import annotations

import importlib.util
import re
import sys
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).with_name("catalog_registry_classify_20261006.py")
SPEC = importlib.util.spec_from_file_location("registry_classify", MODULE_PATH)
assert SPEC and SPEC.loader
registry_classify = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = registry_classify
SPEC.loader.exec_module(registry_classify)


class RegistryClassificationManifestTests(unittest.TestCase):
    """Check reviewed scope, retained unknowns, and snapshot guards."""

    def test_manifest_is_unique_and_covers_all_initial_unknowns(self) -> None:
        """Require three guarded batches to account for all 33 original unknowns."""
        manifest = registry_classify.render_manifest()
        keys = [
            (entry["object_schema"], entry["object_name"])
            for entry in (
                manifest["proposed_updates"]
                + manifest["followup_classifications"]
                + manifest["final_classifications"]
            )
        ]

        self.assertEqual(len(manifest["proposed_updates"]), 19)
        self.assertEqual(len(manifest["followup_classifications"]), 9)
        self.assertEqual(len(manifest["final_classifications"]), 5)
        self.assertEqual(len(keys), 33)
        self.assertEqual(len(set(keys)), len(keys))
        self.assertEqual(manifest["live_unknown_count"], 33)
        self.assertEqual(manifest["remaining_unknown_after_first_batch"], 14)
        self.assertEqual(manifest["remaining_unknown_after_all_batches"], 0)
        self.assertEqual(manifest["unclassified_count"], 0)
        self.assertEqual(manifest["unclassified"], {})

    def test_each_update_has_a_valid_source_snapshot_digest_and_reason(self) -> None:
        """Require full-row digests and non-empty classification provenance on every update."""
        for entry in (
            registry_classify.CLASSIFICATIONS
            + registry_classify.FOLLOWUP_CLASSIFICATIONS
            + registry_classify.FINAL_CLASSIFICATIONS
        ):
            with self.subTest(table=f"{entry.object_schema}.{entry.object_name}"):
                self.assertRegex(entry.expected_md5, re.compile(r"^[0-9a-f]{32}$"))
                self.assertTrue(entry.kind)
                self.assertTrue(entry.status)
                self.assertTrue(entry.covers)
                self.assertTrue(entry.made_by)
                self.assertTrue(entry.evidence)

    def test_sql_audits_prior_payload_and_uses_compare_and_set_guards(self) -> None:
        """Require durable prior payload snapshots and idempotent stale-row protection."""
        generated = registry_classify.render_sql()
        saved_file = MODULE_PATH.with_suffix(".sql").read_text(encoding="utf-8")

        self.assertEqual(generated, saved_file)
        self.assertIn("applies only the 19 exact reviewed row digests", generated)
        self.assertNotIn("('knowledge', 'evidence_contents'", generated)
        self.assertNotIn("('media', 'photos'", generated)
        self.assertIn("prior_payload jsonb NOT NULL", generated)
        self.assertIn("proposed_payload jsonb NOT NULL", generated)
        self.assertIn("md5(to_jsonb(g)::text)=d.expected_md5", generated)
        self.assertIn("ON CONFLICT (batch_id, object_schema, object_name) DO NOTHING", generated)
        self.assertIn("a.proposed_payload=to_jsonb(g)", generated)
        self.assertNotIn("as_of=d.as_of", generated)
        self.assertNotIn("'as_of', as_of", generated)

    def test_sql_contains_no_drop_delete_or_truncate_statement(self) -> None:
        """Reject destructive statements in the proposed classification patch."""
        generated = registry_classify.render_sql()

        self.assertNotRegex(generated, re.compile(r"(?im)^\s*(DROP|DELETE|TRUNCATE)\b"))
        self.assertIn("UPDATE raw_duck.catalog_registry", generated)
        self.assertNotIn("DROP TABLE", generated)

    def test_later_batches_are_hash_guarded_and_have_local_timeouts(self) -> None:
        """Require independent reviewed follow-up SQL with bounded lock and statement waits."""
        followup = registry_classify.render_sql(
            registry_classify.FOLLOWUP_CLASSIFICATIONS,
            "catalog-registry-classify-20261006-followup-v1",
            "nine-historical-snapshots",
            "catalog_registry_classify_20261006_followup.sql",
            True,
        )
        final = registry_classify.render_sql(
            registry_classify.FINAL_CLASSIFICATIONS,
            "catalog-registry-classify-20261006-final-v1",
            "five-scope-and-audit",
            "catalog_registry_classify_20261006_final.sql",
            True,
        )
        for sql, batch_size in ((followup, 9), (final, 5)):
            with self.subTest(batch_size=batch_size):
                self.assertIn(f"applies only {batch_size} exact reviewed row digests", sql)
                self.assertIn("SET LOCAL lock_timeout = '15s';", sql)
                self.assertIn("SET LOCAL statement_timeout = '120s';", sql)
                self.assertIn("md5(to_jsonb(g)::text)=d.expected_md5", sql)
                self.assertNotRegex(sql, re.compile(r"(?im)^\s*(DROP|DELETE|TRUNCATE)\b"))


if __name__ == "__main__":
    unittest.main()
