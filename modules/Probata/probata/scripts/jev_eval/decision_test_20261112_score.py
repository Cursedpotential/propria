"""Score the 2026-11-12 decision-model test and write one scores JSON (IDs and numbers only, no case text).

Byline: Claude Code · Opus 5.5 · 2026-11-12. Pairs with decision_test_20261112.py and decision_test_20261112_clairic.py.
Record: docs/receipts/jev-eval/RUNLOG.md (2026-11-12); scorecard docs/receipts/jev-eval/decision-test-20261112.html.

Usage (devbox): python decision_test_20261112_score.py <workdir> <stamp> <out.json>
Inputs, all under <workdir>/raw/<stamp>/ unless named:
- router/models/summary.json vs router/opus/summary.json (Opus = reference); router/opus_repeat (Opus self-consistency).
- gate/summary.json vs code/owner_reference_phase1_v1.json (owner calls; Opus hostile picks) and the t4/t6 entries of
  code/opus_reference_phase0_v1.json (Opus 10-26 reading, not owner-reviewed); the 10-26 run
  raw/phase1_reviewed_20261026T093018Z/summary.json is scored the same way for the before/after comparison.
- solar/summary.json vs the owner calls, beside the 10-26 whole-day runs (…T101058Z, …T101103Z, phase1_opus_…T101109Z).
- router/clairic/summary.json vs router/clairic_opus/summary.json.
Yes/no answers count as yes at >= 0.5. Output: the JSON file named in argv[3] plus a short stdout digest.
Side effects: that one file. Calls no model.
"""

from __future__ import annotations

import collections
import json
import pathlib
import re
import statistics
import sys

WORK = pathlib.Path(sys.argv[1])
RUN = WORK / "raw" / sys.argv[2]
OUT = pathlib.Path(sys.argv[3])
CODE = WORK / "code"


def load(p: pathlib.Path) -> list:
    """Read a JSON file."""
    return json.loads(p.read_text(encoding="utf-8"))


def pct(lat: list) -> dict:
    """Median and 90th-percentile latency in ms."""
    if not lat:
        return {"median_ms": None, "p90_ms": None}
    s = sorted(lat)
    return {"median_ms": round(statistics.median(s)), "p90_ms": s[min(len(s) - 1, int(0.9 * len(s)))]}


# ---------- router ----------
def router() -> dict:
    """Per model and per question agreement with Opus, false positives/negatives, latency and cost per 1,000 turns."""
    ref = {r["case"]: r["values"] for r in load(RUN / "router" / "opus" / "summary.json") if r["http_status"] == 200}
    rows = load(RUN / "router" / "models" / "summary.json")
    qs = sorted(next(iter(ref.values())))
    by = collections.defaultdict(list)
    for r in rows:
        by[r["model"]].append(r)
    models = {}
    for m, rs in by.items():
        per_q = {q: collections.Counter() for q in qs}
        lat, cost, toks, failed = [], 0.0, [], 0
        for r in rs:
            if r["http_status"] != 200 or not r["values"]:
                failed += 1
                continue
            lat.append(r["latency_ms"])
            cost += r.get("cost_usd") or 0
            toks.append(r.get("input_tokens") or 0)
            o = ref.get(r["case"])
            if not o:
                continue
            for q in qs:
                v = r["values"].get(q)
                if v is None:
                    continue
                p, t = v >= 0.5, o[q] >= 0.5
                per_q[q]["tp" if p and t else "fp" if p else "fn" if t else "tn"] += 1
        tot = collections.Counter()
        for c in per_q.values():
            tot.update(c)
        n = sum(tot.values())
        models[m] = {
            "agree": tot["tp"] + tot["tn"],
            "n": n,
            "agree_pct": round(100 * (tot["tp"] + tot["tn"]) / n, 1) if n else None,
            "fp": tot["fp"],
            "fn": tot["fn"],
            "failed": failed,
            **pct(lat),
            "usd_per_1000": round(1000 * cost / max(1, len(lat)), 4),
            "mean_input_tokens": round(statistics.mean(toks)) if toks else None,
            "per_question": {
                q: {
                    **c,
                    "agree_pct": round(100 * (c["tp"] + c["tn"]) / max(1, sum(c.values())), 1),
                    "f1": round(2 * c["tp"] / max(1, 2 * c["tp"] + c["fp"] + c["fn"]), 3),
                }
                for q, c in per_q.items()
            },
        }
    rep = {
        r["case"]: r["values"] for r in load(RUN / "router" / "opus_repeat" / "summary.json") if r["http_status"] == 200
    }
    same = sum(1 for c, v in rep.items() for q in qs if c in ref and (v.get(q, 0) >= 0.5) == (ref[c][q] >= 0.5))
    tot_rep = sum(1 for c in rep if c in ref) * len(qs)
    positives = {q: sum(1 for v in ref.values() if v[q] >= 0.5) for q in qs}
    best = {
        q: max(models, key=lambda m: (models[m]["per_question"][q]["f1"], models[m]["per_question"][q]["agree_pct"]))
        for q in qs
    }
    sample = load(RUN / "router" / "sample_ids.json")
    return {
        "turns": len(ref),
        "questions": qs,
        "opus_positives": positives,
        "opus_self_consistency": f"{same}/{tot_rep}",
        "sample": {k: sample[k] for k in ("seed", "unique_turns", "picked", "by_stratum", "conversations")},
        "models": dict(sorted(models.items(), key=lambda kv: -(kv[1]["agree_pct"] or 0))),
        "best_f1_per_question": best,
    }


