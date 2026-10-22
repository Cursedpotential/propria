"""Check Takeout grouping and archive-path safety before cloud writes."""

from __future__ import annotations

import io
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile


SPEC = importlib.util.spec_from_file_location(
    "takeout_bundle_restore", Path(__file__).with_name("takeout_bundle_restore.py")
)
assert SPEC and SPEC.loader
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


class FakeB2:
    """Serve a tiny immutable ZIP by exact byte range for structural tests."""

    def __init__(self, data: bytes) -> None:
        """Store one in-memory ZIP as a range-readable fixture."""
        self.data = data

    def range(self, file_id: str, total: int, start: int, length: int) -> bytes:
        """Return one exact fixture range, rejecting wrong pin or total."""
        assert file_id == "version-1" and total == len(self.data)
        return self.data[start:start + length]


def make_zip(names: list[str]) -> bytes:
    """Create a small ZIP with chosen member paths for behavior checks."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, b"content")
    return buffer.getvalue()


class TakeoutBundleTests(unittest.TestCase):
    """Protect source grouping and untrusted archive path handling."""

    def test_export_group_rejects_gap(self) -> None:
        """A missing numbered part blocks reconstruction of the export."""
        rows = [
            {"Name": "takeout-20231119T033545Z-001.zip", "ID": "v1", "Size": 10},
            {"Name": "takeout-20231119T033545Z-003.zip", "ID": "v3", "Size": 10},
        ]
        with self.assertRaisesRegex(ValueError, "incomplete_numbered_export"):
            tool.select_parts(rows, "20231119T033545Z")

    def test_path_escape_and_normalization_rejected(self) -> None:
        """A ZIP member cannot escape or ambiguously rename the Takeout tree."""
        for name in ("Takeout/../secret.txt", "Takeout//photo.jpg", "Takeout\\photo.jpg",
                     "/Takeout/photo.jpg", "Other/photo.jpg"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                tool.member_key(name)

    def test_duplicate_member_across_parts_rejected(self) -> None:
        """Two ZIP parts cannot silently overwrite the same extracted path."""
        data = make_zip(["Takeout/Google Photos/photo.jpg"])
        parts = [
            {"Name": "takeout-20231119T033545Z-001.zip", "ID": "version-1", "Size": len(data)},
            {"Name": "takeout-20231119T033545Z-002.zip", "ID": "version-1", "Size": len(data)},
        ]
        with self.assertRaisesRegex(ValueError, "duplicate_or_symlink_member"):
            tool.plan_members(FakeB2(data), parts)

    def test_job_file_supplies_paths_and_explicit_flag_overrides(self) -> None:
        """One reusable job file supplies required inputs while phase can vary per call."""
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "job.json"
            job.write_text(json.dumps({
                "bucket": "example-bucket", "rclone_remote": "archive",
                "zip_prefix": "incoming/example", "export_stamp": "20250218T023228Z",
                "dest_parent": "preserved/example", "workdir": str(Path(directory) / "work"),
                "credentials_env": str(Path(directory) / "private.env"),
                "phase": "plan", "max_members": 5,
            }), encoding="utf-8")
            options = tool.args(["--job-file", str(job), "--phase", "extract",
                                 "--max-members", "2"])
            self.assertEqual(options.phase, "extract")
            self.assertEqual(options.max_members, 2)
            self.assertEqual(options.zip_prefix, "incoming/example")
            self.assertEqual(options.workdir, Path(directory) / "work")

    def test_job_file_rejects_unknown_options(self) -> None:
        """Typos in a reusable job fail before a cloud client is created."""
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "job.json"
            job.write_text('{"buckte": "wrong"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid_job_file_keys"):
                tool.args(["--job-file", str(job)])


if __name__ == "__main__":
    unittest.main()
