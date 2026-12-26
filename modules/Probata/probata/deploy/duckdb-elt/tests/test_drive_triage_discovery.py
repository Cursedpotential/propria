"""Synthetic, metadata-only checks for the export preview."""
import hashlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from holdings.drive_triage_discovery import preview, checked_manifest

class PreviewTest(unittest.TestCase):
    def test_preview_dedupe_conflicts_unknowns_no_data_bodies(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            manifest, mapping, receipts = [base / n for n in ("manifest.json", "map.json", "receipts.json")]
            p1 = "drive_triage_index_20261220_1959_part_001.ndjson"
            p2 = "drive_triage_index_20261220_1959_part_002.ndjson"
            row = {"fileId":"syntheticNative01","name":"takeout.zip","account":"scope-a","body":"DO NOT OUTPUT"}
            alt = {**row,"name":"renamed.zip"}
            unknown = {"fileId":"syntheticNative02","name":"Voice", "account":"unknown-scope","md5":"a"*32}
            files = []
            for filename, fid, rows in ((p1,"syntheticPart01",[row,row]),(p2,"syntheticPart02",[alt,unknown])):
                data = b"".join(json.dumps(r).encode()+b"\n" for r in rows)
                (base/filename).write_bytes(data)
                files.append({"name":filename,"file_id":fid,"line_count":len(rows),"bytes":len(data)})
            files.append({"name":"drive_triage_bundles_20261220_1959_part_001.ndjson","file_id":"syntheticBundle01","line_count":1,"bytes":100})
            m={"source_spreadsheet_id":"syntheticSheet01","exported_at":"2026-12-21T01:03:12.202Z","total_index_rows_exported":4,"files":files}
            manifest.write_text(json.dumps(m))
            mapping.write_text(json.dumps({"native_id":"fileId","filename":"name","account":"account","md5":"md5"}))
            out = io.StringIO()
            stats=preview(manifest,base,mapping,accounts=["scope-a"],output=out)
            rows=[json.loads(x) for x in out.getvalue().splitlines()[:-1]]
            self.assertEqual(len(rows),3)
            self.assertEqual(stats["candidate_identities"],2)
            variants = [r for r in rows if r["native_id"] == "syntheticNative01"]
            self.assertEqual(len({r["candidate_id"] for r in variants}), 1)
            self.assertEqual(len({r["snapshot_observation_id"] for r in variants}), 2)
            # Repeated rows are one observation; unchanged replay preserves every variant key.
            self.assertEqual(len({r["snapshot_observation_id"] for r in rows}), len(rows))
            self.assertTrue(all(re.fullmatch(r"[a-f0-9]{64}", r["snapshot_observation_id"]) for r in rows))
            replay = io.StringIO()
            preview(manifest, base, mapping, accounts=["scope-a"], output=replay)
            self.assertEqual(out.getvalue(), replay.getvalue())
            self.assertEqual(stats["repeated_rows"],1)
            self.assertEqual(stats["conflicting_identities"],1)
            self.assertEqual(stats["unknown_account_identities"],1)
            self.assertEqual(stats["bundle_parts_not_file_rows"],1)
            self.assertNotIn("DO NOT OUTPUT",out.getvalue())
            self.assertTrue(all(r["native_version"] is None and r["root"] is None and not r["account_verified"] for r in rows))
            # Declared byte mismatch is rejected before any candidate output.
            m["files"][0]["bytes"]+=1
            manifest.write_text(json.dumps(m))
            out=io.StringIO()
            with self.assertRaisesRegex(ValueError,"byte count differs"):
                preview(manifest,base,mapping, output=out)
            self.assertEqual(out.getvalue(),"")
            # A verified provider size+SHA receipt of the metadata part can establish its actual bytes.
            b=(base/p1).read_bytes()
            receipts.write_text(json.dumps({"syntheticPart01":{"size":len(b),"sha256":hashlib.sha256(b).hexdigest()}}))
            stats=preview(manifest,base,mapping,receipts_path=receipts,output=io.StringIO())
            self.assertEqual(stats["source_rows"],4)
            # Duplicate IDs and directory paths are rejected.
            m["files"][1]["file_id"]=m["files"][0]["file_id"]
            manifest.write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError,"Duplicate"):
                checked_manifest(manifest)
            m["files"][1]["file_id"]="syntheticPart02"
            m["files"][1]["name"]="../"+p2
            manifest.write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError,"Invalid manifest part"):
                checked_manifest(manifest)

if __name__ == "__main__":
    unittest.main()