# ---------- gate (owner calls, Opus hostile, t4 trap, t6 wording) ----------
OWNER = load(CODE / "owner_reference_phase1_v1.json")["cases"]
P0REF = load(CODE / "opus_reference_phase0_v1.json")["noul"]
TRAP = {
    "t4_worthless_self": {"source": "trap", "noul": P0REF["t4_worthless_self"]},
    "t6_pickup_logistics": {"source": "wording", "noul": {"k_blocks_time": 0}},
}
REF = {**OWNER, **TRAP}


def score_gate(rows: list, alias=lambda m: m) -> dict:
    """score_phase1_reviewed's checks, plus the t4 trap; returns per-model ok/n per source and every owner-call miss."""
    agg = collections.defaultdict(collections.Counter)
    wrong = collections.defaultdict(list)
    lat = collections.defaultdict(list)
    cost = collections.Counter()
    trap_vals = collections.defaultdict(dict)
    for r in rows:
        m = alias(r["model"])
        if r["http_status"] != 200 or not r["values"]:
            agg[m]["failed"] += 1
            continue
        lat[m].append(r["latency_ms"])
        cost[m] += r.get("cost_usd") or 0
        exp = REF.get(r["case"])
        if not exp:
            continue
        v, src = r["values"], exp["source"]
        checks = [
            (q, (v.get(q) >= 0.5) == bool(w) if v.get(q) is not None else None, v.get(q))
            for q, w in exp.get("noul", {}).items()
        ]
        checks += [
            (q, v.get(q) in ok if v.get(q) is not None else None, v.get(q)) for q, ok in exp.get("choice", {}).items()
        ]
        checks += [
            (q, lo - 1e-9 <= v[q] <= hi + 1e-9 if v.get(q) is not None else None, v.get(q))
            for q, (lo, hi) in exp.get("score", {}).items()
        ]
        for q, ok, val in checks:
            if ok is None:
                continue
            agg[m][src + "_n"] += 1
            agg[m][src + "_ok"] += ok
            if not ok and q in exp.get("noul", {}):  # yes/no checks only: model yes vs reference no, and the reverse
                agg[m]["noul_fp" if val >= 0.5 else "noul_fn"] += 1
            if src == "owner" and not ok:
                wrong[m].append(
                    f"{r['case'].replace('c2024-', '')}:{q}={round(val, 2) if isinstance(val, float) else val}"
                )
            if src == "trap":
                trap_vals[m][q] = round(val, 2) if isinstance(val, float) else val
    out = {}
    for m, a in agg.items():
        out[m] = {
            k: f"{a[k + '_ok']}/{a[k + '_n']}" if a[k + "_n"] else "-" for k in ("owner", "opus", "trap", "wording")
        }
        out[m].update(
            {
                "failed": a["failed"],
                **pct(lat[m]),
                "usd_per_1000": round(1000 * cost[m] / max(1, len(lat[m])), 4),
                "owner_misses": wrong[m],
                "yes_no_false_pos": a["noul_fp"],
                "yes_no_false_neg": a["noul_fn"],
                "t4_values": trap_vals[m],
            }
        )
    return out


