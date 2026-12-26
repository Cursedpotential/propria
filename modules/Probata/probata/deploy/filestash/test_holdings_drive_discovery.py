"""Synthetic tests for the read-only Drive discovery command (no provider credentials)."""

from contextlib import redirect_stdout
from io import StringIO
import json
from urllib.parse import parse_qs, urlsplit

import unittest
from unittest.mock import patch

import holdings_drive_inventory as subject
from holdings_access import AccessError


BINDING = {
    "provider": "gdrive", "account": "fixture-account", "root": "fixture-root",
    "folder_id": "root_fixture", "locator_prefix": "fixture", "managed_directories": ["Managed"],
}
NOW = "2026-12-26T00:00:00+00:00"


def metadata(native_id, name, mime, version="3", head=None, sha=None):
    row = {
        "id": native_id, "name": name, "mimeType": mime, "version": version,
        "parents": ["root_fixture"], "trashed": False,
        "webViewLink": "https://example.invalid/file/" + native_id + "/view",
        "capabilities": {"canDownload": True},
    }
    if head is not None:
        row.update(headRevisionId=head, size="12")
    if sha is not None:
        row["sha256Checksum"] = sha
    return row


class FixtureRoot:
    folder_id = BINDING["folder_id"]
    managed_directories = frozenset(BINDING["managed_directories"])

    def __init__(self, rows, exclusions=None):
        self.rows = {r["id"]: r for r in rows}
        self.exclusions = exclusions or {}
        self.lookups = []

    def _access_token(self):
        return "fixture-token"

    def current(self, native_id):
        self.lookups.append(native_id)
        if native_id in self.exclusions:
            raise AccessError(self.exclusions[native_id])
        row = self.rows[native_id]
        return {
            "native_id": native_id, "relative_path": [row["name"]],
            "version": row.get("headRevisionId") or row["version"],
            "version_source": "drive_head_revision" if row.get("headRevisionId") else "drive_file_version",
            "can_download": True,
        }

    def _children(self, _folder):
        raise AssertionError("Discovery command must not start the root inventory walker")

    def open(self, *_args):
        raise AssertionError("Discovery must not download files")


