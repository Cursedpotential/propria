"""Contract tests for the Python Temporal worker's remaining workflow (server/temporal/workflows.py).

Byline: Claude Code · Opus 5.5 · 2026-10-31 -- the custody-gated ChatTranscriptIngest tests were removed with it.
"""

from __future__ import annotations

import pytest

pytest.importorskip("temporalio")

from server.temporal import workflows as twf  # noqa: E402


def test_p0_durability_probe_is_a_workflow_defn():
    from temporalio.workflow import _Definition

    defn = _Definition.from_class(twf.P0DurabilityProbe)
    assert defn is not None, "P0DurabilityProbe is not a @workflow.defn"
    assert defn.name == "P0DurabilityProbe"
    assert defn.run_fn is not None


def test_workflow_module_imports_nothing_from_server_beyond_temporal():
    import subprocess
    import sys

    code = "import sys; import server.temporal.workflows; print(sorted(m for m in sys.modules if m.startswith('server.core')))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "[]"
