import asyncio
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from bridge import Entry, MemsearchWriter, extract_engram, _load_sync_state, _save_sync_state


def example(text="original"):
    return {"conversation": {"id": "conv_test", "message_count": 1, "title": "Test"},
            "messages": [{"id": "msg_one", "role": "user",
                          "created_at": "2026-10-28T00:00:00Z", "content": text}]}


class FakeStore:
    def __init__(self):
        self.rows = {}

    def hashes_by_source(self, source):
        return {key for key, value in self.rows.items() if value == source}

    def delete_by_hashes(self, keys):
        for key in keys:
            self.rows.pop(key, None)

    def indexed_sources(self):
        return set(self.rows.values())

    def delete_by_source(self, source):
        self.rows = {k: v for k, v in self.rows.items() if v != source}


class FakeMemsearch:
    def __init__(self):
        self.store = FakeStore()
        self._embedder = types.SimpleNamespace(model_name="unit-model")
        self._max_chunk_size = 1500
        self._overlap_lines = 2

    async def _embed_and_store(self, chunks):
        from memsearch.chunker import compute_chunk_id
        for chunk in chunks:
            key = compute_chunk_id(chunk.source, chunk.start_line, chunk.end_line,
                                   chunk.content_hash, "unit-model")
            self.store.rows[key] = chunk.source
        return len(chunks)


class BridgeTests(unittest.TestCase):
    def test_exact_engram_identity_and_role(self):
        cid, entries, complete = extract_engram(example())
        self.assertTrue(complete)
        self.assertEqual(cid, "conv_test")
        self.assertEqual(entries[0].source, "engram://conv_test/msg_one")
        self.assertIn("Role: user", entries[0].text)

    def test_reject_incomplete_or_duplicate(self):
        item = example()
        item["conversation"]["message_count"] = 2
        with self.assertRaises(ValueError):
            extract_engram(item)
        _, entries, complete = extract_engram(item, allow_partial=True)
        self.assertFalse(complete)
        self.assertEqual(len(entries), 1)
        item["messages"].append(item["messages"][0])
        with self.assertRaises(ValueError):
            extract_engram(item)

    def test_explicit_source_correction_metadata(self):
        item = example()
        item["conversation"]["message_count"] = 2
        item["messages"].append({"id": "msg_two", "role": "user",
                                 "content": "corrected version", "metadata": {
                                     "supersedes_message_id": "msg_one"}})
        cid, entries, complete = extract_engram(item)
        self.assertTrue(complete)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].source, "engram://conv_test/msg_two")
        self.assertIn("msg_one", entries[0].text)

    def test_repeat_upsert_and_revision_replacement(self):
        writer = object.__new__(MemsearchWriter)
        writer.ms = FakeMemsearch()
        writer.stats = {"inserted_chunks": 0, "removed_chunks": 0, "unchanged_messages": 0}
        old = Entry("engram://conv_test/msg_one", "# Test\n\nBlue harbor is the first value.")
        revised = Entry(old.source, "# Test\n\nAmber ridge is the corrected value.")
        async def exercise():
            await writer.upsert(old)
            first = dict(writer.ms.store.rows)
            self.assertGreater(len(first), 0)
            await writer.upsert(old)
            self.assertEqual(first, writer.ms.store.rows)
            await writer.upsert(revised)
            self.assertEqual(set(first) & set(writer.ms.store.rows), set())
            self.assertGreater(writer.stats["removed_chunks"], 0)
            await writer.upsert(revised)
            self.assertEqual(writer.stats["unchanged_messages"], 2)
        asyncio.run(exercise())
        self.assertEqual(writer.reconcile("engram://conv_test/", {old.source}), 0)
        self.assertEqual(writer.reconcile("engram://conv_test/", set()), 1)

    def test_checkpoint_atomic_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "engram-state.json"
            with patch("bridge._state_path", return_value=path):
                self.assertEqual(_load_sync_state(), {})
                _save_sync_state({"conv_A": "date/2"})
                self.assertEqual(_load_sync_state(), {"conv_A": "date/2"})
                self.assertFalse(list(Path(root).glob("*.tmp")))


if __name__ == "__main__":
    unittest.main()

