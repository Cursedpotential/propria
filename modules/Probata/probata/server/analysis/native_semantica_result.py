"""Inspect exact native result bytes for private metadata association, without publishing or extracting.

Inputs: server-resolved native authority and exact producer receipt. Outputs: bounded
metadata only. Effects: existing source/result openers; no SQL, source mutation or graph.
"""

from contextlib import redirect_stdout
from importlib.metadata import version
from io import StringIO
import os
from pathlib import Path
import platform
import sys

from server.analysis import native_semantica as native
from server.analysis import retained_result_io as storage


def inspect(authority, receipt, master_root, original_root, result_root):
    """Verify one immutable native result against actual source authority and installed producer.

    Inputs: private Go authority/receipt and deployment roots. Outputs: metadata
    recovered from the same pinned bytes. Effects: bounded reads, never extraction.
    """
    request = native.validate_authorized(authority)
    if any(not root.is_absolute() for root in (master_root, original_root, result_root)):
        raise storage.ResultInvalid("native_inspection_roots")
    if not isinstance(receipt, dict) or set(receipt) != {
        "profile",
        "result_version",
        "result_ref",
        "sha256",
        "bytes",
        "request",
        "support",
        "coverage",
    }:
        raise storage.ResultInvalid("native_inspection_receipt")
    pin = {"request_id": request["request_id"], "extractor": "semantica"}
    expected = result_root / native.STAGE / (storage._key(pin) + ".json")
    if receipt["result_ref"] != expected.as_uri():
        raise storage.ResultInvalid("native_inspection_path")
    support, _, _ = native._open_units(authority, master_root, original_root)
    raw = storage.read_exact(
        receipt["result_ref"], root=result_root, sha256=receipt["sha256"], byte_length=receipt["bytes"]
    )
    bundle = storage.parse(raw)
    if not isinstance(bundle, dict):
        raise storage.ResultInvalid("native_inspection_bundle")
    storage._binding(bundle, pin, native.STAGE)
    if storage._json(bundle) != raw or native._summary(receipt["result_ref"], bundle) != receipt:
        raise storage.ResultInvalid("native_inspection_bytes")
    producer = {
        "application_revision": native.application_revision(),
        "python": platform.python_version(),
        "pydantic": version("pydantic"),
        "profile": native.PROFILE,
    }
    if (
        bundle.get("profile") != native.PROFILE
        or bundle["request"] != request
        or bundle.get("support") != support
        or bundle.get("producer") != producer
    ):
        raise storage.ResultInvalid("native_inspection_authority")
    from server.analysis.semantica_worker import SemanticaPatternWorker

    worker = SemanticaPatternWorker()
    if (
        bundle.get("extractor_version") != worker.extractor_version
        or bundle.get("config_sha256") != worker.config_sha256
    ):
        raise storage.ResultInvalid("native_inspection_producer")
    return {
        "receipt": receipt,
        "extractor_version": bundle["extractor_version"],
        "tool_revision": producer["application_revision"],
        "config_sha256": bundle["config_sha256"],
        "python": producer["python"],
        "pydantic": producer["pydantic"],
    }


def main():
    """Inspect private authority/pins; output metadata or fixed error, with bounded reads only."""
    try:
        raw = sys.stdin.buffer.read(native.MAX_INPUT + 1)
        if len(raw) > native.MAX_INPUT:
            raise storage.ResultInvalid("native_inspection_input_limit")
        value = storage.parse(raw)
        if not isinstance(value, dict) or set(value) != {"authority", "receipt"}:
            raise storage.ResultInvalid("native_inspection_input")
        with redirect_stdout(StringIO()):
            inspection = inspect(
                value["authority"],
                value["receipt"],
                Path(os.environ.get("NATIVE_REVIEW_MASTER_ROOT", "")),
                Path(os.environ.get("NATIVE_REVIEW_ORIGINAL_ROOT", "")),
                Path(os.environ.get("AI_CONTENT_ROOT", "")),
            )
        response = {"inspection": inspection}
    except Exception:
        response = {"dependency": "native_result_inspection_refused"}
    sys.stdout.buffer.write(storage._json(response))


if __name__ == "__main__":
    main()