OLD_ALIAS = {
    "respan/span-02": "D-P/span-02",
    "cloudflare/clef": "D-P/clef",
    "liquid/d1-ultra": "D-P/d1-ultra",
    "openai/gpt-6-luna-decisions": "D-P/luna-decisions",
    "microsoft/microsoft-decision-1": "D-P/microsoft-d1",
    "~typesafe/jev-latest": "D-P/jev-1.14 (10-26 as jev-latest, served jev-1.14)",
}


def gate() -> dict:
    """Score today's gate run and the 10-26 run the same way."""
    now = score_gate(load(RUN / "gate" / "summary.json"))
    old = score_gate(
        load(WORK / "raw" / "phase1_reviewed_20261026T093018Z" / "summary.json"), lambda m: OLD_ALIAS.get(m, m)
    )
    return {
        "models": dict(sorted(now.items(), key=lambda kv: -int(kv[1]["owner"].split("/")[0]))),
        "run_20261026": old,
        "t4_reference": P0REF["t4_worthless_self"],
    }


# ---------- solar ----------
# Owner calls: tense = b0076/84/85/140/179/181; neutral = b0062/118/141/180/230/276/592.
TENSE_OR_NEUTRAL = {"c2024-b0084", "c2024-b0085", "c2024-b0140", "c2024-b0179", "c2024-b0181", "c2024-b0062", "c2024-b0118",
                    "c2024-b0141", "c2024-b0180", "c2024-b0230", "c2024-b0276", "c2024-b0592"}
KEYQ = ("s_tension", "s_hostile", "s_tone", "s_tension_level", "who_escalates", "m_hostile")


def solar() -> dict:
    """Solar Decide/Flash on the six disputed stretches (whole day, +/- background) beside the 10-26 whole-day runs."""

    def pick(rows, tag=None, alias=lambda m: m):
        out = []
        for r in rows:
            case = r["case"]
            if tag:
                case = f"{case}__{tag}"
            out.append(
                {
                    "model": alias(r["model"]),
                    "case": case,
                    "values": {q: r["values"].get(q) for q in KEYQ} if r["values"] else None,
                    "input_tokens": r.get("input_tokens")
                    or ((r.get("usage") or {}).get("input_tokens") if isinstance(r.get("usage"), dict) else None),
                    "latency_ms": r.get("latency_ms"),
                    "cost_usd": r.get("cost_usd"),
                }
            )
        return out

    now = pick(load(RUN / "solar" / "summary.json"))
    old = (
        pick(load(WORK / "raw" / "phase1_reviewed_20261026T101058Z" / "summary.json"), "whole-day")
        + pick(load(WORK / "raw" / "phase1_reviewed_20261026T101103Z" / "summary.json"), "whole-day-bg")
        + pick(load(WORK / "raw" / "phase1_opus_20261026T101109Z" / "summary.json"), "whole-day-bg")
    )
    ctl_dir = RUN / "solar_control"
    control = pick([load(f) for f in sorted(ctl_dir.glob("*.json")) if f.name != "summary.json"]) if ctl_dir.exists() else []
    rows = now + old + control
    flag = collections.defaultdict(collections.Counter)  # s_tension >= 0.5 on owner-tense vs owner-neutral stretches
    for r in now + control:
        base, tag = r["case"].split("__")
        call = OWNER.get(base, {}).get("call", "")
        if r["values"] and call in ("tense", "neutral") or (r["values"] and base in TENSE_OR_NEUTRAL):
            kind = "tense" if call == "tense" else "neutral"
            flag[f"{r['model']} ({tag})"][kind + "_n"] += 1
            flag[f"{r['model']} ({tag})"][kind + "_flagged"] += (r["values"].get("s_tension") or 0) >= 0.5
    score = collections.defaultdict(collections.Counter)
    for r in rows:
        base, tag = r["case"].split("__")
        exp = OWNER.get(base)
        if not exp or not r["values"]:
            continue
        key = f"{r['model']} ({tag})" + (" [neutral control]" if OWNER[base].get("call", "") != "tense" and base != "c2024-b0211" else "")
        v = r["values"]
        for q, w in exp.get("noul", {}).items():
            if v.get(q) is not None:
                score[key]["n"] += 1
                score[key]["ok"] += (v[q] >= 0.5) == bool(w)
        for q, ok in exp.get("choice", {}).items():
            if v.get(q) is not None:
                score[key]["n"] += 1
                score[key]["ok"] += v[q] in ok
        for q, (lo, hi) in exp.get("score", {}).items():
            if v.get(q) is not None:
                score[key]["n"] += 1
                score[key]["ok"] += lo - 1e-9 <= v[q] <= hi + 1e-9
    return {
        "rows": rows,
        "owner_call_agreement": {k: f"{c['ok']}/{c['n']}" for k, c in sorted(score.items())},
        "solar_input_tokens": [r["input_tokens"] for r in now],
        "tension_flag_rate": {k: f"tense {c['tense_flagged']}/{c['tense_n']}, neutral {c['neutral_flagged']}/{c['neutral_n']}"
                              for k, c in sorted(flag.items())},
    }


