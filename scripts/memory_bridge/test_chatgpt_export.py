import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from chatgpt_export import project


class ChatGptExportTests(unittest.TestCase):
    def setUp(self):
        self.export = [{
            "id": "original-chat-id-123", "title": "Sample",
            "current_node": "n2",
            "mapping": {
                "n0": {"parent": None, "children": ["n1"], "message": None},
                "n1": {"parent": "n0", "children": ["n2"], "message": {
                    "id": "native-msg-id",
                    "author": {"role": "user"},
                    "content": {"content_type": "text", "parts": ["Hello"]},
                    "metadata": {"attachments": [{"id": "asset-1", "name": "source.png"}]}
                }},
                "n2": {"parent": "n1", "children": [], "message": {
                    "id": "native-assistant-id",
                    "author": {"role": "assistant"},
                    "content": {"parts": ["Created draft"]},
                }}
            }
        }]

    def test_native_branch_and_attachment_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "conversations.json"
            path.write_text(json.dumps(self.export), encoding="utf-8")
            batches, stats = project(path)
            self.assertEqual(stats["conversations"], 1)
            self.assertEqual(stats["messages"], 2)
            self.assertEqual(stats["structural_only_nodes"], 1)
            self.assertEqual(batches[0][0].source, "chatgpt://original-chat-id-123/n1")
            self.assertIn("Parent: n0", batches[0][0].text)
            self.assertIn("Children: [\"n2\"]", batches[0][0].text)
            self.assertIn("source.png", batches[0][0].text)

    def test_original_zip_without_extracting(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Data-Export.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("export/conversations.json", json.dumps(self.export))
            batches, stats = project(path)
            self.assertEqual(stats["messages"], 2)
            self.assertEqual(batches[0][1].source, "chatgpt://original-chat-id-123/n2")
            self.assertEqual(len(list(Path(tmp).iterdir())), 1)

    def test_reject_missing_native_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "conversations.json"
            export = [{"title": "Incomplete", "mapping": {}}]
            path.write_text(json.dumps(export), encoding="utf-8")
            with self.assertRaises(ValueError):
                project(path)


if __name__ == "__main__":
    unittest.main()

