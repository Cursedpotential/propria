"""Verify the private association inspector against real persisted native results and retained failure fixtures."""

import copy
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from server.analysis import native_semantica_result as inspector
from server.analysis import retained_result_io as storage
from server.analysis.semantica_worker import SemanticaPatternWorker
from tests.test_native_semantica import native_result as native_result, execute


def test_exact_inspection_does_not_extract(native_result, monkeypatch):
    """Inspect actual bytes and source pins with extraction disabled; only typed metadata escapes."""
    receipt, bundle = execute(native_result)
    authority, masters, root = native_result

    def forbidden(*args, **kwargs):
        """Reject unexpected extraction in this read-only test path."""
        raise AssertionError("inspection invoked extraction")

    monkeypatch.setattr(SemanticaPatternWorker, "extract", forbidden)
    result = inspector.inspect(authority, receipt, masters, root, root / "results")
    assert result["receipt"] == receipt
    assert result["tool_revision"] == bundle["producer"]["application_revision"]
    assert result["config_sha256"] == bundle["config_sha256"]
    assert "Alice" not in json.dumps(result) and "observation" not in json.dumps(result)
    assert inspector.inspect(authority, receipt, masters, root, root / "results") == result


@pytest.mark.parametrize(
    "change",
    [
        "digest",
        "length",
        "version",
        "profile",
        "pointer",
        "ref",
        "missing",
        "tamper",
        "producer",
        "config",
        "extractor",
        "request",
        "member",
        "original",
        "scope",
    ],
)
def test_inspector_refuses_changed_authority_or_bytes(native_result, change):
    """Exercise actual exact opener and native validator; original fixture bytes are retained before corruption."""
    receipt, bundle = execute(native_result)
    authority, masters, root = native_result
    receipt, authority = copy.deepcopy(receipt), copy.deepcopy(authority)
    path = Path(urlsplit(receipt["result_ref"]).path)
    if change == "digest":
        receipt["sha256"] = "f" * 64
    elif change == "length":
        receipt["bytes"] += 1
    elif change == "version":
        receipt["result_version"] = "f" * 64
    elif change == "profile":
        receipt["profile"] = "retained-window/v2"
    elif change == "pointer":
        receipt["support"]["pointer"] = "/entities"
    elif change == "ref":
        receipt["result_ref"] = (root / "outside.json").as_uri()
    elif change in {"missing", "tamper", "producer", "config", "extractor"}:
        path.rename(path.with_suffix(".retained-original"))
        if change == "tamper":
            path.write_bytes(b"corrupt")
        elif change != "missing":
            if change == "producer":
                bundle["producer"]["application_revision"] = "f" * 64
            elif change == "config":
                bundle["config_sha256"] = "f" * 64
            else:
                bundle["extractor_version"] = "invented-version"
            bundle["bundle_fingerprint"] = storage._key({k: v for k, v in bundle.items() if k != "bundle_fingerprint"})
            raw = storage._json(bundle)
            path.write_bytes(raw)
            receipt.update(
                sha256=hashlib.sha256(raw).hexdigest(), result_version=hashlib.sha256(raw).hexdigest(), bytes=len(raw)
            )
    elif change == "request":
        authority["selection"]["collection_revision"] = "2"
    elif change == "member":
        authority["units"] = authority["units"][:1]
        authority["selection"]["selections"] = authority["selection"]["selections"][:1]
    elif change == "original":
        authority["units"][0]["observation"]["originals"][1]["original_sha256"] = "f" * 64
    else:
        authority["selection"]["scope"]["actor_subject_uid"] = "other-actor"
    with pytest.raises(Exception):
        inspector.inspect(authority, receipt, masters, root, root / "results")
