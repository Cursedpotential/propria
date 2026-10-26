"""Score a phase0_decisions_sweep run against a reference reading and print one row per model.

Byline: Claude Code · Opus 5.5 · 2026-10-26. Pairs with scripts/jev_eval/phase0_decisions_sweep.py.

Inputs: argv[1] = the sweep's raw folder (holds summary.json); argv[2] = reference JSON (default
<folder>/opus_reference_v1.json). The reference has `noul` (case -> question -> 0/1), `score` (case ->
[low, high] acceptable band) and `choice` (case -> acceptable labels).
Outputs: a tab-separated table on stdout (yes/no agreement on text and images, hostility level within
its band +/-0.5, main-behaviour and app choice), plus every disagreement as case.question=value, and the
same rows in <folder>/score_<reference name>.json. Side effects: that one file write.
Pick this to compare models on the same run; it does not call any model.
"""

import collections
import json
import pathlib
import sys

folder = pathlib.Path(sys.argv[1])
ref_path = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else folder / "opus_reference_v1.json"
ref = json.loads(ref_path.read_text(encoding="utf-8"))
rows = json.loads((folder / "summary.json").read_text(encoding="utf-8"))

agg: dict = collections.defaultdict(collections.Counter)
wrong: dict = collections.defaultdict(list)
for r in rows:
    if r["http_status"] != 200 or r["missing"]:
        continue
    v, case, model = r["values"], r["case"], r["model"]
    a = agg[model]
    kind = "t" if case.startswith("t") else "i"
    for q, want in ref["noul"].get(case, {}).items():
        p = v.get(q)
        if p is None:
            continue
        ok = (p >= 0.5) == bool(want)
        a[kind + "_n"] += 1
        a[kind + "_ok"] += ok
        if not ok:
            wrong[model].append(f"{case[:2]}.{q}={p}")
    band = ref["score"].get(case)
    if band and v.get("k_hostility_level") is not None:
        x = v["k_hostility_level"]
        ok = band[0] - 0.5 <= x <= band[1] + 0.5
        a["s_n"] += 1
        a["s_ok"] += ok
        if not ok:
            wrong[model].append(f"{case[:2]}.level={x}")
    labels = ref["choice"].get(case)
    qid = "k_main_behaviour" if kind == "t" else "app"
    if labels and v.get(qid) is not None:
        ok = v[qid] in labels
        a[kind + "c_n"] += 1
        a[kind + "c_ok"] += ok
        if not ok:
            wrong[model].append(f"{case[:2]}.{qid}={v[qid]}")


def frac(a: collections.Counter, key: str) -> str:
    """Render ok/total for one metric, or '-' when the model gave no answers for it."""
    return f"{a[key + '_ok']}/{a[key + '_n']}" if a[key + "_n"] else "-"


out = []
print("model\ttext_yes_no\tlevel\tmain\timage_yes_no\tapp\tdisagreements")
for model, a in sorted(agg.items(), key=lambda kv: -(kv[1]["t_ok"] + kv[1]["s_ok"] + kv[1]["tc_ok"])):
    row = [model, frac(a, "t"), frac(a, "s"), frac(a, "tc"), frac(a, "i"), frac(a, "ic"), " ".join(wrong[model])]
    out.append(dict(zip(["model", "text_yes_no", "level", "main", "image_yes_no", "app", "disagreements"], row)))
    print("\t".join(row))
(folder / f"score_{ref_path.stem}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
