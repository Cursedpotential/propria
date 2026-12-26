"""Extract local, exact-span mention candidates without inferring events or relationships.

The narrow stdin/stdout contract lets the Go analysis worker invoke one CPU model
process repeatedly. The model's incompatible Transformers stack stays outside
the existing chunking runtime. No database writes or remote inference occur.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


def load_schema(path: Path) -> dict[str, Any]:
    """Load and validate the authoritative registry schema, including model labels."""
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def entity_labels(schema: dict[str, Any]) -> dict[str, str]:
    """Derive the GLiNER label descriptions from the versioned output schema."""
    choices = schema["properties"]["mentions"]["items"]["properties"]["role"]["oneOf"]
    return {choice["const"]: choice["description"] for choice in choices}


def extract_message_mentions(
    rows: list[dict],
    *,
    extractor: Any,
    schema: dict,
    model: str,
    revision: str,
    threshold: float,
) -> list[dict]:
    """Return one independent candidate result per distinct version-pinned message.

    Exact Unicode code-point offsets are checked against the source. A mention
    is not a factual assertion, event, identity match, or behavioral finding.
    Empty results are valid; malformed results fail rather than disappearing.
    """
    if not model or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("A model ID and immutable checkpoint revision are required")
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("Threshold must be between zero and one")
    labels = entity_labels(schema)
    validator = Draft202012Validator(schema)
    seen = set()
    output = []
    for row in rows:
        body = row.get("body")
        if not isinstance(body, str):
            raise ValueError("Expected original message body text")
        receipt = {
            "recipe": schema["properties"]["recipe"]["const"],
            "model": model,
            "revision": revision,
            "threshold": threshold,
            "message_id": row.get("id"),
            "source": row.get("source"),
            "body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            "platform": row.get("platform"),
            "device_line": row.get("device_line"),
            "recipient_ids": row.get("recipient_ids") or [],
            "thread": row.get("thread"),
            "said_at": row.get("date"),
            "direction": row.get("direction"),
            "sender_id": row.get("sender_id"),
            "mentions": [],
            "review_state": "candidate",
        }
        if not validator.is_valid(receipt):
            raise ValueError("Expected version-pinned message metadata")
        if receipt["message_id"] in seen:
            raise ValueError("Duplicate message selector")
        seen.add(receipt["message_id"])
        if body.strip():
            raw = extractor.extract_entities_long(
                body,
                labels,
                threshold=threshold,
                include_confidence=True,
                include_spans=True,
            )
            entities = raw.get("entities") if isinstance(raw, dict) else None
            if not isinstance(entities, dict) or set(entities) != set(labels):
                raise ValueError("Incomplete or invalid mention labels")
            for role, values in entities.items():
                if not isinstance(values, list):
                    raise ValueError("Invalid mention list")
                for mention in values:
                    if not isinstance(mention, dict):
                        raise ValueError("Invalid mention")
                    start, end = mention.get("start"), mention.get("end")
                    exact = mention.get("text")
                    confidence = mention.get("confidence")
                    if (
                        type(start) is not int
                        or type(end) is not int
                        or not 0 <= start < end <= len(body)
                        or not isinstance(exact, str)
                        or body[start:end] != exact
                        or type(confidence) not in (float, int)
                        or not math.isfinite(confidence)
                        or not threshold <= confidence <= 1
                    ):
                        raise ValueError("Invalid or ungrounded mention span")
                    receipt["mentions"].append(
                        {
                            "role": role,
                            "exact_text": exact,
                            "cp_start": start,
                            "cp_end": end,
                            "confidence": confidence,
                        }
                    )
            receipt["mentions"].sort(key=lambda m: (m["cp_start"], m["cp_end"], m["role"]))
        if not validator.is_valid(receipt):
            raise ValueError("Invalid candidate receipt")
        output.append(receipt)
    return output


def load_local_extractor(model: str, revision: str):
    """Open preprovisioned immutable CPU weights; never fetch from the network."""
    from gliner2 import AutoExtractor
    from huggingface_hub import snapshot_download

    if not model or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("A model ID and immutable checkpoint revision are required")
    path = snapshot_download(model, revision=revision, local_files_only=True)
    return AutoExtractor.from_pretrained(path, map_location="cpu")


def main() -> None:
    """Read one message array per stdin line, emit a validated result array per line."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--threshold", type=float, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
        parser.error("An immutable 40-character model revision is required")
    schema = load_schema(args.schema)
    # Provision weights separately, before supplying any messages.
    extractor = load_local_extractor(args.model, args.revision)
    for line in sys.stdin:
        rows = json.loads(line)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("Expected JSON array of version-pinned message objects")
        records = extract_message_mentions(
            rows, extractor=extractor, schema=schema, model=args.model, revision=args.revision, threshold=args.threshold
        )
        print(json.dumps(records, ensure_ascii=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
