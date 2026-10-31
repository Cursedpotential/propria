"""Verify the AI-specific bridge using the retained extractor and synthetic PDF bytes."""

import json
import unittest
from pathlib import Path
from uuid import uuid4

from server.analysis.portable_master.compose import compose
from server.analysis.portable_master.crossformat import consolidate
from server.analysis.portable_master.files import publish
from server.analysis.portable_master.native import decode, verify_export
from server.analysis.portable_master.print_bridge import from_extraction
from server.analysis.portable_master.reopen import MasterInvalid, reopen
from server.tools.extractors.extract_text import parse

ROOT = Path(__file__).resolve().parents[1] / ".local/u03-print-bridge" / uuid4().hex
A = "Please preserve every source contribution in the timeline."
B = "The retained timeline includes exact source citations."
C = "This additional correction appears only in the printed copy."
SOURCE = {"id": "source:pdf-extraction-v1", "platform": "chatgpt", "native_ids": {"account": "account"}}
ARGS = {
    "tool_id": "documents.extract-text",
    "tool_revision": "fixture-pinned-tool-revision",
    "original_ref": {"source_version_id": "source:pdf-v1", "locator": "fixture.pdf"},
    "result_ref": {"source_version_id": "source:extraction-v1", "locator": "result.json"},
}


def pdf_bytes():
    """Construct a small two-page PDF fixture; inputs: none; outputs: bytes; effects: none."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>"]
    for content_id, lines in [(4, ["User: " + A]), (6, ["Assistant: " + B, "Assistant: " + C])]:
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 7 0 R >> >> /Contents {content_id} 0 R >>".encode()
        )
        stream = ("BT /F1 10 Tf 40 750 Td " + " 0 -20 Td ".join("(" + text + ") Tj" for text in lines) + " ET").encode()
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    result, offsets = b"%PDF-1.4\n", [0]
    for index, value in enumerate(objects, 1):
        offsets.append(len(result))
        result += f"{index} 0 obj\n".encode() + value + b"\nendobj\n"
    start = len(result)
    result += f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    result += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])
    return result + f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()


class PrintBridgeTests(unittest.TestCase):
    def test_real_native_pdf_tool_to_combined_master_and_original_closure(self):
        root = ROOT / "native-pdf"
        root.mkdir(parents=True)
        original = pdf_bytes()
        path = root / "fixture.pdf"
        path.write_bytes(original)
        result = parse({"path": str(path), "native_only": True})
        self.assertEqual(result["stats"]["method"], "pypdf")
        self.assertEqual(len(result["pages"]), 2)
        export, raw = from_extraction(SOURCE, result, **ARGS)
        self.assertEqual(export.source["extensions"]["propria.extraction"]["representation"], "pdf_text")
        base_raw = json.dumps(
            {
                "id": "chat",
                "mapping": {
                    "a": {"parent": None, "message": {"author": {"role": "user"}, "content": {"parts": [A]}}},
                    "b": {"parent": "a", "message": {"author": {"role": "assistant"}, "content": {"parts": [B]}}},
                },
            }
        ).encode()
        base = compose(
            decode(
                {
                    "id": "source:native",
                    "platform": "chatgpt",
                    "format": "chatgpt-official-json",
                    "native_ids": {"account": "account"},
                },
                base_raw,
            ),
            created_at="2026-10-21T18:00:00Z",
        )
        attachments = [
            {
                "source_ref": {"source_id": SOURCE["id"], "locator": "original.pdf"},
                "node_locator": "/@metadata",
                "name": "fixture.pdf",
                "media_type": "application/pdf",
                "data": original,
            }
        ]
        combined, _, separate = consolidate(base, [export], created_at="2026-10-21T18:01:00Z", attachments=attachments)
        self.assertFalse(separate)
        saved = publish(combined, root / "master")
        master = reopen(Path(saved["package_path"]), saved["manifest_digest"])
        self.assertTrue(verify_export(master, SOURCE["id"], raw, "print-role-pages")["passed"])
        self.assertEqual(list(master.asset_bytes.values()), [original])
        texts = [
            block["text"] for unit in master.records["units"] for block in unit["content"] if block["type"] == "text"
        ]
        self.assertEqual(texts.count(A), 1)
        self.assertEqual(texts.count(B), 1)
        self.assertEqual(texts.count(C), 1)

    def test_ocr_and_partial_page_metadata_survive_without_automatic_alignment(self):
        result = {
            "text": A,
            "pages": [A, ""],
            "stats": {"method": "tesseract", "ocr_used": True, "page_count": 2, "low_confidence": True},
            "warnings": ["page 2 unreadable"],
        }
        export, raw = from_extraction(SOURCE, result, **ARGS)
        self.assertEqual(export.source["extensions"]["propria.extraction"]["representation"], "ocr_text")
        self.assertIn(b"page 2 unreadable", raw)
        self.assertEqual(json.loads(raw)["pages"][1]["text"], "")

    def test_flattened_docling_output_is_not_claimed_as_page_exact(self):
        self.assertRaises(
            MasterInvalid, from_extraction, SOURCE, {}, **{**ARGS, "tool_id": "documents.extract-docling"}
        )

    def test_disagreeing_aggregate_or_page_count_requires_retained_result_review(self):
        result = {
            "text": "unrepresented extra text",
            "pages": [A],
            "stats": {"method": "pypdf", "ocr_used": False, "page_count": 1},
        }
        self.assertRaises(MasterInvalid, from_extraction, SOURCE, result, **ARGS)
        result.update(text=A)
        result["stats"]["page_count"] = 2
        self.assertRaises(MasterInvalid, from_extraction, SOURCE, result, **ARGS)


if __name__ == "__main__":
    unittest.main()
