"""Opt-in server integration runner: real document Activities, Chonkie/NIM, isolated publication sink.

Input: Activity name argument plus reference-only JSON on stdin. Output: actual
Activity receipt JSON. Effects: synthetic source processing and configured NIM
calls; publication uses a local test sink and never writes the shared corpus.
"""
import dataclasses
import json
import os
from pathlib import Path
import sys

overlay = os.environ.get("NARRATIVE_CODE_OVERLAY")
if overlay:
    import server.analysis
    import server.temporal
    server.analysis.__path__.insert(0, str(Path(overlay) / "analysis"))
    server.temporal.__path__.insert(0, str(Path(overlay) / "temporal"))

from server.analysis import document_context
from server.temporal import document_context_activities


class TestPublicationStore:
    """Persist expected test objects between subprocesses; never connect to Weaviate."""
    collection = "DocEvents20261001"
    vector_name = "text_nim"

    def __init__(self):
        self.path = Path(os.environ["DOCUMENT_CONTEXT_ROOT"]) / "test-publication-sink.json"
        self.objects = json.loads(self.path.read_text()) if self.path.exists() else {}

    def get(self, key):
        return self.objects.get(key)

    def add(self, obj):
        self.objects[obj["id"]] = obj
        self.path.write_text(json.dumps(self.objects), encoding="utf-8")


name = sys.argv[1]
allowed = {activity.__name__: activity for activity in document_context_activities.DOCUMENT_CONTEXT_ACTIVITIES}
if name not in allowed:
    raise ValueError("unknown document Activity")
raw = json.load(sys.stdin)
fields = {field.name for field in dataclasses.fields(document_context_activities.DocumentContextParams)}
params = document_context_activities.DocumentContextParams(**{key:value for key,value in raw.items() if key in fields})
document_context._store = TestPublicationStore
print(json.dumps(allowed[name](params)))
