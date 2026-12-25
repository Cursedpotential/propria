"""Exercise retained byte-body transport and its scratch-file lifetime."""

import csv
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import duckdb


ROOT = Path(__file__).resolve().parents[1]
TOKEN = "synthetic-google-communications-http-only"
TSV_HEADER = [
    "User phone number", "Usage Type", "Start Date/Time", "End Date/Time",
    "Direction", "Directional Usage", "User country", "Remote Country",
    "Remote phone number", "Equipment ID", "Carrier", "Network Carrier",
    "Network Carrier Start Date/Time", "Is WiFi", "Is Hosted Voice", "Is Hangouts", "Is Voicemail",
]


def delimited(header, rows, delimiter):
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=delimiter)
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def fixtures():
    return {
        "google_fi_records_tsv": (
            delimited(TSV_HEADER, [
                ["+12025550101", "USAGE_TYPE_CALL", "2025-01-09 23:07:14 Z",
                 "2025-01-09 23:07:20 Z", "DIRECTION_OUTGOING", "Duration: 1", "US", "US",
                 "+12025550102", "", "TMOBILE", "UNKNOWN", "2025-01-09 00:00:00 Z",
                 "false", "false", "false", "false"],
            ], "\t"), 1,
        ),
        "google_fi_history_csv": (
            delimited(["Date (-04:00)", "Time (-04:00)", "Phone #", "Type", "Duration", "Rate", "Cost"],
                      [["May\u00a017,\u00a02026", "12:16\u202fPM", "Unknown", "Received text", "0:00", "0", "0"]],
                      ","), 1,
        ),
        "google_photos_comments_json": (
            json.dumps({"sharedAlbumComments": [
                {"creationTime": {"timestamp": "1712345678"}, "contentUrl": "https://example.invalid/photo",
                 "text": "Keep  spacing", "contentOwnerName": "Owner, not sender"},
                {"creationTime": {"timestamp": "0"}, "contentUrl": "https://example.invalid/like", "liked": True},
            ]}).encode(), 2,
        ),
    }


class GoogleCommunicationHTTP(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        path = Path(self.temp.name)
        self.scratch = path / "scratch"
        self.scratch.mkdir()
        token_file = path / "token"
        token_file.write_text(TOKEN)
        # Test neither imports live object-store credentials nor reads live sources.
        with patch.dict(os.environ, {"DUCKDB_ELT_TOKEN_FILE": str(token_file),
                                     "DUCKDB_ELT_ROOT": str(self.scratch),
                                     "DUCKDB_ELT_B2_CREDENTIALS_FILE": "",
                                     "DUCKDB_ELT_B2_BUCKETS": ""}):
            with patch.object(sys, "path", [str(ROOT), *sys.path]):
                spec = importlib.util.spec_from_file_location("google_http_elt_server", ROOT / "server.py")
                self.service = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(self.service)
        self.listener = ThreadingHTTPServer(("127.0.0.1", 0), self.service.Handler)
        self.thread = threading.Thread(target=self.listener.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_listener)
        self.opener = build_opener(ProxyHandler({}))

    def close_listener(self):
        self.listener.shutdown()
        self.listener.server_close()
        self.thread.join(timeout=5)

    def post(self, template, body, **extra):
        request = Request(f"http://127.0.0.1:{self.listener.server_port}/extract", data=body,
                          headers={"Authorization": "Bearer " + TOKEN,
                                   "X-Propria-Template": template, **extra})
        return self.opener.open(request, timeout=15)

    def ensure_cleanup(self):
        deadline = time.monotonic() + 2
        while list(self.scratch.glob("duckdb-source-*")) and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(list(self.scratch.glob("duckdb-source-*")), [])

    def assert_receipt(self, name, body, count, receipt):
        self.assertTrue(receipt["complete"])
        self.assertEqual(receipt["count"], count)
        self.assertEqual(receipt["template"], name)
        self.assertEqual(receipt["duckdb_version"], duckdb.__version__)
        self.assertEqual(receipt["template_sha256"], hashlib.sha256(self.service.TEMPLATES[name].encode()).hexdigest())
        self.assertEqual(receipt["source_sha256"], hashlib.sha256(body).hexdigest())
        self.assertEqual(receipt["columns"], ["stored_bytes", "native_fields", "native_metadata"])

    def test_byte_mode_all_three_templates(self):
        for name, (body, count) in fixtures().items():
            with self.subTest(name=name):
                with self.post(name, body) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers.get_content_type(), "application/x-ndjson")
                    lines = [json.loads(line) for line in response]
                self.assert_receipt(name, body, count, lines.pop())
                self.assertEqual(len(lines), count)
                for ordinal, line in enumerate(lines, 1):
                    native = line["record"]
                    metadata = json.loads(native["native_metadata"])
                    self.assertEqual(metadata["record_ordinal"], ordinal)
                    self.assertEqual(metadata["source_row"], json.loads(native["stored_bytes"]))
                self.ensure_cleanup()

    def test_failed_malformed_upload_cleans_source(self):
        # A deliberately invalid epoch forces the selected SQL template to fail.
        invalid = json.dumps({"sharedAlbumComments": [
            {"creationTime": {"timestamp": "bad"}, "contentUrl": "https://example.invalid/a", "liked": True}
        ]}).encode()
        with self.assertRaises(HTTPError) as failure:
            self.post("google_photos_comments_json", invalid)
        self.assertEqual(failure.exception.code, 422)
        failure.exception.close()
        self.ensure_cleanup()

    def test_locator_mode_still_rejects_absent_credentials_and_does_not_stage(self):
        with self.assertRaises(HTTPError) as failure:
            self.post("google_photos_comments_json", b"", **{
                "X-Propria-Source-Mode": "locator",
                "X-Propria-Source-Locator": "b2://synthetic-bucket/source.json",
                "X-Propria-Source-Size": "1",
                "X-Propria-Source-Sha256": "a" * 64,
            })
        self.assertEqual(failure.exception.code, 503)
        failure.exception.close()
        self.ensure_cleanup()

    def test_locator_receipt_uses_caller_pin_and_no_upload(self):
        name = "google_photos_comments_json"
        body, count = fixtures()[name]
        local = Path(self.temp.name) / "locator.json"
        local.write_bytes(body)
        locator = "b2://synthetic-bucket/source.json"
        digest = hashlib.sha256(body).hexdigest()
        # Substitute only network resolution and the S3 connection for an isolated
        # synthetic file. The actual locator dispatch, SQL, rows and receipt run.
        with patch.object(self.service, "B2", {"buckets": ["synthetic-bucket"]}), \
             patch.object(self.service, "_locator_url", return_value=str(local)), \
             patch.object(self.service, "connect", side_effect=lambda **_: duckdb.connect(":memory:")):
            with self.post(name, b"", **{
                "X-Propria-Source-Mode": "locator", "X-Propria-Source-Locator": locator,
                "X-Propria-Source-Size": str(len(body)), "X-Propria-Source-Sha256": digest,
            }) as response:
                lines = [json.loads(line) for line in response]
            receipt = lines.pop()
            self.assert_receipt(name, body, count, receipt)
            self.assertEqual(receipt["source_locator"], locator)
            self.assertEqual(receipt["source_sha256_verified"], "caller_catalog_pin")
            self.assertFalse(receipt["source_staged"])
            self.assertEqual(len(lines), count)
            self.ensure_cleanup()


if __name__ == "__main__":
    unittest.main()
