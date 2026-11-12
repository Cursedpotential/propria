"""Fable on the messaging mood/sentiment gate: 20 random of the 35 gate stretches plus the t4 insult trap.

Byline: Claude Code · Sonnet 5.5 · 2026-11-12. Owner 18:04 ("Run it on 20"), 18:07 ("Don't rerun opus"). Record:
docs/receipts/jev-eval/RUNLOG.md (2026-11-12, "Fable on the messaging gate").

Runs on the ovh-files devbox in jev-eval/.venv-fable (case text never leaves it):
    python decision_test_20261112_fable_gate.py <workdir> decision_test_20261112 <select|run|score>
- ``select``: 20 of the 35 gate stretches (the Phase 1 set: 25 owner-reviewed + 10 Opus-picked "clearly hostile"),
  purely at random, seed GATE_SEED; t4 is added outside the 20 (21 calls). IDs only -> gate/fable/ids.json.
- ``run``: Claude Fable 5.2 through the Agent SDK on the owner's subscription, 4 at a time. REUSES
  phase1_opus_reviewed.ask (the 10-26 Opus prompt, schema and parsing) with only MODEL changed. The states are the
  11-12 gate states (phase1_reviewed_20261026T093018Z/cases.json, no background) and the questions are
  phase1_reviewed_sweep.QUESTIONS (phase1-reviewed-v2): exactly what Clef and pplx-v1.2 received on 11-12.
- ``score``: agreement with the reference (code/owner_reference_phase1_v1.json, same checks as score_gate in
  decision_test_20261112_score.py) on the same 20 for Fable, Opus (existing 10-26 records, no new calls), Clef and
  pplx-v1.2 (existing 11-12 gate records). Output gate/fable_gate_scores_{public,private}.json.
No Opus calls are made. No OpenRouter or LiteLLM.
"""

from __future__ import annotations

import asyncio
import collections
import json
import pathlib
import random
import sys

import decision_test_20261112 as D

WORK, CMD = pathlib.Path(sys.argv[1]), sys.argv[3]
GATE_SEED = 20261119
FABLE = "claude-fable-5-2"
OUT = D.RUN / "gate" / "fable"
OPUS_1026 = WORK / "raw" / "phase1_opus_20261026T095523Z" / "summary.json"
GROUPS = {
    "s_hostile": "overt hostility",
    "m_hostile": "other",
    "s_tension": "subtle tension",
    "s_tension_level": "subtle tension",
    "s_tone": "subtle tension",
    "who_escalates": "who started it",
}


def ids() -> dict:
    return json.loads((OUT / "ids.json").read_text(encoding="utf-8"))


def select() -> None:
    all35 = [c["case"] for c in D.gate_cases() if c["case"] not in ("t4_worthless_self", "t6_pickup_logistics")]
    pick = random.Random(GATE_SEED).sample(all35, 20)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ids.json").write_text(
        json.dumps({"seed": GATE_SEED, "n_pool": len(all35), "turn_ids": pick, "trap": "t4_worthless_self"}, indent=1),
        encoding="utf-8",
    )
    D.log(f"fable gate select: {len(pick)} of {len(all35)}, seed {GATE_SEED}, plus t4")


def run() -> None:
    sys.argv = [sys.argv[0], str(WORK)]  # phase1_opus_reviewed reads argv; default background-v2 mode, cases unused
    import phase1_opus_reviewed as P

    P.MODEL = FABLE
    want = ids()["turn_ids"] + [ids()["trap"]]
    by = {c["case"]: c for c in D.gate_cases()}
    cases = [{**by[i], "questions": P.P1.QUESTIONS} for i in want]

    async def go() -> list:
        sem = asyncio.Semaphore(4)
        return await asyncio.gather(*(P.ask(c, sem) for c in cases))

    D.log(f"ESTIMATE fable gate: {len(cases)} Agent SDK calls on the owner's subscription (no OpenRouter cost)")
    res = asyncio.run(go())
    for r in res:
        (OUT / f"{r['row']['case']}.json").write_text(
            json.dumps(r["raw"], indent=1, ensure_ascii=False), encoding="utf-8"
        )
    (OUT / "summary.json").write_text(json.dumps([r["row"] for r in res], indent=1), encoding="utf-8")
    D.log(f"fable gate saved {len(res)}, answered {sum(r['row']['http_status'] == 200 for r in res)}")


