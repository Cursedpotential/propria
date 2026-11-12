"""Pick the stratified ~150-turn sample for the AI-chat router test from turns_all.jsonl.

Byline: Claude Code · Opus 5.5 · 2026-11-12. Decision-model test (owner approved 2026-11-11 23:31). Record:
docs/receipts/jev-eval/RUNLOG.md (2026-11-12).

Input: argv[1] = the run's router folder holding turns_all.jsonl (from aichat_turns_export.py; on the devbox).
Output: <folder>/sample.jsonl (the picked turns, text included, stays on the devbox) and <folder>/sample_ids.json
(turn IDs, the stratum that nominated each one and the per-stratum counts; no text). Side effects: those two files.
Strata are NOMINATIONS only, by title and text regexes written by Claude for this test (personal/relationship,
legal, dated event, code, created work) plus a random slice filling the sample to TARGET, so keyword-easy turns do not dominate. The labels the
models are scored against come from Opus, never from these regexes. Fixed seed; turns with identical text are kept
once; at most MAX_PER_CONV turns per conversation.
"""

import collections
import json
import pathlib
import random
import re
import sys

FOLDER = pathlib.Path(sys.argv[1])
SEED = 20261112
PER_STRATUM = 25
TARGET = 150  # the random slice fills the sample up to this size
MAX_PER_CONV = 15
MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
STRATA = {
    "personal": re.compile(
        r"\b(katrina|my ex|girlfriend|boyfriend|relationship|cheat|narciss|gaslight|toxic|"
        r"my daughter|co-?parent|she said|she told|our daughter|break ?up|jealous|abus)",
        re.IGNORECASE,
    ),
    "legal": re.compile(
        r"\b(court|custody|judge|referee|motion|hearing|attorney|lawyer|evidence|hearsay|ppo|foc|"
        r"parenting time|subpoena|affidavit|testimony|petition|statute|mcl|mcr)\b",
        re.IGNORECASE,
    ),
    "dated_event": re.compile(
        r"\b(" + MONTHS + r"\s+\d{1,2}(?:st|nd|rd|th)?|\d{1,2}/\d{1,2}/\d{2,4}|"
        r"(?:19|20)\d{2}-\d{2}-\d{2}|on (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))",
        re.IGNORECASE,
    ),
    "code": re.compile(
        r"(```|\bdef \w+\(|\bimport \w+|\bfunction\b|\bconst \w+ =|SELECT .+ FROM|traceback|"
        r"\bpython\b|\bjavascript\b|\bdocker\b|\bnpm\b|\bapi\b|\bjson\b)",
        re.IGNORECASE,
    ),
    "created_work": re.compile(
        r"(\b(draft|write|compose|rewrite)\b.{0,40}\b(letter|motion|email|declaration|"
        r"affidavit|response|message|text|statement|post)\b|^dear |\bsincerely\b|"
        r"comes now|in the .{0,40} court|declaration of)",
        re.IGNORECASE | re.MULTILINE,
    ),
}


def main() -> None:
    """Nominate turns per stratum, add a random slice, cap per conversation, and write the sample files."""
    turns = [json.loads(x) for x in (FOLDER / "turns_all.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    seen, uniq = set(), []
    for t in turns:
        if t["text_sha256"] in seen or not (t["user_text"].strip() or t["assistant_text"].strip()):
            continue
        seen.add(t["text_sha256"])
        uniq.append(t)
    rng = random.Random(SEED)
    picked: dict = {}
    per_conv: collections.Counter = collections.Counter()

    def take(t: dict, why: str) -> bool:
        """Add a turn if new and its conversation is under the cap."""
        if t["turn_id"] in picked or per_conv[t["conversation_id"]] >= MAX_PER_CONV:
            return False
        picked[t["turn_id"]] = {**t, "nominated_by": why}
        per_conv[t["conversation_id"]] += 1
        return True

    for name, rx in STRATA.items():
        pool = [
            t for t in uniq if rx.search((t.get("title") or "") + "\n" + t["user_text"] + "\n" + t["assistant_text"])
        ]
        rng.shuffle(pool)
        got = 0
        for t in pool:
            if got >= PER_STRATUM:
                break
            got += take(t, name)
    pool = list(uniq)
    rng.shuffle(pool)
    for t in pool:
        if len(picked) >= TARGET:
            break
        take(t, "random")
    sample = sorted(picked.values(), key=lambda t: (t["conversation_id"], t["turn_ordinal"]))
    with (FOLDER / "sample.jsonl").open("w", encoding="utf-8") as f:
        for t in sample:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    ids = [
        {
            "turn_id": t["turn_id"],
            "package_id": t["package_id"],
            "conversation_id": t["conversation_id"],
            "nominated_by": t["nominated_by"],
            "user_chars": len(t["user_text"]),
            "assistant_chars": len(t["assistant_text"]),
        }
        for t in sample
    ]
    counts = collections.Counter(t["nominated_by"] for t in sample)
    (FOLDER / "sample_ids.json").write_text(
        json.dumps(
            {
                "seed": SEED,
                "unique_turns": len(uniq),
                "picked": len(sample),
                "by_stratum": counts,
                "conversations": len(per_conv),
                "turns": ids,
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"unique turns {len(uniq)}, picked {len(sample)} from {len(per_conv)} conversations; {dict(counts)}")


if __name__ == "__main__":
    main()
