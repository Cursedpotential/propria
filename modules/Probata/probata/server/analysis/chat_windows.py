"""Source windows keep offsets in the original opened piece. Context is never a target."""
from __future__ import annotations

import json
import re
from typing import Any

from server.analysis import chat_semantic as semantic

# Surface cues route review only. A match never establishes a name, event or interpretation.
CUES = {
    "time": re.compile(r"\b(?:\d{4}|(?:last|this|next) (?:year|month|week)|today|yesterday|tomorrow|\d+ (?:days?|months?|years?|hours?))\b", re.I),
    "quantity": re.compile(r"(?:[$£€]\s*)?\b\d[\d,]*(?:\.\d+)?\b"),
    "negation": re.compile(r"\b(?:no|not|never|nothing|without|nobody|neither)\b|n['’]t\b", re.I),
    "question": re.compile(r"\?|\b(?:what|how|why|whether|when|who)\b", re.I),
    "attribution": re.compile(r"\b(?:said|told|asked|reported|wrote|replied)\b", re.I),
}
BREAKS = {
    "paragraph": re.compile(r"\n+"),
    "sentence": re.compile(r"(?<=[.!?])\s+|\n+"),
    "clause": re.compile(r"(?<=[.!?,;:])\s+|\n+|\s+(?=(?:and|but|because|although|while|yet)\b)", re.I),
}


def _groups(units, config):
    for start in range(0, len(units), config.target_size - config.overlap):
        yield units[start:start + config.target_size]
        if start + config.target_size >= len(units):
            break


def _windows(pieces, config, *, allowed_ranges=None):
    human = [(i, p) for i, p in enumerate(pieces) if p["role"] in semantic.HUMAN_ROLES and p["text"].strip()]
    if config.resolution == "turn":
        turns: list[list[dict[str, Any]]] = []
        for i, p in human:
            if not turns or pieces[turns[-1][0]["index"]]["turn_id"] != p["turn_id"]:
                turns.append([])
            piece_allowed = allowed_ranges.get(i, []) if allowed_ranges is not None else [(0, len(p["text"]))]
            for lo, hi in piece_allowed:
                if p["text"][lo:hi].strip():
                    turns[-1].append(_row(i, p, lo, hi))
        turns = [turn for turn in turns if turn]
        for group in _groups(turns, config):
            yield [row for turn in group for row in turn]
        return
    for i, p in human:
        text = p["text"]
        piece_allowed = allowed_ranges.get(i, []) if allowed_ranges is not None else [(0, len(text))]
        for sub_lo, sub_hi in piece_allowed:
            sub_text = text[sub_lo:sub_hi]
            if not sub_text.strip():
                continue
            if config.resolution == "characters":
                for rel_left in range(0, len(sub_text), config.target_size - config.overlap):
                    left = sub_lo + rel_left
                    right = min(sub_hi, left + config.target_size)
                    yield [_row(i, p, left, right)]
                    if right >= sub_hi:
                        break
            else:
                offsets, rel_left = [], 0
                for match in BREAKS[config.resolution].finditer(sub_text):
                    if sub_text[rel_left:match.start()].strip():
                        offsets.append((sub_lo + rel_left, sub_lo + match.start()))
                    rel_left = match.end()
                if sub_text[rel_left:].strip():
                    offsets.append((sub_lo + rel_left, sub_hi))
                for group in _groups(offsets, config):
                    yield [_row(i, p, group[0][0], group[-1][1])]


def _row(i, piece, left, right):
    return {"id": f"p{i}:{left}", "kind": "primary", "index": i, "role": piece["role"],
            "turn": piece.get("turn"), "start": left, "text": piece["text"][left:right]}


