"""Source-bound person suggestions. Reference remains authoritative for people.

The rank orders review options. A similarity score is not identity evidence.
Original offsets index the unmodified text, even when normalization changes length.
"""
from __future__ import annotations

import os
import re
import unicodedata
from difflib import SequenceMatcher


def normalized(value: str) -> str:
    folded = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"[^\W_]+", folded))


def registry(db):
    people = {}
    for row in db.query("""
        SELECT id, name, canonical_name, short_name, ref_rev FROM person
        WHERE review_status='approved' AND requires_human_review=false
          AND retired=false AND merged_into=NONE AND ref_rev!=NONE
    """).rows():
        names = {normalized(row[k]): "registered name" for k in ("name", "canonical_name", "short_name")
                 if row.get(k) and normalized(row[k])}
        people[str(row["id"].id)] = {
            "name": row.get("canonical_name") or row.get("name") or row["short_name"],
            "revision": row["ref_rev"], "names": names,
        }
    # Scoped or time-limited identifiers require independent applicability review.
    for row in db.query("""
        SELECT out AS person, in.normalized_value AS spelling FROM identifies
        WHERE state='confirmed' AND source_status='confirmed' AND in.kind='name'
          AND valid_from=NONE AND valid_to=NONE AND in.account_scope IN [NONE, NULL, '']
    """).rows():
        target = people.get(str(row["person"].id))
        if target and row.get("spelling"):
            target["names"].setdefault(normalized(row["spelling"]), "confirmed alias")
    return people


def suggestions(text, people):
    name = normalized(text)
    if not name:
        return []
    cutoff = float(os.getenv("CHAT_PERSON_SIMILARITY", "0.82"))
    minimum = int(os.getenv("CHAT_PERSON_MIN_CHARS", "5"))
    if not 0 < cutoff <= 1 or minimum < 1:
        raise ValueError("Invalid person matching settings")
    options = []
    for uid, person in people.items():
        best = None
        for spelling, reason in person["names"].items():
            if name == spelling:
                score = 1.0
            elif min(len(name), len(spelling)) >= minimum:
                score = SequenceMatcher(None, name, spelling, autojunk=False).ratio()
                if score < cutoff:
                    continue
                reason = "similar spelling"
            else:
                continue
            if best is None or score > best["score"]:
                best = dict(person_id=uid, name=person["name"], revision=person["revision"],
                            basis=reason, score=score, matched=spelling)
        if best:
            options.append(best)
    return sorted(options, key=lambda x: (-x["score"], x["person_id"]))


def exclamations():
    """Owner vocabulary is deployment configuration, not shared training data."""
    return sorted({normalized(x) for x in os.getenv("CHAT_EXCLAMATIONS", "").split(",") if normalized(x)})


def context(text, start, end):
    radius = max(0, int(os.getenv("CHAT_MENTION_CONTEXT_WORDS", "5")))
    before = list(re.finditer(r"\S+", text[:start]))
    after = list(re.finditer(r"\S+", text[end:]))
    left = before[-radius].start() if radius and len(before) >= radius else (0 if radius else start)
    right = end + after[radius-1].end() if radius and len(after) >= radius else (len(text) if radius else end)
    return {"before": text[left:start], "after": text[end:right]}


def resolve_mentions(text, base, mentions, people):
    """Return each occurrence independently. Never infer a person from a free-text role."""
    items = {}
    for m in mentions:
        if m.get("label") not in ("PERSON", "PER", "EXCLAMATION") and not m.get("person_ids"):
            continue
        left, right = m["start"], m["end"]
        if left >= base and left < right <= base + len(text) and text[left-base:right-base] == m["text"]:
            items[left, right] = m["text"]
    # Match registered names even if the upstream tagger omitted them. Additional
    # alias lookup is limited to tagged mentions to avoid treating pronouns as names.
    names = {name for p in people.values() for name, basis in p["names"].items()
             if basis == "registered name"}
    tokens = list(re.finditer(r"[^\W_]+", text))
    width = max((len(n.split()) for n in names), default=0)
    for i, token in enumerate(tokens):
        for last in reversed(tokens[i:i+width]):
            value = text[token.start():last.end()]
            if normalized(value) in names:
                items[token.start()+base, last.end()+base] = value
                break
    result = []
    for (a,b), value in sorted(items.items()):
        excluded = normalized(value) in exclamations()
        result.append(dict(start=a, end=b, text=value, normalized=normalized(value),
                           **context(text, a-base, b-base), exclamation=excluded,
                           options=[] if excluded else suggestions(value, people)))
    return result
