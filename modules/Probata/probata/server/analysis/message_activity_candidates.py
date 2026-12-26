"""Offline, source-local activity candidate extraction for bounded human messages.

This stage consumes the existing message-mentions/v1 receipt. Lexical hints
recover narrow explicit action cues missed by that model. They do not infer
occurrence, identity, motive, relationships, or resolve relative timestamps.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from server.analysis.message_mentions import extract_message_mentions, load_local_extractor, load_schema

RECIPE = "message-events-local/v1"
# Narrow grammatical cues for generic whereabouts, not a location ontology.
# Known generic nouns can be recovered even when the model misses a place.
PLACE_WORDS = r"(?:park|shop|store|work|school|home|office|hospital|café|cafe|restaurant|house|gym|library|here|there)"
LOCATION_HINT = re.compile(
    r"(?P<cue>\b(?:go|going|went|head(?:ed|ing)?|on\s+(?:my|our|your|his|her|their)\s+way)\s+"
    r"(?:to\s+)?|\b(?:am|is|are|was|were)(?:n['’]t|\s+not)?\s+(?:(?:I|we|you|he|she|they)\s+)?"
    r"(?:at|in)\s+|\b(?:I['’]m|we['’]re|you['’]re|they['’]re|he['’]s|she['’]s)\s+(?:at|in)\s+)"
    r"(?:the\s+|a\s+|an\s+)?(?P<place>" + PLACE_WORDS + r")\b",
    re.IGNORECASE,
)
ACTION_HINT = re.compile(
    r"\b(?:pick(?:ed|ing)?\s+[^.!?;,]{1,55}?\s+up|pickup|"
    r"(?:go|going|went)\s+to\s+work|(?:am|is|are|was|were)\s+at\s+work|"
    r"(?:got|get|getting)\s+out|(?:left|leave|leaving|arriv(?:e|ed|ing)|"
    r"stop(?:ped|ping)?|meet(?:ing)?|met|call(?:ed|ing)?|"
    r"drive|driving|drove|work(?:ed|ing)|clos(?:e|ed|ing)|"
    r"cancel(?:led|ed|ling|ing)?|reschedul(?:e|ed|ing)|"
    r"stayed|staying|stay|visit(?:ed|ing)?|drop(?:ped|ping)?\s+off))\b",
    re.IGNORECASE,
)
TIME_HINT = re.compile(
    r"\b(?:(?:at\s+)?\d{1,2}:\d{2}(?:\s*[AP]M)?|"
    r"at\s+\d{1,2}(?:\s*[AP]M)?|today|tomorrow|yesterday|tonight|"
    r"this\s+(?:morning|afternoon|evening)|next\s+(?:week|month))\b",
    re.IGNORECASE,
)
SENTENCE = re.compile(r"[^.!?;]+(?:[.!?;]+|$)")
CONNECTOR = re.compile(r"\b(?:and|then|but|so)\b", re.IGNORECASE)
SUBJECT = re.compile(r"^\s*(I|we|you|he|she|they)\b", re.IGNORECASE)


def _span(body: str, start: int, end: int) -> dict[str, Any]:
    return {"exact_text": body[start:end], "cp_start": start, "cp_end": end}


def _overlaps(left: dict, right: dict) -> bool:
    return left["cp_start"] < right["cp_end"] and right["cp_start"] < left["cp_end"]


def _verify(row: dict, receipt: dict, schema: dict) -> str:
    Draft202012Validator(schema).validate(receipt)
    body = row.get("body")
    if not isinstance(body, str):
        raise ValueError("Expected original message body")
    for field, value in {
        "message_id": row.get("id"),
        "body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "source": row.get("source"),
        "thread": row.get("thread"),
        "said_at": row.get("date"),
        "direction": row.get("direction"),
        "sender_id": row.get("sender_id"),
        "platform": row.get("platform"),
        "device_line": row.get("device_line"),
        "recipient_ids": row.get("recipient_ids") or [],
    }.items():
        if receipt[field] != value:
            raise ValueError(f"Source receipt mismatch: {field}")
    for mention in receipt["mentions"]:
        start, end = mention["cp_start"], mention["cp_end"]
        if not 0 <= start < end <= len(body) or body[start:end] != mention["exact_text"]:
            raise ValueError("Ungrounded mention receipt")
    return body


def _hints(body: str, mentions: list[dict], role: str, pattern: re.Pattern) -> list[dict]:
    # Prefer the full explicit whereabouts cue to the shorter lexical action.
    hints = (
        [{**_span(body, h.start(), h.end()), "basis": "lexical_hint"} for h in LOCATION_HINT.finditer(body)]
        if role == "activity_trigger"
        else []
    )
    for h in pattern.finditer(body):
        candidate = {**_span(body, h.start(), h.end()), "basis": "lexical_hint"}
        if not any(_overlaps(candidate, prior) for prior in hints):
            hints.append(candidate)
    candidates = []
    for m in mentions:
        if m["role"] != role:
            continue
        candidate = {**_span(body, m["cp_start"], m["cp_end"]), "basis": "local_model"}
        if role == "activity_trigger" and sum(_overlaps(candidate, h) for h in hints) > 1:
            # Keep the original model mention in the receipt, but use the
            # separate grounded hints rather than a merged action candidate.
            continue
        if candidate not in candidates:
            candidates.append(candidate)
    for hint in hints:
        if not any(_overlaps(hint, m) for m in candidates):
            candidates.append(hint)
    return sorted(candidates, key=lambda item: (item["cp_start"], item["cp_end"]))


def _status(context: str, action: str, question: bool) -> tuple[str, str]:
    """Classify only explicit cues; the default is uncertainty, not occurrence."""
    ctx = context.lower().replace("’", "'")
    act = action.lower().replace("’", "'")
    if question:
        return "question", "question punctuation"
    if re.search(r"\b(?:if|unless)\b", ctx):
        return "conditional", "explicit condition"
    if re.search(r"\bplease\b", ctx):
        return "requested", "explicit request"
    negation = r"\b(?:not|never|no longer)\b|n't\b"
    prefix = ctx[: ctx.find(act)] if act in ctx else ""
    if re.search(negation, ctx):
        if re.search(negation, act) or re.search(r"(?:not|never|n't|no longer)\s*$", prefix):
            return "denied", "direct negative action cue; review scope"
        return "unclear", "negation scope not resolved"
    if re.search(r"\b(?:maybe|might|could|perhaps)\b", ctx):
        return "proposed", "explicit possibility"
    if re.search(
        r"\b(?:will|plan\s+to|going\s+to|have\s+to|got\s+to|need\s+to)\b|\b(?:i|we|you|he|she|they)'ll\b", ctx
    ):
        return "planned", "explicit future or obligation"
    if re.search(r"\brescheduled\b", act):
        return "rescheduled", "explicit past reschedule cue"
    if re.search(r"\bcancell?ed\b", act):
        return "cancelled", "explicit past cancellation cue"
    if re.search(r"\b(?:scheduled|appointment|shift)\b", ctx):
        return "scheduled", "explicit schedule cue"
    if re.search(
        r"\b(?:left|went|got out|arrived|stopped|picked|met|drove|worked|called|stayed|closed|visited|dropped)\b|\b(?:was|were)\s+(?:at|in)\b",
        act,
    ):
        return "reported", "explicit past-tense action cue"
    if re.search(r"\b(?:am|is|are|i'm|we're|you're|they're|he's|she's)\b", ctx) and re.search(
        r"\b(?:working|going|leaving|driving|staying|heading|at|in)\b|\bon\s+\w+\s+way\b", act
    ):
        return "ongoing", "explicit present-progress cue"
    return "unclear", "no reliable status cue"


def _roles(body: str, mentions: list[dict], times: list[dict], start: int, end: int, action: dict) -> list[dict]:
    roles = []
    subject = SUBJECT.match(body[start:end])
    if subject and start + subject.end() <= action["cp_start"]:
        between = body[start + subject.end() : action["cp_start"]].lower().replace("’", "'")
        if re.fullmatch(
            r"(?:\s|(?:'ll|'m|'re|am|is|are|was|were|will|have|had|to|did|can|could|might|just|now)\b)*", between
        ):
            roles.append({"role": "actor", **_span(body, start + subject.start(1), start + subject.end(1))})
    if (
        subject
        and start + subject.start(1) == action["cp_start"]
        and re.match(r"(?i)^(?:I|we|you|they|he|she)['’](?:m|re|s)\b", action["exact_text"])
    ):
        roles.append({"role": "actor", **_span(body, start + subject.start(1), start + subject.end(1))})
    for mention in mentions:
        a, b = mention["cp_start"], mention["cp_end"]
        kind = mention["role"]
        if not start <= a < b <= end or kind in {"activity_trigger", "time"}:
            continue
        prefix = body[start:a]
        role = kind
        cue = re.search(r"\b(from|to|at|in|with)\s+(?:the\s+)?$", prefix, re.IGNORECASE)
        if cue:
            word = cue.group(1).lower()
            if kind == "place" and word in {"from", "to", "at", "in"}:
                role = {"from": "origin", "to": "destination", "at": "location", "in": "location"}[word]
            elif kind == "person" and word == "with":
                role = "companion"
        roles.append({"role": role, **_span(body, a, b)})
    for hit in LOCATION_HINT.finditer(body, start, end):
        a, b = hit.span("place")
        if any(
            r["role"] in {"place", "origin", "location", "destination"} and _overlaps(r, _span(body, a, b))
            for r in roles
        ):
            continue
        cue = hit.group("cue").lower()
        role = "location" if re.search(r"\b(?:at|in)\s*$", cue) else "destination"
        roles.append({"role": role, **_span(body, a, b)})
    for time in times:
        a, b = time["cp_start"], time["cp_end"]
        if start <= a < b <= end:
            roles.append({"role": "time", **_span(body, a, b)})
    return sorted(roles, key=lambda item: (item["cp_start"], item["cp_end"], item["role"]))


def extract_activity_candidates(row: dict, receipt: dict, schema: dict) -> list[dict]:
    """Return distinct provisional action occurrences with literal source spans."""
    body = _verify(row, receipt, schema)
    mentions = receipt["mentions"]
    actions = _hints(body, mentions, "activity_trigger", ACTION_HINT)
    times = _hints(body, mentions, "time", TIME_HINT)
    candidates = []
    for sentence in SENTENCE.finditer(body):
        sentence_actions = [action for action in actions if sentence.start() <= action["cp_start"] < sentence.end()]
        for i, action in enumerate(sentence_actions):
            # The model can span punctuation. Do not manufacture a cross-
            # sentence context or discard an action just for its boundary.
            low = sentence.start()
            high = max(sentence.end(), action["cp_end"])
            if i:
                prior = sentence_actions[i - 1]
                low = prior["cp_end"]
                links = list(CONNECTOR.finditer(body[low : action["cp_start"]]))
                if links:
                    low += links[-1].end()
            if i + 1 < len(sentence_actions):
                following = sentence_actions[i + 1]
                high = following["cp_start"]
                links = list(CONNECTOR.finditer(body[action["cp_end"] : high]))
                if links:
                    high = action["cp_end"] + links[0].start()
            low = min(low, action["cp_start"])
            high = max(high, action["cp_end"])
            context = body[low:high]
            status, reason = _status(context, action["exact_text"], sentence.group().endswith("?"))
            candidates.append(
                {
                    "action": action["exact_text"],
                    "status": status,
                    "status_basis": reason,
                    "anchor": {k: v for k, v in action.items() if k != "basis"},
                    "candidate_basis": action["basis"],
                    "context": _span(body, low, high),
                    "roles": _roles(body, mentions, times, low, high, action),
                    "review_state": "candidate",
                    "occurrence_resolved": False,
                }
            )
    if len(candidates) != len(actions):
        raise ValueError("An activity trigger did not map to a source context")
    return candidates


def _time(value: str) -> tuple[datetime, str]:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Chronological review requires explicit statement timezone")
    fractional = re.search(r"\.(\d+)", value)
    tail = fractional.group(1)[6:] if fractional else ""
    return result, tail.ljust(3, "0")


def assemble_review(
    rows: list[dict], receipts: list[dict], schema: dict, *, failures: list[dict] | None = None
) -> dict:
    """Assemble the bounded human-only review, recording empty source results.

    Sort by statement time, never by inferred event time. An exact version pin
    and body match are mandatory for each received mention result.
    """
    failures = failures or []
    by_id = {receipt["message_id"]: receipt for receipt in receipts}
    ids = [row["id"] for row in rows]
    failed_ids = [failure["message_id"] for failure in failures]
    if len(failed_ids) != len(set(failed_ids)) or set(failed_ids) & set(ids):
        raise ValueError("Failure and success coverage cannot overlap")
    if len(by_id) != len(receipts) or len(set(ids)) != len(ids) or set(by_id) != set(ids):
        raise ValueError("Every distinct selected message must have one receipt")
    records = []
    for row in sorted(rows, key=lambda item: (_time(item["date"]), item["id"])):
        receipt = by_id[row["id"]]
        events = extract_activity_candidates(row, receipt, schema)
        records.append(
            {
                "mention_receipt": receipt,
                "events": events,
                "outcome": "candidates" if events or receipt["mentions"] else "empty",
            }
        )
    return {
        "recipe": RECIPE,
        "source_kind": "human_messaging",
        "review_state": "candidate",
        "evidence_promoted": False,
        "coverage": {
            "selected": len(rows) + len(failures),
            "processed": len(records),
            "failed": len(failures),
            "empty": sum(record["outcome"] == "empty" for record in records),
            "events": sum(len(record["events"]) for record in records),
            "mentions": sum(len(record["mention_receipt"]["mentions"]) for record in records),
        },
        "records": records,
        "failures": failures,
    }


def run_local_review(
    rows: list[dict],
    *,
    source_failures: list[dict],
    extractor: Any,
    mention_schema: dict,
    model: str,
    revision: str,
    threshold: float,
) -> dict:
    """Run each selected turn independently; retain every empty and failed attempt."""
    successes, receipts = [], []
    failures = list(source_failures)
    for row in rows:
        try:
            (receipt,) = extract_message_mentions(
                [row],
                extractor=extractor,
                schema=mention_schema,
                model=model,
                revision=revision,
                threshold=threshold,
            )
            # Validate the entire source-local assembly before retaining the row.
            extract_activity_candidates(row, receipt, mention_schema)
            _time(row["date"])
        except Exception:
            # Do not print provider/model exceptions containing source text.
            failures.append(
                {
                    "message_id": row["id"],
                    "source": row["source"],
                    "body_sha256": hashlib.sha256(row["body"].encode("utf-8")).hexdigest(),
                    "reason": "local_candidate_failed",
                }
            )
            continue
        successes.append(row)
        receipts.append(receipt)
    return assemble_review(successes, receipts, mention_schema, failures=failures)


def main() -> None:
    """Read one JSON object per stdin line: rows and their local model receipts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mention-schema", required=True, type=Path)
    parser.add_argument("--review-schema", required=True, type=Path)
    parser.add_argument("--local-model", help="Use local weights instead of supplied mention receipts")
    parser.add_argument("--revision")
    parser.add_argument("--threshold", type=float)
    args = parser.parse_args()
    if args.local_model and (
        not args.revision or args.threshold is None or not math.isfinite(args.threshold) or not 0 <= args.threshold <= 1
    ):
        parser.error("A local model requires explicit revision and threshold")
    if not args.local_model and (args.revision is not None or args.threshold is not None):
        parser.error("Model settings require --local-model")
    mention_schema = load_schema(args.mention_schema)
    review_validator = Draft202012Validator(load_schema(args.review_schema))
    extractor = load_local_extractor(args.local_model, args.revision) if args.local_model else None
    for line in sys.stdin:
        value = json.loads(line)
        if extractor is not None:
            result = run_local_review(
                value["rows"],
                source_failures=value.get("source_failures", []),
                extractor=extractor,
                mention_schema=mention_schema,
                model=args.local_model,
                revision=args.revision,
                threshold=args.threshold,
            )
        else:
            result = assemble_review(
                value["rows"], value["mention_receipts"], mention_schema, failures=value.get("source_failures", [])
            )
        review_validator.validate(result)
        print(json.dumps(result, ensure_ascii=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