class DiscoverPageTests(unittest.TestCase):
    def patch_json(self, value):
        mock = patch.object(subject, "_json", value)
        mock.start()
        self.addCleanup(mock.stop)

    def test_native_docs_shortcuts_and_binary_candidates(self):
        rows = [
            metadata("doc_a", "Review", "application/vnd.google-apps.document"),
            metadata("archive_b", "Backup.zip", "application/zip", head="rev_b", sha="a" * 64),
            metadata("shortcut_c", "Linked", "application/vnd.google-apps.shortcut"),
            metadata("outside_d", "Private outside root", "text/plain"),
            metadata("blocked_e", "Managed", "application/vnd.google-apps.folder"),
            metadata("error_f", "Unknown membership", "text/plain"),
        ]
        rows[2]["shortcutDetails"] = {"targetId": "unread_target", "targetMimeType": "text/plain"}
        root = FixtureRoot(rows, {"outside_d": "not_found", "error_f": "unavailable"})
        calls = []

        def list_metadata(url, authorization):
            calls.append((url, authorization))
            return {"files": rows}

        self.patch_json(list_metadata)
        result = subject.discover_page(root, BINDING, "where's backup", NOW)
        assert [item["native_id"] for item in result["items"]] == ["doc_a", "archive_b", "shortcut_c"]
        assert all(item["kind"] == "discovery_candidate" and item["source_status"] == "discovery_only"
                   for item in result["items"])
        assert result["items"][0]["native_version"] == "3"
        assert result["items"][0]["provider_sha256"] is None
        assert result["items"][1]["provider_sha256"] == "a"*64
        assert result["items"][2]["shortcut_reference"]["targetId"] == "unread_target"
        assert "unread_target" not in root.lookups
        assert not result["summary"]["catalog_complete"]
        assert result["summary"]["counts"]["verification_unavailable"] == 1
        assert not result["summary"]["query_exhausted"]
        assert len(calls) == 1
        params = parse_qs(urlsplit(calls[0][0]).query)
        assert params["q"] == ["trashed = false and (name contains 'where\\'s backup' or fullText contains 'where\\'s backup')"]
        assert "alt" not in params
        assert params["pageSize"] == ["20"]
        assert params["fields"] == [subject.DISCOVERY_FIELDS]


    def test_empty_page_resume_preserves_token_and_scope(self):
        root = FixtureRoot([])
        requests = []

        def list_metadata(url, _authorization):
            params = parse_qs(urlsplit(url).query)
            requests.append(params)
            token = params.get("pageToken")
            return {"files": [], "nextPageToken": "opaque+/="} if token is None else {"files": []}

        self.patch_json(list_metadata)
        first = subject.discover_page(root, BINDING, "folder", NOW, mode="name", page_size=10)
        assert first["items"] == []
        assert not first["summary"]["query_exhausted"]
        cursor = first["summary"]["next_cursor"]
        second = subject.discover_page(root, BINDING, "folder", NOW, mode="name", page_size=10, cursor=cursor)
        assert second["summary"]["query_exhausted"]
        assert requests[-1]["pageToken"] == ["opaque+/="]
        with self.assertRaisesRegex(ValueError, "does not match"):
            subject.discover_page(root, {**BINDING, "account": "other"}, "folder", NOW,
                                  mode="name", page_size=10, cursor=cursor)
        with self.assertRaisesRegex(ValueError, "does not match"):
            subject.discover_page(root, BINDING, "changed", NOW, mode="name", page_size=10, cursor=cursor)
        assert len(requests) == 2


    def test_provider_incomplete_and_auth_failure_are_not_empty_success(self):
        root = FixtureRoot([])
        self.patch_json(lambda *_: {"files": [], "incompleteSearch": True})
        result = subject.discover_page(root, BINDING, "query", NOW)
        assert not result["summary"]["query_exhausted"]
        assert result["summary"]["provider_incomplete_search"]

        def denied(*_args):
            raise AccessError("forbidden")

        self.patch_json(denied)
        with self.assertRaisesRegex(AccessError, "forbidden"):
            subject.discover_page(root, BINDING, "query", NOW)


    def test_metadata_change_excluded_and_not_claimed_complete(self):
        row = metadata("doc", "Review", "application/vnd.google-apps.document")
        root = FixtureRoot([{**row, "version": "4"}])
        self.patch_json(lambda *_: {"files": [row]})
        result = subject.discover_page(root, BINDING, "review", NOW)
        assert not result["items"]
        assert result["summary"]["counts"]["changed_or_unaddressable"] == 1
        assert not result["summary"]["query_exhausted"]


    def test_invalid_or_repeated_cursor_rejected(self):
        root = FixtureRoot([])
        self.patch_json(lambda *_: {"files": [], "nextPageToken": "repeat"})
        first = subject.discover_page(root, BINDING, "query", NOW)
        with self.assertRaisesRegex(AccessError, "unavailable"):
            subject.discover_page(root, BINDING, "query", NOW, cursor=first["summary"]["next_cursor"])
        with self.assertRaisesRegex(ValueError, "page size"):
            subject.discover_page(root, BINDING, "query", NOW, page_size=0)


    def test_strict_inventory_still_excludes_discovery_only_records(self):
        rows = [
            metadata("native_doc", "Review", "application/vnd.google-apps.document"),
            metadata("no_sha", "Other.txt", "text/plain", head="rev_1"),
            metadata("valid", "Backup.zip", "application/zip", head="rev_2", sha="a" * 64),
        ]
        root = FixtureRoot(rows)
        with patch.object(subject, "credential", return_value={}), \
                patch.object(subject, "DriveRoot", return_value=root), \
                patch.object(root, "_children", return_value=rows):
            events = list(subject.inventory(BINDING, subject.Path("/fixture"), NOW))
        assert [row["kind"] for row in events] == ["file", "summary"]
        assert events[0]["native_id"] == "valid"
        assert events[1]["counts"]["without_exact_download"] == 1
        assert events[1]["counts"]["without_provider_digest"] == 1


    def test_cli_discovery_does_not_call_inventory_publisher(self):
        row = metadata("doc", "Review", "application/vnd.google-apps.document")
        root = FixtureRoot([row])
        self.patch_json(lambda *_: {"files": [row]})
        output = StringIO()
        with patch.dict(subject.os.environ, {
            "HOLDINGS_PROVIDER_CONFIG": "/fixture/config", "HOLDINGS_PROVIDER_SECRET_DIR": "/fixture/secret",
        }), patch.object(subject.Path, "read_bytes", return_value=b"{}"), \
                patch.object(subject, "configured_mounts", return_value=[("fixture", BINDING)]), \
                patch.object(subject, "credential", return_value={}), \
                patch.object(subject, "DriveRoot", return_value=root), \
                patch.object(subject, "inventory", side_effect=AssertionError("Inventory was called")), \
                patch("sys.argv", ["holdings_drive_inventory.py", "fixture", "--discover", "review"]), \
                redirect_stdout(output):
            subject.main()
        results = [json.loads(line) for line in output.getvalue().splitlines()]
        assert [row["kind"] for row in results] == ["discovery_candidate", "discovery_summary"]
        assert results[0]["source_status"] == "discovery_only"
        assert results[1]["query_exhausted"]


if __name__ == "__main__":
    unittest.main()
