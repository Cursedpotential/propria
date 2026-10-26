"""Score a phase1_reviewed_sweep run against the owner's calls (and, separately, Opus's hostile picks).

Byline: Claude Code · Opus 5.5 · 2026-10-26. Pairs with scripts/jev_eval/phase1_reviewed_sweep.py and
scripts/jev_eval/owner_reference_phase1_v1.json.

Inputs: argv[1] = the run's raw folder (summary.json); argv[2] = reference JSON. Each reference case names its source
(owner, opus or wording) and lists the yes/no answers, acceptable choice labels and score bands it supports.
Outputs: stdout table, one row per model: checks agreed / checks made for owner calls, for Opus's hostile stretches,
the tone choice alone on owner calls, the reworded blocks-time check, failed calls, median latency, and every
disagreement on an owner call as case:question=value. The rows are also written to <folder>/score_<reference>.json.
Side effects: that one file. Calls no model.
"""

import collections
import json
import pathlib
import statistics
import sys

folder, ref_path = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
ref = json.loads(ref_path.read_text(encoding="utf-8"))["cases"]
rows = json.loads((folder / "summary.json").read_text(encoding="utf-8"))

agg: dict = collections.defaultdict(collections.Counter)
wrong: dict = collections.defaultdict(list)
lat: dict = collections.defaultdict(list)
for r in rows:
    model, case = r["model"], r["case"]
    if r["http_status"] != 200 or r["missing"] and not r["values"]:
        agg[model]["failed"] += 1
        continue
    lat[model].append(r["latency_ms"])
    exp = ref.get(case)
    if not exp:
        continue
    src, v = exp["source"], r["values"]
    checks = [(q, (v.get(q) >= 0.5) == bool(w) if v.get(q) is not None else None, v.get(q))
              for q, w in exp.get("noul", {}).items()]
    checks += [(q, v.get(q) in ok if v.get(q) is not None else None, v.get(q)) for q, ok in exp.get("choice", {}).items()]
    checks += [(q, lo - 1e-9 <= v[q] <= hi + 1e-9 if v.get(q) is not None else None, v.get(q))
               for q, (lo, hi) in exp.get("score", {}).items()]
    for q, ok, val in checks:
        if ok is None:  # question not asked of this model (Span-01 takes yes/no only)
            continue
        agg[model][src + "_n"] += 1
        agg[model][src + "_ok"] += ok
        if q == "s_tone" and src == "owner":
            agg[model]["tone_n"] += 1
            agg[model]["tone_ok"] += ok
        if not ok and src == "owner":
            shown = round(val, 2) if isinstance(val, float) else val
            wrong[model].append(f"{case.replace('c2024-', '')}:{q}={shown}")
        if src == "wording":
            agg[model]["t6"] = f"{round(val, 2)}{' ok' if ok else ' WRONG'}"


def frac(a: collections.Counter, key: str) -> str:
    """ok/total for one metric, or '-' when nothing was checked."""
    return f"{a[key + '_ok']}/{a[key + '_n']}" if a[key + "_n"] else "-"


out = []
print("model\towner_calls\ttone_on_owner\topus_hostile\tblocks_time_t6\tfailed\tmed_ms\twrong_on_owner_calls")
for model, a in sorted(agg.items(), key=lambda kv: -kv[1]["owner_ok"]):
    row = {"model": model, "owner_calls": frac(a, "owner"), "tone_on_owner": frac(a, "tone"),
           "opus_hostile": frac(a, "opus"), "blocks_time_t6": a.get("t6", "-"), "failed": a["failed"],
           "med_ms": statistics.median(lat[model]) if lat[model] else "-", "wrong": " ".join(wrong[model])}
    out.append(row)
    print("\t".join(str(x) for x in row.values()))
(folder / f"score_{ref_path.stem}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