# ---------- clairic ----------
SCALARS = ("event_date", "event_time", "created_work_title", "created_work_kind", "created_work_date")
LISTS = ("people", "places", "amounts")


def norm(x) -> str:
    """Casefold and strip punctuation/whitespace for comparison."""
    return re.sub(r"[^0-9a-z.]+", " ", str(x).casefold()).strip()


def band(c) -> str:
    """Confidence band label."""
    if c is None:
        return "none"
    return "<0.5" if c < 0.5 else "0.5-0.9" if c < 0.9 else ">=0.9"


def clairic() -> dict:
    """Field-level comparison of Clairic with Opus: null agreement, p_null, exact/loose match by confidence band, lists."""
    ref = {
        r["case"]: r["fields"]
        for r in load(RUN / "router" / "clairic_opus" / "summary.json")
        if r["http_status"] == 200
    }
    rows = [r for r in load(RUN / "router" / "clairic" / "summary.json") if r["http_status"] == 200 and r["answers"]]
    fields = {}
    for f in SCALARS:
        c = collections.Counter()
        bands = collections.defaultdict(collections.Counter)
        pn_null, pn_val = [], []
        for r in rows:
            a, o = r["answers"].get(f) or {}, (ref.get(r["case"]) or {}).get(f)
            if r["case"] not in ref:
                continue
            onull, cval = o in (None, ""), a.get("value")
            cnull = cval in (None, "")
            if a.get("p_null") is not None:
                (pn_null if onull else pn_val).append(a["p_null"])
            c["n"] += 1
            c["null_agree"] += onull == cnull
            if onull and not cnull:
                c["clairic_extra"] += 1
            if cnull and not onull:
                c["clairic_missed"] += 1
            if not onull and not cnull:
                if f.endswith("date"):
                    exact = str(cval)[: len(str(o))] == str(o) or str(o)[: len(str(cval))] == str(cval)
                    loose = str(cval)[:7] == str(o)[:7]
                else:
                    exact = norm(cval) == norm(o)
                    loose = exact or norm(cval) in norm(o) or norm(o) in norm(cval)
                c["both"] += 1
                c["exact"] += exact
                c["loose"] += loose
                b = band(a.get("confidence"))
                bands[b]["n"] += 1
                bands[b]["exact"] += exact
        fields[f] = {
            **c,
            "p_null_mean_when_opus_null": round(statistics.mean(pn_null), 3) if pn_null else None,
            "p_null_mean_when_opus_has_value": round(statistics.mean(pn_val), 3) if pn_val else None,
            "p_null_ge_0_5_agrees": sum(p >= 0.5 for p in pn_null) + sum(p < 0.5 for p in pn_val),
            "p_null_n": len(pn_null) + len(pn_val),
            "exact_by_confidence": {k: dict(v) for k, v in bands.items()},
        }
    for f in LISTS:
        tp = fp = fn = exact_sets = n = 0
        for r in rows:
            if r["case"] not in ref:
                continue
            got = {norm(x) for x in (r["answers"].get(f) or {}).get("value") or [] if norm(x)}
            want = {norm(x) for x in ref[r["case"]].get(f) or [] if norm(x)}
            if f == "amounts":
                got = {str(float(x)) for x in got if re.fullmatch(r"[0-9.]+", x)}
                want = {str(float(x)) for x in want if re.fullmatch(r"[0-9.]+", x)}
            n += 1
            tp += len(got & want)
            fp += len(got - want)
            fn += len(want - got)
            exact_sets += got == want
        fields[f] = {
            "n": n,
            "precision": round(tp / max(1, tp + fp), 3),
            "recall": round(tp / max(1, tp + fn), 3),
            "exact_set": exact_sets,
            "items_tp": tp,
            "items_fp": fp,
            "items_fn": fn,
        }
    lat = [r["latency_ms"] for r in rows]
    cost = sum(r.get("cost_usd") or 0 for r in rows)
    return {
        "turns": len(rows),
        "fields": fields,
        **pct(lat),
        "usd_total": round(cost, 4),
        "usd_per_1000": round(1000 * cost / max(1, len(rows)), 4),
        "selection": load(RUN / "router" / "clairic" / "ids.json") | {"turn_ids": "omitted"},
    }


