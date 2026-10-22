"""Verify that catalog admission accepts both real SDK receipt shapes safely.

Inputs: synthetic Go/Python history receipts. Outputs: unittest assertions.
Effects: none. Choose when adapting physical receipt compatibility.
Byline: Codex / GPT-6 / 2026-10-07.
"""
import unittest
from restoration_zero_catalog_20261006 import completed_activity_count


class ReceiptHistoryTests(unittest.TestCase):
    """Reject malformed histories and conserve completed Activity counts."""

    def test_both_sdk_shapes_and_incomplete_history(self):
        """Accept known history formats while retaining incomplete counts for rejection."""
        self.assertEqual(completed_activity_count({'events': {'ActivityTaskCompleted': 5}}), 5)
        self.assertEqual(completed_activity_count({'events': [1, 12, 12, 12, 12, 12, 2]}), 5)
        self.assertEqual(completed_activity_count({'events': [1, 12, 12, 12, 12, 2]}), 4)

    def test_malformed_histories(self):
        """Reject coercible strings and booleans rather than fabricating completion counts."""
        for events in (None, 'five', [12, '12'], [True, 12], {'ActivityTaskCompleted': '5'},
                       {'ActivityTaskCompleted': True}, {'ActivityTaskCompleted': -1}):
            with self.subTest(events=events), self.assertRaises(ValueError):
                completed_activity_count({'events': events})


if __name__ == '__main__':
    unittest.main()