def context_for(opened, batch, config):
    context = []
    for row in batch:
        i, left = row["index"], row["start"]
        p = opened["pieces"][i]
        right = left + len(row["text"])
        for start, end in ((max(0, left-config.before), left), (right, right+config.after)):
            if p["text"][start:end]:
                context.append({**_row(i, p, start, end), "kind": "piece", "id": f"context{i}:{start}"})
    if config.context_chars:
        closest = semantic._context(opened, batch)[:config.neighbors]
        for row in closest:
            collection = "neighbors" if row["kind"] == "neighbor" else "pieces"
            original = opened[collection][row["index"]]["text"]
            earlier = (row.get("turn") or 0) < (batch[0].get("turn") or 0)
            start = max(0, len(original)-config.context_chars) if earlier else 0
            context.append({**row, "text": original[start:start+config.context_chars], "start": start})
    return context


def plan(opened, step, state, baseline, *, allowed_ranges=None):
    cfg = step.window
    if cfg.resolution == "selection":
        groups, limited = semantic._batches(opened["pieces"], allowed_ranges=allowed_ranges)
    else:
        groups, limited = _windows(opened["pieces"], cfg, allowed_ranges=allowed_ranges), False
    selected: list[Any] = []
    skipped = 0
    readings = baseline + state["metadata"]
    for batch in groups:
        previous, gaps, triggers = [], [], set()
        for row in batch:
            i, a = row["index"], row["start"]
            b = a + len(row["text"])
            spans = []
            for item in readings:
                j, left, right, kind = item["unit"]
                if i != j or left >= b or right <= a:
                    continue
                spans.append((max(left, a), min(right, b)))
                if left < a or right > b or BREAKS["clause"].search(opened["pieces"][i]["text"][left:right]):
                    triggers.add("composite")
                if any(c.get("status") != "agree" for c in item.get("checks", [])):
                    triggers.add("disagreement")
                previous.append({"row": row["id"], "form": item.get("form", kind),
                                 "quote": opened["pieces"][i]["text"][left:right]})
            cursor = a
            for left, right in sorted(spans) + [(b,b)]:
                if left > cursor and opened["pieces"][i]["text"][cursor:left].strip():
                    gaps.append([i,cursor,left])
                    triggers.add("uncovered")
                cursor = max(cursor, right)
            triggers.update(name for name, pattern in CUES.items() if pattern.search(row["text"]))
        if state.get("issues") or state.get("baseline_issues"):
            triggers.add("invalid")
        if step.when and not triggers.intersection(step.when):
            skipped += 1
            continue
        if len(selected) >= cfg.max_batches:
            limited = True
            break
        selected.append((batch, previous, gaps, sorted(triggers)))
    return selected, limited, skipped


def runtime(step, data, opened, index, count, schema, prior, gaps):
    primary = data.get("primary", [])
    text = "\n".join(r["text"] for r in primary)
    ctx = data.get("context", [])
    def context(before):
        return "\n".join(c["text"] for c in ctx if primary and
                         (((c.get("turn") or 0), c["start"]) <
                          ((primary[0].get("turn") or 0), primary[0]["start"])) == before)
    def pack(obj):
        return json.dumps(obj, ensure_ascii=False)
    pieces = [opened["pieces"][r["index"]] for r in primary]
    return {"pass_id": step.id, "pass_kind": step.kind, "task": step.task,
            "window_index": str(index + 1), "window_count": str(count),
            "window_resolution": step.window.resolution, "target_text": text,
            "preceding_context": context(True), "following_context": context(False),
            "statement_timestamp": pack([(p.get("time") or {}).get("said_at") for p in pieces]),
            "original_speaker": pack([p["role"] for p in pieces]),
            "conversation_branch": pack([p.get("branch_id") for p in pieces]),
            "existing_observations": pack(prior if step.include_prior else []),
            "uncovered_source_spans": pack(gaps), "output_schema": schema,
            "detected_entities": pack([r.get("mentions", []) for r in primary]),
            "detected_time_expressions": pack([x[0] for x in CUES["time"].finditer(text)]),
            "detected_quantities": pack([x[0] for x in CUES["quantity"].finditer(text)])}
