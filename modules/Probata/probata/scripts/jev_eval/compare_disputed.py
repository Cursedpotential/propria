"""Side-by-side view of the six disputed stretches across Phase 1 runs (one line per model, run and stretch).

Byline: Claude Code · Opus 5.5 · 2026-10-26. Owner 10-26: rerun the six stretches every model read against his call with
the whole day as context, on Opus and the top decision models.

Inputs: argv[1:] = label=folder pairs (each folder holds a phase1 summary.json), e.g. "pm10=raw/phase1_reviewed_X".
Output: stdout table: stretch, model, run label, s_tension, s_tone, s_tension_level, who_escalates, m_hostile, plus the
owner's call for each stretch. Side effects: none. Calls no model.
"""

import json
import pathlib
import sys

OWNER = {"c2024-b0084": "tense", "c2024-b0085": "tense", "c2024-b0140": "tense", "c2024-b0179": "tense",
         "c2024-b0181": "tense", "c2024-b0211": "a conflict, but not by me (who_escalates=katrina)"}
MODELS = ["cloudflare/clef", "inception/mercury-decide", "liquid/d1-ultra", "respan/span-02", "claude-opus-5-5"]

runs = []
for arg in sys.argv[1:]:
    label, folder = arg.split("=", 1)
    rows = json.loads((pathlib.Path(folder) / "summary.json").read_text(encoding="utf-8"))
    runs.append((label, {(r["model"], r["case"]): r for r in rows}))


def fmt(v: object) -> str:
    """Two decimals for numbers, the label otherwise, '-' when absent."""
    return f"{v:.2f}" if isinstance(v, float) else ("-" if v is None else str(v))


for case, call in OWNER.items():
    print(f"\n=== {case}  owner: {call}")
    print("model\trun\ttension\ttone\tlevel\twho_escalates\tm_hostile")
    for model in MODELS:
        for label, rows in runs:
            r = rows.get((model, case))
            if not r:
                continue
            v = r.get("values") or {}
            print("\t".join([model.split("/")[-1], label, fmt(v.get("s_tension")), fmt(v.get("s_tone")),
                             fmt(v.get("s_tension_level")), fmt(v.get("who_escalates")), fmt(v.get("m_hostile"))]))
