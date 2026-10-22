"""Check Takeout backlog holds and current-listing guards before cloud transfer."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "takeout_backlog_worker", Path(__file__).with_name("takeout_backlog_worker.py")
)
assert SPEC and SPEC.loader
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


def group(names: list[str], sizes: list[int], stamp: str = "20250218T023228Z") -> dict:
    """Build one small candidate group for classification tests."""
    prefix = "consignatio/vault/v1/source-a"
    return {"source_prefix": prefix, "export_stamp_candidate": stamp,
            "object_keys": [prefix + "/" + name for name in names],
            "zip_bytes": sum(sizes)}


class BacklogTests(TestCase):
    """Preserve export-unit boundaries and per-object catalog drift checks."""

    def test_contiguous_numbered_parts_admitted(self) -> None:
        """A conventional two-part unit remains eligible for current listing."""
        names = [f"takeout-20250218T023228Z-{number:03}.zip" for number in (1, 2)]
        self.assertIsNone(worker.classify(group(names, [100, 200])))

    def test_mangled_and_missing_parts_held(self) -> None:
        """Malformed suffixes and missing numbers cannot be guessed into a unit."""
        self.assertIn("nonstandard", worker.classify(group(
            ["takeout-20250218T023228Z-001-022.zip"], [100]
        )))
        self.assertIn("missing", worker.classify(group(
            ["takeout-20250218T023228Z-001.zip", "takeout-20250218T023228Z-003.zip"],
            [100, 200],
        )))

    def test_zero_byte_part_held(self) -> None:
        """A ZIP with no body is a corrupt candidate, even with a valid name."""
        self.assertIn("zero-byte", worker.classify(group(
            ["takeout-20250218T023228Z-001.zip"], [0]
        )))

    def test_exact_per_key_size_required(self) -> None:
        """Matching group totals cannot hide a changed individual ZIP part."""
        names = [f"takeout-20250218T023228Z-{number:03}.zip" for number in (1, 2)]
        candidate = group(names, [100, 200])
        listing = [{"Name": names[0], "ID": "v1", "Size": 110},
                   {"Name": names[1], "ID": "v2", "Size": 190}]
        response = type("Response", (), {"stdout": json.dumps(listing)})()
        expected = dict(zip(candidate["object_keys"], [100, 200], strict=True))
        with patch.object(worker.subprocess, "run", return_value=response):
            with self.assertRaisesRegex(ValueError, "per_key_size_differs"):
                worker.current_objects(candidate, "b2", "bucket", expected)

    def test_new_same_stamp_part_blocks_dated_group(self) -> None:
        """A part added after cataloging cannot be silently folded into a saved unit."""
        first = "takeout-20250218T023228Z-001.zip"
        candidate = group([first], [100])
        listing = [{"Name": first, "ID": "v1", "Size": 100},
                   {"Name": "takeout-20250218T023228Z-002.zip", "ID": "v2", "Size": 100}]
        response = type("Response", (), {"stdout": json.dumps(listing)})()
        with patch.object(worker.subprocess, "run", return_value=response):
            with self.assertRaisesRegex(ValueError, "part_set_differs"):
                worker.current_objects(candidate, "b2", "bucket",
                                       {candidate["object_keys"][0]: 100})


if __name__ == "__main__":
    main()