def opus_cost() -> dict:
    """API-equivalent cost Claude Code reports for the Opus calls (owner's subscription; not OpenRouter billing)."""
    out = {}
    for sub in ("router/opus", "router/opus_repeat", "router/clairic_opus"):
        rows = load(RUN / sub / "summary.json")
        out[sub] = {
            "calls": len(rows),
            "usd_equivalent": round(sum(r.get("cost_usd") or 0 for r in rows), 3),
            **pct([r["latency_ms"] for r in rows if r.get("latency_ms")]),
        }
    return out


def openrouter_cost() -> dict:
    """Billed OpenRouter cost per test (usage.cost summed from the raw rows)."""
    out = {}
    for sub in ("router/models", "gate", "solar", "solar_control"):
        recs = [load(f) for f in (RUN / sub).glob("*.json") if f.name != "summary.json"]
        out[sub] = round(sum(r.get("cost_usd") or 0 for r in recs), 4)
    out["router/clairic"] = round(
        sum(r.get("cost_usd") or 0 for r in load(RUN / "router" / "clairic" / "summary.json")), 4
    )
    out["total"] = round(sum(out.values()), 4)
    return out


if __name__ == "__main__":
    res = {
        "stamp": sys.argv[2],
        "router": router(),
        "gate": gate(),
        "solar": solar(),
        "clairic": clairic(),
        "openrouter_usd": openrouter_cost(),
        "opus_subscription": opus_cost(),
    }
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    for m, v in res["router"]["models"].items():
        print(
            "router",
            m,
            v["agree"],
            "/",
            v["n"],
            v["agree_pct"],
            "fp",
            v["fp"],
            "fn",
            v["fn"],
            v["median_ms"],
            v["usd_per_1000"],
        )
    for m, v in res["gate"]["models"].items():
        print("gate", m, v["owner"], v["opus"], v["trap"], v["wording"], v["failed"], v["median_ms"], v["t4_values"])
    print("solar", res["solar"]["owner_call_agreement"])
    print("clairic", json.dumps(res["clairic"]["fields"])[:1500])
    print("cost", res["openrouter_usd"], res["opus_subscription"])
