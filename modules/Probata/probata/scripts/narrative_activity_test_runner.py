"""Opt-in server integration runner: real document Activities with Chonkie/NIM.

Input: Activity name argument plus reference-only JSON on stdin. Output: actual
Activity receipt JSON. Effects: synthetic source processing and configured NIM
calls only.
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

from server.temporal import document_context_activities


name = sys.argv[1]
allowed = {activity.__name__: activity for activity in document_context_activities.DOCUMENT_CONTEXT_ACTIVITIES}
if name not in allowed:
    raise ValueError("unknown document Activity")
raw = json.load(sys.stdin)
fields = {field.name for field in dataclasses.fields(document_context_activities.DocumentContextParams)}
params = document_context_activities.DocumentContextParams(**{key:value for key,value in raw.items() if key in fields})
print(json.dumps(allowed[name](params)))
