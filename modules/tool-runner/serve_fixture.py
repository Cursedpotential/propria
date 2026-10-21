"""Serve isolated helper acceptance fixtures; no production service or personal file is accessed.

Inputs: a CI-owned temporary directory. Outputs: the real helper ASGI interface
with a deterministic native-tool test backend. Effects: temporary fixture files
and marked test memories only. This module is not copied into the runtime image.
"""
import atexit
from pathlib import Path
import tempfile
from helper_test_fixture import make_fixture

_fixture = tempfile.TemporaryDirectory(prefix='helper-ui-')
atexit.register(_fixture.cleanup)
root = Path(_fixture.name)
(root / 'sample-note.md').write_bytes(b'copy verification fixture\n')
app, helper, state, identity, domains = make_fixture(root)
