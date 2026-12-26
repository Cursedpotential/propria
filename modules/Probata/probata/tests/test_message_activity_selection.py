"""Fictional version-pinned source selection checks."""

import hashlib
import unittest
from scripts.read_message_activity_selection import verify_selected


class SelectionTests(unittest.TestCase):
    def test_missing_changed_and_valid(self):
        source = {"record": "raw:sample", "version": "v1", "location": "fixture:sample"}
        rows = [
            {"id": "message:one", "body": "sample", "direction": "sent", "source": source},
            {"id": "message:two", "body": "changed", "direction": "sent", "source": source},
        ]
        pins = [
            {
                "id": f"message:{key}",
                "body_sha256": hashlib.sha256(b"sample").hexdigest(),
                "direction": "sent",
                "source": source,
            }
            for key in ("one", "two", "three")
        ]
        result = verify_selected(pins, rows)
        self.assertEqual([r["id"] for r in result["rows"]], ["message:one"])
        self.assertEqual(
            [r["reason"] for r in result["source_failures"]], ["source_pin_mismatch", "source_unavailable"]
        )

    def test_unexpected_source_is_never_sent(self):
        with self.assertRaises(ValueError):
            verify_selected([], [{"id": "message:unexpected"}])


if __name__ == "__main__":
    unittest.main()
