"""Verify quarantine repair boundaries without accessing filesystems or PostgreSQL.

Inputs: synthetic receipt bytes; outputs: unittest results; side effects: none.
Choose before the live bounded repair to reject ambiguous or unverified move evidence.
Byline: Codex · GPT-6 · 2026-10-06.
"""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
import quarantine_catalog_reconcile_20261006 as repair


class RepairTests(unittest.TestCase):
    """Exercise receipt rejection and SQL stage isolation using synthetic inputs only."""
    def test_prepare_does_not_require_completed_repair(self):
        """Preparation checks conflicts without demanding missing F rows already exist."""
        sql = repair.sql_for([], "prepare")
        self.assertNotIn("missing quarantine occurrence", sql)
        self.assertNotIn("INSERT INTO", sql)
        self.assertTrue(sql.endswith("ROLLBACK;\n"))

    def test_verify_cannot_mutate_catalog(self):
        """Readback enforces occurrence and audit completion while issuing no data mutation."""
        sql = repair.sql_for([], "verify")
        self.assertIn("missing quarantine occurrence", sql)
        self.assertIn("missing quarantine audit", sql)
        self.assertNotIn("INSERT INTO", sql)
        self.assertNotIn("UPDATE raw_duck", sql)

    def test_apply_preserves_existing_identities(self):
        """Mutation retains occurrence identities and avoids deleting or overwriting source hashes."""
        sql = repair.sql_for([], "apply")
        self.assertIn("original occurrence fields changed", sql)
        self.assertIn("WHERE NOT EXISTS", sql)
        self.assertNotIn("DELETE FROM", sql)
        self.assertNotIn("SET md5", sql)
        self.assertTrue(sql.endswith("COMMIT;\n"))

    def test_only_verified_moves_count_and_duplicates_fail(self):
        """Skip non-moves but reject duplicate or wrong-destination historical receipts."""
        record = {"decision": "moved", "src": "F:"+chr(92)+"case"+chr(92)+"a.txt", "dst": "F:"+chr(92)+"_quarantine_zero_filled"+chr(92)+"case"+chr(92)+"a.txt", "size": 9, "time": "2026-09-13T12:00:00Z"}
        d = b"source\tdest\tsize\tresult\tpost_check\tverified_zero\n"
        content = {repair.FILES[0]: d, repair.FILES[1]: (json.dumps(record)+"\n"+json.dumps({"decision":"skip_missing"})).encode(), repair.FILES[2]: b""}
        with patch.object(repair, "EXPECTED", {"local/F-case":1}), patch.object(Path, "read_bytes", lambda p: content[p.name]):
            rows, hashes = repair.normalize(Path("unused"))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][7], 1)
            self.assertEqual(len(hashes), 3)
            content[repair.FILES[2]] = json.dumps(record).encode()
            with self.assertRaises(ValueError):
                repair.normalize(Path("unused"))
            content[repair.FILES[2]] = b""
            record["dst"] = "wrong"
            content[repair.FILES[1]] = json.dumps(record).encode()
            with self.assertRaises(ValueError):
                repair.normalize(Path("unused"))


if __name__ == "__main__":
    unittest.main()
