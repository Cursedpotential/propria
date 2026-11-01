"""Validate explicit retained result profiles before a graph consumer receives bytes.

Inputs: authorized raw-result digest/length and profile. Outputs: unchanged
canonical payload with separate raw and adapter digests. Effects: none. This
does not authorize actors, collections, deployment lanes or source truth.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from server.analysis.retained_result_io import ResultInvalid, _json, parse

MAX_BYTES = 4 * 1024 * 1024
FAMILIES = ("people", "places", "organizations", "events", "statements", "relationships")
VERSION = "retained-graph-profile/v1"


@dataclass(frozen=True)
class GraphPayload:
    """Carry adapter bytes separately from raw pins; inputs/outputs only, no side effects."""

    payload: bytes
    payload_sha256: str
    raw_sha256: str
    raw_bytes: int
    profile: str
    adapter: str = VERSION


def _spans(values, outcomes: dict) -> None:
    """Validate literal retained support; inputs spans/outcomes, output none/error, no effects."""
    if not isinstance(values, list) or not values:
        raise ResultInvalid("candidate has no exact source support")
    for span in values:
        if not isinstance(span, dict):
            raise ResultInvalid("invalid source support")
        unit = outcomes.get(span.get("unit_id"))
        refs = span.get("source_refs")
        start, end, length = (span.get(k) for k in ("start", "end", "text_length"))
        if (
            not unit
            or unit["status"] not in {"processed", "partial"}
            or not isinstance(span.get("master_id"), str)
            or not span["master_id"]
            or type(span.get("generation")) is not int
            or span["generation"] < 1
            or span.get("span_unit") != "unicode_codepoint"
            or span.get("content_pointer") != "/content/0/text"
            or type(start) is not int
            or type(end) is not int
            or type(length) is not int
            or not 0 <= start < end <= unit["shown_codepoints"] <= length
            or length != unit["total_codepoints"]
            or not isinstance(refs, list)
            or not refs
            or any(
                not isinstance(ref, dict)
                or not isinstance(ref.get("source_id"), str)
                or not ref["source_id"]
                or not isinstance(ref.get("locator"), str)
                for ref in refs
            )
        ):
            raise ResultInvalid("candidate source support is absent or outside observed coverage")


def adapt(raw: bytes, *, profile: str, sha256: str, byte_length: int) -> GraphPayload:
    """Adapt actual retained-window/v2 without dropping coverage or inventing families.

    Inputs: exact authorized raw bytes/profile/digest/length. Output: lossless
    canonical graph payload and separate hashes. Effects: pure validation only.
    Portable Semantica envelopes are explicitly unsupported until all families
    and support can be mapped losslessly; missing arrays are never filled in.
    """
    if (
        not isinstance(raw, bytes)
        or type(byte_length) is not int
        or not 0 < byte_length <= MAX_BYTES
        or len(raw) != byte_length
        or hashlib.sha256(raw).hexdigest() != sha256
    ):
        raise ResultInvalid("raw result digest, length or graph byte limit differs")
    if profile != "retained-window/v2":
        raise ResultInvalid("unsupported graph result profile; portable page envelopes require a lossless adapter")
    body = parse(raw)
    if (
        not isinstance(body, dict)
        or body.get("extractor_version") != profile
        or not isinstance(body.get("extractor"), str)
        or not body["extractor"]
        or body.get("classification") != "ai_context"
        or body.get("status") not in {"success", "partial", "failed", "unsupported"}
        or not isinstance(body.get("family_coverage"), dict)
        or not body["family_coverage"]
        or any(not isinstance(body.get(family), list) for family in FAMILIES)
        or not isinstance(body.get("outcomes"), list)
        or not body["outcomes"]
    ):
        raise ResultInvalid("retained result attribution, families or coverage is incomplete")
    outcomes = {}
    for unit in body["outcomes"]:
        if (
            not isinstance(unit, dict)
            or not isinstance(unit.get("unit_id"), str)
            or not unit["unit_id"]
            or unit["unit_id"] in outcomes
            or unit.get("status") not in {"processed", "partial", "unsupported", "failed"}
            or type(unit.get("shown_codepoints")) is not int
            or type(unit.get("total_codepoints")) is not int
            or not 0 <= unit["shown_codepoints"] <= unit["total_codepoints"]
        ):
            raise ResultInvalid("invalid per-unit extraction coverage")
        outcomes[unit["unit_id"]] = unit
    if sum(len(body[f]) for f in FAMILIES) > 1000:
        raise ResultInvalid("graph candidate count exceeds consumer bound")
    for family in FAMILIES:
        for candidate in body[family]:
            if not isinstance(candidate, dict):
                raise ResultInvalid("candidate profile is not a typed supported object")
            if family in {"people", "places", "organizations"}:
                mentions = candidate.get("mentions")
                if not isinstance(mentions, list) or not mentions:
                    raise ResultInvalid("entity has no source mentions")
                for mention in mentions:
                    if not isinstance(mention, dict):
                        raise ResultInvalid("invalid retained mention")
                    _spans(mention.get("source_spans"), outcomes)
                    if any(s["unit_id"] != mention.get("record_id") for s in mention["source_spans"]):
                        raise ResultInvalid("mention record differs from source support")
            else:
                _spans(candidate.get("source_spans"), outcomes)
                if family == "relationships":
                    for role in ("subject", "object"):
                        endpoint = candidate.get(role)
                        if not isinstance(endpoint, dict):
                            raise ResultInvalid("relationship endpoint has no literal support")
                        _spans(endpoint.get("source_spans"), outcomes)
    encoded = _json(body)
    if len(encoded) > MAX_BYTES:
        raise ResultInvalid("canonical adapter payload exceeds graph bound")
    return GraphPayload(encoded, hashlib.sha256(encoded).hexdigest(), sha256, byte_length, profile)
