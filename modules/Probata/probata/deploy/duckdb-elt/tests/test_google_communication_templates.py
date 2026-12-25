"""Execute declarative Fi and Photos templates against synthetic source files."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

import duckdb

TEMPLATES = json.loads((Path(__file__).resolve().parents[1] / "templates.json").read_bytes())
TSV = ["User phone number", "Usage Type", "Start Date/Time", "End Date/Time",
       "Direction", "Directional Usage", "User country", "Remote Country",
       "Remote phone number", "Equipment ID", "Carrier", "Network Carrier",
       "Network Carrier Start Date/Time", "Is WiFi", "Is Hosted Voice", "Is Hangouts", "Is Voicemail"]
CSV = ["Date (-04:00)", "Time (-04:00)", "Phone #", "Type", "Duration", "Rate", "Cost"]


class GoogleCommunicationTemplates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "fixture"
        self.db = duckdb.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("SET TimeZone='America/Detroit'")

    def delimited(self, header, rows, delimiter):
        with self.path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter=delimiter)
            writer.writerow(header)
            writer.writerows(rows)

    def photos(self, records):
        self.path.write_text(json.dumps({"sharedAlbumComments": records}, ensure_ascii=False), encoding="utf-8")

    def execute(self, key):
        query = TEMPLATES[key].replace("__PROPRIA_SOURCE_URL__", str(self.path).replace("'", "''"))
        result = self.db.execute(query)
        self.assertEqual([c[0] for c in result.description], ["stored_bytes", "native_fields", "native_metadata"])
        output = [tuple(json.loads(value) for value in row) for row in result.fetchall()]
        for i, (stored, fields, metadata) in enumerate(output, 1):
            self.assertEqual(metadata["record_ordinal"], i)
            self.assertEqual(metadata["source_row"], stored)
            self.assertEqual(metadata["stored_bytes_representation"], "duckdb_canonical_source_row_json")
            self.assertFalse(metadata["source_byte_offsets_available"])
            self.assertNotIn("sender", fields)
            self.assertNotIn("recipients", fields)
        return output

    def test_fi_takeout(self):
        rows = [
            ["+12025550101", "USAGE_TYPE_CALL", "2025-01-09 23:07:14 Z", "2025-01-09 23:07:20 Z",
             "DIRECTION_OUTGOING", "Duration: 1", "US", "US", "+12025550102", "", "TMOBILE",
             "UNKNOWN", "2025-01-09 00:00:00 Z", "false", "false", "false", "false"],
            ["00123", "USAGE_TYPE_RCS", "2024-01-09 23:07:14 +02:00", "", "DIRECTION_INCOMING",
             "", "", "", "Unknown", "", "", "", "", "", "", "", ""],
        ]
        self.delimited(TSV, rows, "\t")
        out = self.execute("google_fi_records_tsv")
        self.assertEqual([r[0] for r in out], [dict(zip(TSV, row)) for row in rows])
        self.assertEqual(out[0][1]["occurred_at"], "2025-01-09T23:07:14Z")
        self.assertEqual(out[0][1]["end_timestamp"], "2025-01-09T23:07:20Z")
        self.assertEqual(out[1][1]["occurred_at"], "2024-01-09T21:07:14Z")
        self.assertEqual(out[0][1]["direction"], "outbound")
        self.assertEqual(out[1][1]["direction"], "inbound")
        self.assertEqual(out[1][1]["owner_phone_as_recorded"], "00123")
        self.assertTrue(all(not r[1]["message_body_available"] and "body" not in r[1] for r in out))

    def test_fi_portal(self):
        rows = [["May\u00a017,\u00a02026", "12:16\u202fPM", "Unknown", "Received text", "0:00", "0", "0"],
                ["January 3, 2025", "1:02 AM", "0001", "Missed call", "", "", ""]]
        self.delimited(CSV, rows, ",")
        out = self.execute("google_fi_history_csv")
        self.assertEqual([r[0] for r in out], [dict(zip(CSV, row)) for row in rows])
        self.assertEqual(out[0][1]["occurred_at"], "2026-05-17T16:16:00Z")
        self.assertEqual(out[1][1]["occurred_at"], "2025-01-03T05:02:00Z")
        self.assertEqual(out[0][1]["event_type"], "text_event")
        self.assertEqual(out[1][1]["event_type"], "missed_call")
        self.assertTrue(all("owner_phone_as_recorded" not in r[1] and not r[1]["message_body_available"] for r in out))

    def test_photos(self):
        rows = [{"creationTime": {"timestamp": "1712345678", "formatted": "source display"},
                 "contentUrl": "https://example.invalid/1", "text": "Keep  spacing \n and unicode: \u00e9",
                 "contentOwnerName": "Photo owner, not sender", "unknown": {"values": [None, True, "x"]}},
                {"creationTime": {"timestamp": "0"}, "contentUrl": "https://example.invalid/2", "liked": True},
                {"creationTime": {"timestamp": "1"}, "contentUrl": "https://example.invalid/3", "liked": False}]
        self.photos(rows)
        out = self.execute("google_photos_comments_json")
        self.assertEqual([r[0] for r in out], rows)
        self.assertEqual(out[0][1]["body"], rows[0]["text"])
        self.assertEqual(out[0][1]["content_owner_name"], rows[0]["contentOwnerName"])
        self.assertNotIn("liked", out[0][1])
        self.assertEqual(out[1][1]["occurred_at"], "1970-01-01T00:00:00Z")
        self.assertEqual(out[1][1]["record_kind"], "object")
        self.assertEqual(out[1][1]["body"], "")
        self.assertIs(out[1][1]["liked"], True)
        self.assertIs(out[2][1]["liked"], False)

    def test_invalid(self):
        header = CSV.copy()
        header[1] = "Time (-05:00)"
        self.delimited(header, [["May 17, 2026", "12:16 PM", "Unknown", "Received text", "", "", ""]], ",")
        with self.assertRaises(duckdb.Error):
            self.execute("google_fi_history_csv")
        self.photos([{"creationTime": {"timestamp": "bad"}, "contentUrl": "x", "liked": True}])
        with self.assertRaises(duckdb.Error):
            self.execute("google_photos_comments_json")


if __name__ == "__main__":
    unittest.main()