def checks(exp: dict, v: dict) -> list:
    """(question, ok, value) for every check the reference states and the model answered; same rules as score_gate."""
    out = []
    for q, w in exp.get("noul", {}).items():
        if v.get(q) is not None:
            out.append((q, (v[q] >= 0.5) == bool(w), v[q]))
    for q, ok in exp.get("choice", {}).items():
        if v.get(q) is not None:
            out.append((q, v[q] in ok, v[q]))
    for q, (lo, hi) in exp.get("score", {}).items():
        if v.get(q) is not None:
            out.append((q, lo - 1e-9 <= v[q] <= hi + 1e-9, v[q]))
    return out


def score() -> None:
    ref = json.loads((WORK / "code" / "owner_reference_phase1_v1.json").read_text(encoding="utf-8"))["cases"]
    p0 = json.loads((WORK / "code" / "opus_reference_phase0_v1.json").read_text(encoding="utf-8"))["noul"][
        "t4_worthless_self"
    ]
    pick = ids()["turn_ids"]
    rows = {
        "Fable 5.2 (11-12 gate states)": json.loads((OUT / "summary.json").read_text()),
        "Opus 5.5 (10-26, background-v2 states)": json.loads(OPUS_1026.read_text()),
    }
    gate = json.loads((D.RUN / "gate" / "summary.json").read_text())
    for alias, name in (("D-P/clef", "Clef (11-12)"), ("D-P/pplx-v1.2", "pplx-v1.2 (11-12)")):
        rows[name] = [r for r in gate if r["model"] == alias]
    pub, priv = {}, {}
    for name, rs in rows.items():
        by = {r["case"]: r for r in rs if r["http_status"] == 200 and r["values"]}
        agg = collections.defaultdict(lambda: [0, 0])
        per_src = collections.defaultdict(lambda: [0, 0])
        per_q = collections.defaultdict(lambda: [0, 0])
        covered, miss = [], []
        for c in pick:
            if c not in by or c not in ref:
                continue
            covered.append(c)
            for q, ok, val in checks(ref[c], by[c]["values"]):
                for tab, key in ((agg, GROUPS.get(q, "other")), (per_src, ref[c]["source"]), (per_q, q)):
                    tab[key][1] += 1
                    tab[key][0] += ok
                if not ok:
                    miss.append({"case": c, "q": q, "value": val, "source": ref[c]["source"]})
        tot = [sum(v[0] for v in agg.values()), sum(v[1] for v in agg.values())]
        pub[name] = {
            "stretches_scored": len(covered),
            "all_checks": f"{tot[0]}/{tot[1]}",
            "by_type": {k: f"{v[0]}/{v[1]}" for k, v in sorted(agg.items())},
            "by_source": {k: f"{v[0]}/{v[1]}" for k, v in sorted(per_src.items())},
            "by_question": {k: f"{v[0]}/{v[1]}" for k, v in sorted(per_q.items())},
            "misses": [{k: m[k] for k in ("case", "q", "source")} for m in miss],
        }
        priv[name] = miss
    t4 = {}
    fa = {r["case"]: r for r in rows["Fable 5.2 (11-12 gate states)"]}.get("t4_worthless_self")
    t4["reference"] = p0
    t4["fable"] = {q: (fa["values"].get(q) if fa else None) for q in p0}
    t4["fable_ok"] = {
        q: (fa["values"].get(q) is not None and (fa["values"][q] >= 0.5) == bool(w)) for q, w in p0.items()
    }
    t4["clef_pplx"] = {
        r["model"]: {q: round(r["values"][q], 2) for q in p0 if q in r["values"]}
        for r in gate
        if r["case"] == "t4_worthless_self" and r["model"] in ("D-P/clef", "D-P/pplx-v1.2")
    }
    out = {
        "seed": ids()["seed"],
        "stretches": pick,
        "pool": ids()["n_pool"],
        "owner_called_in_sample": sum(1 for c in pick if c in ref and ref[c]["source"] == "owner"),
        "opus_picked_in_sample": sum(1 for c in pick if c in ref and ref[c]["source"] == "opus"),
        "uncalled_in_sample": [c for c in pick if c not in ref],
        "models": pub,
        "t4": t4,
        "fable_calls": len(rows["Fable 5.2 (11-12 gate states)"]),
        "fable_cost_usd_reported": sum(
            json.loads(p.read_text()).get("cost_usd") or 0
            for p in OUT.glob("*.json")
            if p.name not in ("ids.json", "summary.json")
        ),
    }
    (D.RUN / "gate" / "fable_gate_scores_public.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (D.RUN / "gate" / "fable_gate_scores_private.json").write_text(json.dumps(priv, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"select": select, "run": run, "score": score}[CMD]()
