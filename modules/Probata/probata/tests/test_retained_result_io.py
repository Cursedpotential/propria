"""Check portable result boundaries using retained synthetic files only.

Inputs: explicit retained test root. Outputs: assertions. Effects: additive test
files, never deletion; parent runs these tests on its isolated VPS workspace.
"""

from __future__ import annotations

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest

from server.analysis import retained_result_io as io


@pytest.fixture
def store(monkeypatch):
    """Create unique retained test storage; inputs env, output root, additive mkdir only."""
    value = os.environ.get("U01_RESULT_TEST_ROOT")
    if not value:
        pytest.skip("explicit U01_RESULT_TEST_ROOT retained server storage required")
    root = Path(value) / uuid4().hex
    root.mkdir(parents=True)
    monkeypatch.setenv("AI_CONTENT_ROOT", str(root))
    return root


def sample():
    """Build portable metadata without case IDs; no inputs/effects, output binding tuple."""
    pin = {"request_id": "operation:1", "extractor": "semantica"}
    request = {
        **pin,
        "operating_mode": "LIVE",
        "source": {"master_id": "master:a", "generation": 1},
        "unit_ids": ["unit:a"],
    }
    return pin, {"request": request, "bridge_version": "retained-page-v3", "page": {}, "support": {}}


def test_roundtrip_and_conflicting_source(store):
    """Verify portable immutable binding; inputs fixture, output assertions, retained writes."""
    pin, data = sample()
    path = store / "retained_extraction" / (io._key(pin) + ".json")
    ref = io._save(path, pin, "retained_extraction", data)
    assert io._read(ref, pin, "retained_extraction")["request"] == data["request"]
    assert io._save(path, pin, "retained_extraction", data) == ref
    data["request"]["source"]["generation"] = 2
    with pytest.raises(io.ResultInvalid, match="differs"):
        io._save(path, pin, "retained_extraction", data)
    assert len(list(path.parent.glob("*.pending"))) == 1


def test_exact_bytes_and_wrong_digest_length(store):
    """Verify exact derived byte pins; input fixture, output assertions, retained writes."""
    pin, data = sample()
    path = store / "retained_extraction" / (io._key(pin) + ".json")
    ref = io._save(path, pin, "retained_extraction", data)
    raw = path.read_bytes()
    args = {"root": store, "sha256": hashlib.sha256(raw).hexdigest(), "byte_length": len(raw)}
    assert io.read_exact(ref, **args) == raw
    for override in ({"sha256": "0" * 64}, {"byte_length": len(raw) - 1}, {"maximum": len(raw) - 1}):
        with pytest.raises(io.ResultInvalid):
            io.read_exact(ref, **{**args, **override})


def test_linked_ancestor_and_uri_escape(store):
    """Reject linked ancestors and foreign URIs; input fixture, output assertions, additive symlink."""
    external = store.parent / (store.name + "-outside")
    external.mkdir()
    (external / "value").write_bytes(b"value")
    link = store / "linked"
    link.symlink_to(external, target_is_directory=True)
    for ref in ((link / "value").as_uri(), (external / "value").as_uri(), (store / "missing").as_uri() + "?x=1"):
        with pytest.raises(io.ResultInvalid):
            io.read_exact(ref, root=store, sha256=hashlib.sha256(b"value").hexdigest(), byte_length=5)
    os.environ["AI_CONTENT_ROOT"] = str(link / "new")
    with pytest.raises(io.ResultInvalid):
        io._root()


def test_interrupted_publication_keeps_pending_and_retries(store, monkeypatch):
    """Recover publication interruption; input fixture, output assertions, retain both pending attempts."""
    pin, data = sample()
    path = store / "retained_extraction" / (io._key(pin) + ".json")
    original = os.link

    def interrupted(*args):
        """Simulate lost prepublication link; input paths, output error, no effects."""
        raise OSError("synthetic link interruption")

    monkeypatch.setattr(os, "link", interrupted)
    with pytest.raises(OSError):
        io._save(path, pin, "retained_extraction", data)
    assert not path.exists()
    monkeypatch.setattr(os, "link", original)
    io._save(path, pin, "retained_extraction", data)
    assert len(list(path.parent.glob("*.pending"))) == 2


def test_explicit_root_and_operation_envelope(store, monkeypatch):
    """Reject absent root and malformed operation; inputs fixture, output assertions, no writes."""
    monkeypatch.delenv("AI_CONTENT_ROOT")
    with pytest.raises(io.ResultInvalid):
        io._root()
    monkeypatch.setenv("AI_CONTENT_ROOT", str(store))
    pin, data = sample()
    path = store / "retained_extraction" / (io._key(pin) + ".json")
    data["request"]["extractor"] = "foreign"
    with pytest.raises(io.ResultInvalid):
        io._save(path, pin, "retained_extraction", data)


def test_concurrent_identical_publication_and_corruption(store):
    """Reconcile concurrent exact bytes then reject mutation; input fixture, output assertions, retained writes."""
    pin, data = sample()
    path = store / "retained_extraction" / (io._key(pin) + ".json")
    with ThreadPoolExecutor(max_workers=4) as workers:
        results = list(workers.map(lambda _: io._save(path, pin, "retained_extraction", data), range(4)))
    assert results == [path.as_uri()] * 4
    with path.open("ab") as stream:
        stream.write(b" ")
    with pytest.raises(io.ResultInvalid, match="serialization"):
        io._read(path.as_uri(), pin, "retained_extraction")
