"""Run actual document Activities from Go-compatible JSON with synthetic provider/store ports.

Inputs: explicit VPS fixture root, one stage name and reference-only request on
stdin. Output: the real Activity receipt JSON. Effects: retained synthetic files
only; no HTTP/provider/PG calls. Use for Go JSON -> Python dataclass -> Activity
-> producer -> Go receipt interoperability, not a live Temporal acceptance claim.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path


def install(root: Path):
    """Bind deterministic recorded provider/store ports inside an isolated VPS task.

    Inputs: owned U01/U09 fixture directory. Output: producer module. Effects:
    process-local injection and synthetic file writes only. Real Activities,
    source/receipt validation, Chonkie, journals and publication code stay intact.
    """
    from server.analysis import ai_context_segments
    from server.analysis import document_context as context

    root = root.resolve()
    if (
        sys.platform == "win32"
        or not root.is_absolute()
        or root.is_symlink()
        or not any(part.startswith(("wb-u01-", "wb-u09-")) for part in root.parts)
    ):
        raise ValueError("an explicit authorized U01/U09 VPS fixture root is required")
    root.mkdir(parents=True, exist_ok=True)
    os.environ.update(
        DOCUMENT_CONTEXT_ROOT=str(root / "derived"),
        AI_CONTEXT_SOURCE_ROOT=str(root),
        CONTEXT_SEARCH_WEAVIATE_URL="https://synthetic-store.invalid",
        CONTEXT_SEARCH_DOCUMENT_COLLECTION="WbDocumentV2Fixture",
    )

    class Embedder:
        """Produce deterministic vectors while recording that no external call occurred."""

        model = "synthetic-nim-fixture-2048"
        batch_size = 2

        def embed(self, texts):
            """Record one fixture invocation and return nonzero text-derived vectors."""
            with (root / "provider-fixture-calls.jsonl").open(
                "a", encoding="utf-8"
            ) as stream:
                stream.write(
                    json.dumps(
                        {
                            "provider": "synthetic_python_fixture",
                            "external_calls": 0,
                            "input_sha256": [
                                hashlib.sha256(text.encode()).hexdigest()
                                for text in texts
                            ],
                        }
                    )
                    + "\n"
                )
            return [
                [(int(hashlib.sha256(text.encode()).hexdigest()[:4], 16) + 1) / 65536]
                * 2048
                for text in texts
            ]

    class Store:
        """Keep additive fixture objects across separate Activity subprocesses."""

        collection = "WbDocumentV2Fixture"
        vector_name = "text_nim"
        base = "https://synthetic-store.invalid"

        def get(self, object_id):
            """Read one immutable synthetic publication object by exact UUID."""
            from uuid import UUID

            if str(UUID(object_id)) != object_id:
                raise ValueError("invalid fixture object identity")
            path = root / "derived" / "fixture-store" / f"{object_id}.json"
            return (
                json.loads(path.read_bytes())
                if path.is_file() and not path.is_symlink()
                else None
            )

        def add(self, value):
            """Publish one immutable local fixture object, never a real index record."""
            self.get(value["id"])
            path = root / "derived" / "fixture-store" / f"{value['id']}.json"
            context._write_bytes(
                path, json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
            )

    context._embedder = Embedder
    context._store = Store
    ai_context_segments.default_segmenter = lambda: None
    return context


def main():
    """Decode one actual Activity dataclass request and emit its real producer receipt.

    Inputs: --root, --stage and one bounded stdin JSON object. Output: receipt
    JSON only. Effects: isolated fixture ports; heartbeat transport is a no-op
    outside Temporal. Missing v2 wrappers/schema remain a visible integration gate.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument(
        "--stage",
        required=True,
        choices=(
            "retain",
            "decode",
            "scan_tag",
            "split",
            "chunk",
            "embed",
            "publish",
            "verify",
        ),
    )
    args = parser.parse_args()
    install(args.root)
    from temporalio.converter import value_to_type
    from server.temporal import document_context_activities as activities

    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise ValueError("fixture request exceeds bound")
    value = json.loads(raw)
    if not str(value.get("source_ref", "")).startswith(
        args.root.resolve().as_uri() + "/"
    ):
        raise ValueError("fixture source must stay inside its explicit synthetic root")
    request = value_to_type(activities.DocumentContextParams, value)

    @contextmanager
    def heartbeat_transport():
        """Supply no-op heartbeat transport while retaining the actual Activity wrapper."""
        yield lambda _: None

    activities._heartbeats = heartbeat_transport
    function = getattr(activities, f"document_context_{args.stage}_activity")
    result = function(request)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
