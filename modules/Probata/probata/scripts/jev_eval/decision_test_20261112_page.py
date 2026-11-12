"""Render the 2026-11-12 decision-model scorecard (HTML) from its scores JSON.

Byline: Claude Code · Opus 5.5 · 2026-11-12. Pairs with decision_test_20261112_score.py. Record:
docs/receipts/jev-eval/RUNLOG.md (2026-11-12).

Usage: python decision_test_20261112_page.py <scores.json> <out.html>
Input: the scores JSON (IDs and numbers only; no case text). Output: one self-contained HTML page (light and dark
themes, no scripts). The recommendation text below is Claude's reading of these numbers, labelled as such on the page.
Side effects: writes the HTML file. Calls nothing.
"""

from __future__ import annotations

import html
import json
import pathlib
import sys

S = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
OUT = pathlib.Path(sys.argv[2])
PICKS = {
    "D-P/clef",
    "D-P/clef-flash",
    "D-P/clef-omni",
    "D-P/span-02",
    "D-F/span-01-lite-free",
    "D-P/solar-decide",
    "D-P/solar-decide-flash",
    "D-P/morph-reflex",
    "D-F/parallel-decisions-fast-free",
    "D-P/pplx-v1.2",
}
UPSTREAM = {
    "D-P/clef": "cloudflare/clef",
    "D-P/clef-flash": "cloudflare/clef-flash",
    "D-P/clef-omni": "cloudflare/clef-omni",
    "D-P/span-02": "respan/span-02",
    "D-F/span-01-lite-free": "respan/span-01-lite:free",
    "D-P/solar-decide": "upstage/solar-decide",
    "D-P/solar-decide-flash": "upstage/solar-decide-flash",
    "D-P/morph-reflex": "morph/reflex",
    "D-F/parallel-decisions-fast-free": "parallel/decisions-fast:free",
    "D-P/pplx-v1.2": "perplexity/pplx-decider-v1.2",
    "D-P/jev-1.14": "typesafe/jev-1.14",
    "D-P/d1-ultra": "liquid/d1-ultra",
    "D-P/luna-decisions": "openai/gpt-6-luna-decisions",
    "D-P/microsoft-d1": "microsoft/microsoft-decision-1",
}
QLABEL = {
    "q_personal": "Personal",
    "q_legal": "Legal",
    "q_dated_event": "Dated event",
    "q_code": "Code",
    "q_created_work": "Created work",
    "q_technical": "Technical",
}


def e(x) -> str:
    """HTML-escape any value."""
    return html.escape(str(x))


def name(m: str) -> str:
    """Model cell: upstream name, alias underneath, a pick/baseline tag."""
    tag = "pick" if m in PICKS else "baseline"
    return (
        f'<span class="m">{e(UPSTREAM.get(m, m))}</span><span class="tag {tag}">{"Matt's pick" if tag == "pick" else "baseline"}'
        f'</span><span class="alias">{e(m)}</span>'
    )


def heat(v: float | None, lo: float, hi: float) -> str:
    """A cell class from 0-4 for a value in [lo, hi]."""
    if v is None:
        return "h0"
    k = max(0, min(4, int((v - lo) / max(1e-9, hi - lo) * 4.999)))
    return f"h{k}"


def frac_val(s: str) -> float | None:
    """'a/b' -> a/b."""
    try:
        a, b = s.split("/")
        return int(a) / int(b) if int(b) else None
    except ValueError:
        return None


R, G, SO, C = S["router"], S["gate"], S["solar"], S["clairic"]

router_rows = []
for m, v in R["models"].items():
    qs = "".join(
        f'<td class="num {heat(v["per_question"][q]["f1"], 0.3, 1.0)}">{v["per_question"][q]["f1"]:.2f}</td>'
        for q in R["questions"]
    )
    router_rows.append(
        f'<tr><td>{name(m)}</td><td class="num strong {heat(v["agree_pct"], 85, 94)}">{v["agree_pct"]}%</td>'
        f'<td class="num">{v["fp"]}</td><td class="num">{v["fn"]}</td>{qs}'
        f'<td class="num">{v["median_ms"]:,}</td><td class="num">${v["usd_per_1000"]:.3f}</td></tr>'
    )

old = G["run_20261026"]
gate_rows = []
for m, v in G["models"].items():
    prev = old.get(m) or next((o for k, o in old.items() if k.startswith(m + " ")), None)
    t4 = v["t4_values"].get("k_insult")
    t4cls = "bad" if t4 is not None and t4 >= 0.5 else "ok"
    gate_rows.append(
        f'<tr><td>{name(m)}</td><td class="num strong {heat(frac_val(v["owner"]), 0.45, 0.7)}">{e(v["owner"])}</td>'
        f'<td class="num">{e(prev["owner"]) if prev else "&ndash;"}</td>'
        f'<td class="num">{e(v["opus"])}</td><td class="num {t4cls}">{t4 if t4 is not None else "&ndash;"}</td>'
        f'<td class="num">{e(v["trap"])}</td><td class="num">{e(v["wording"])}</td><td class="num">{v["yes_no_false_pos"]}</td><td class="num">{v["yes_no_false_neg"]}</td><td class="num">{v["failed"]}</td>'
        f'<td class="num">{v["median_ms"]:,}</td><td class="num">${v["usd_per_1000"]:.3f}</td></tr>'
    )

solar_rows = []
for k, v in SO["owner_call_agreement"].items():
    if "[neutral control]" in k:
        continue
    ctl = SO["owner_call_agreement"].get(k + " [neutral control]", "&ndash;")
    flag = SO["tension_flag_rate"].get(k, "not run")
    solar_rows.append(
        f'<tr><td>{e(k)}</td><td class="num">{e(v)}</td><td class="num">{ctl}</td><td>{e(flag)}</td></tr>'
    )
tok = [r["input_tokens"] for r in SO["rows"] if r["model"].startswith("D-P/solar") and r["input_tokens"]]

clairic_rows = []
for f, v in C["fields"].items():
    if "precision" in v:
        clairic_rows.append(
            f'<tr><td>{e(f)}</td><td class="num">list</td><td class="num">&ndash;</td>'
            f'<td class="num">precision {v["precision"]:.2f} / recall {v["recall"]:.2f}</td>'
            f'<td class="num">{v["exact_set"]}/{v["n"]} exact sets</td><td>{v["items_tp"]} hit, {v["items_fp"]} extra, '
            f"{v['items_fn']} missed</td></tr>"
        )
    else:
        bands = (
            ", ".join(f"{b}: {x.get('exact', 0)}/{x['n']}" for b, x in sorted(v["exact_by_confidence"].items()))
            or "&ndash;"
        )
        clairic_rows.append(
            f'<tr><td>{e(f)}</td><td class="num">{v["null_agree"]}/{v["n"]}</td>'
            f'<td class="num">{v.get("p_null_mean_when_opus_null")} vs {v.get("p_null_mean_when_opus_has_value")}</td>'
            f'<td class="num">{v.get("exact", 0)}/{v.get("both", 0)} exact ({v.get("loose", 0)} loose)</td>'
            f'<td class="num">{v.get("clairic_extra", 0)} extra, {v.get("clairic_missed", 0)} missed</td><td>{bands}</td></tr>'
        )

pos = ", ".join(f"{QLABEL[q]} {n}" for q, n in R["opus_positives"].items())
strata = ", ".join(f"{k} {v}" for k, v in R["sample"]["by_stratum"].items())
cost = S["openrouter_usd"]
opus = S["opus_subscription"]
qhead = "".join(f"<th>{QLABEL[q]}</th>" for q in R["questions"])

PAGE = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Decision Model Scorecard</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* Layout: one reading column; wide tables scroll inside their own frame. Ledger-like: numbers in mono, verdicts first. */
:root {{
  --bg: #f6f7f9; --panel: #ffffff; --fg: #1b2230; --muted: #5b6577; --rule: #d9dee7; --accent: #2f5d8a;
  --ok: #1f7a4d; --bad: #b3361f;
  --h0: transparent; --h1: #eef2f7; --h2: #dbe6f1; --h3: #c3d6ea; --h4: #a6c3e0;
  --display: "Public Sans", system-ui, sans-serif; --body: "Public Sans", system-ui, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, Consolas, monospace;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --bg: #12161d; --panel: #1a1f28; --fg: #e3e7ee; --muted: #9aa4b5; --rule: #2c3442; --accent: #8db6dd;
  --ok: #5fc08f; --bad: #ef8a73; --h1: #1d2633; --h2: #22324a; --h3: #2a4363; --h4: #33557e; color-scheme: dark; }} }}
:root[data-theme="dark"] {{
  --bg: #12161d; --panel: #1a1f28; --fg: #e3e7ee; --muted: #9aa4b5; --rule: #2c3442; --accent: #8db6dd;
  --ok: #5fc08f; --bad: #ef8a73; --h1: #1d2633; --h2: #22324a; --h3: #2a4363; --h4: #33557e; color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--fg); font: 15px/1.55 var(--body);
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 32px 64px; }}
main {{ max-width: 1120px; margin: 0 auto; display: grid; gap: 36px; }}
header {{ display: grid; gap: 8px; }}
h1 {{ font: 700 1.9rem/1.2 var(--display); margin: 0; text-wrap: balance; letter-spacing: -0.01em; }}
h2 {{ font: 700 1.25rem/1.3 var(--display); margin: 0; text-wrap: balance; }}
h3 {{ font: 600 1rem/1.3 var(--display); margin: 0; }}
p, li {{ max-width: 72ch; }}
p {{ margin: 0; }}
.byline, .muted {{ color: var(--muted); font-size: 0.9rem; }}
.eyebrow {{ text-transform: uppercase; letter-spacing: 0.08em; font-size: 0.75rem; color: var(--accent); font-weight: 600; }}
section {{ display: grid; gap: 14px; }}
.recs {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; }}
.rec {{ background: var(--panel); border: 1px solid var(--rule); border-radius: 6px; padding: 16px; display: grid; gap: 8px; align-content: start; min-width: 0; }}
.rec .verdict {{ font-weight: 700; }}
.frame {{ overflow-x: auto; border: 1px solid var(--rule); border-radius: 6px; background: var(--panel); }}
table {{ border-collapse: collapse; width: 100%; font-size: 0.86rem; }}
th, td {{ padding: 7px 10px; border-bottom: 1px solid var(--rule); text-align: left; vertical-align: top; }}
th {{ font-weight: 600; color: var(--muted); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; white-space: nowrap; }}
td.num {{ font-family: var(--mono); font-variant-numeric: tabular-nums; white-space: nowrap; }}
td.strong {{ font-weight: 600; }}
.h0 {{ background: var(--h0); }} .h1 {{ background: var(--h1); }} .h2 {{ background: var(--h2); }} .h3 {{ background: var(--h3); }} .h4 {{ background: var(--h4); }}
.ok {{ color: var(--ok); }} .bad {{ color: var(--bad); font-weight: 600; }}
.m {{ display: block; font-weight: 600; }}
.alias {{ display: block; font-family: var(--mono); font-size: 0.74rem; color: var(--muted); }}
.tag {{ font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--accent); }}
.tag.baseline {{ color: var(--muted); }}
ul {{ margin: 0; padding-left: 1.2em; display: grid; gap: 4px; }}
code {{ font-family: var(--mono); font-size: 0.85em; overflow-wrap: anywhere; }}
.facts {{ display: flex; flex-wrap: wrap; gap: 8px 24px; font-family: var(--mono); font-size: 0.85rem; }}
</style></head>
<body><main>
<header>
  <div class="eyebrow">Probata · Tier-1 decision models · run decision_test_20261112</div>
  <h1>Decision Model Scorecard</h1>
  <p class="byline">Claude Code · Opus 5.5 · 2026-11-12. Owner approved 2026-11-11 23:31. All model calls ran on the ovh-files devbox through LiteLLM <code>/v1/systemone</code> (Clairic: OpenRouter extractions, direct). Case and chat text stays on the devbox; this page holds IDs and numbers only.</p>
  <div class="facts"><span>OpenRouter billed: ${cost["total"]:.2f}</span><span>Opus reference: {opus["router/opus"]["calls"] + opus["router/opus_repeat"]["calls"] + opus["router/clairic_opus"]["calls"]} calls on Matt's subscription (≈${opus["router/opus"]["usd_equivalent"] + opus["router/opus_repeat"]["usd_equivalent"] + opus["router/clairic_opus"]["usd_equivalent"]:.2f} API-equivalent, not billed)</span><span>Cap: $10</span></div>
</header>

<section>
  <h2>Recommendations per Tier-1 job</h2>
  <p class="muted">Claude's reading of the numbers below; for Matt to accept, change or reject.</p>
  <div class="recs">
    <div class="rec"><h3>AI-chat router (tag each turn)</h3>
      <p class="verdict">Jev 1.14 as the router, picked on cost and speed; Luna or Clef as the second opinion.</p>
      <p>Luna (93.0%), Jev 1.14 (92.8%) and Clef (92.3%) are tied: 2 to 6 checks apart out of 900, while Opus disagreed with itself on 2 of 90. Jev costs $0.07 per 1,000 turns at 0.25 s, against $0.21 for Luna and $0.35 for Clef. Free option: Parallel decisions-fast, 91.9%.</p>
      <p>Created work needs a definition first. Opus counted prompt templates, handoff summaries and research matrices as created works (48 of 150); the models read the question as letters, motions and emails, so they "miss" most of those. Matt decides whether prompts and templates count before this tag is scored.</p></div>
    <div class="rec"><h3>Messaging gate (overt hostility)</h3>
      <p class="verdict">Clef, or Perplexity Decider v1.2 for less money.</p>
      <p>All 14 catch the openly hostile stretches (36–40 of 40). On Matt's 63 calls, Clef scores 43 (as on 10-26) and pplx-v1.2 42: a tie, since identical states moved other models by 1–2 between runs. pplx costs $0.07 per 1,000 against Clef's $0.88. Both pass the self-directed insult trap.</p>
      <p>Keep Span-02 and Span-01 Lite off insult questions: both called her "worthless" about herself an insult at Matt again (0.81, 0.89).</p></div>
    <div class="rec"><h3>Subtle tension and who started it</h3>
      <p class="verdict">Not a decision-model job. Solar does not change that.</p>
      <p>With the whole day as state (up to {max(tok):,} input tokens), Solar flagged tension on every tense stretch, but also on the stretches Matt called neutral (Flash 7 of 7, Decide with background 7 of 7). It flags the day, not the stretch.</p>
      <p>Keep subtle tone and "who started it" for a reasoning model with the background, then Matt.</p></div>
    <div class="rec"><h3>Field extraction (Clairic)</h3>
      <p class="verdict">Not usable yet for dates, people, places or created works on this sample.</p>
      <p>Event date: Opus found 5 dates in the 50 turns and Clairic caught 1; mean p_null was still 0.75 on the turns with a date, so p_null does not separate them. People and places: recall 0.72 and 0.84, but precision 0.14 and 0.12, with name fragments. Created-work title: 25 extra titles where Opus found none.</p>
      <p>Opus's own two readings differ: its router labels mark 15 of the 150 turns as holding a dated event, its extraction found 5 dates in these 50. The extraction asks for the event's own date; the router question also counts any stated time.</p></div>
  </div>
</section>

<section>
  <h2>Test 1 · AI-chat router</h2>
  <p>{R["turns"]} real turns (a user message plus the assistant reply), decoded on ovh-app by Probata's <code>decode_native_conversations</code> from Container Studio's candidate <code>ai_conversation</code> packages. Six yes/no questions per turn. Reference: Opus 5.5 with a rationale for every answer; Opus repeated itself on {R["opus_self_consistency"]} checks of a fixed 10% slice.</p>
  <ul class="muted">
    <li>Opus positives: {pos}. The Opus labels are not owner-reviewed.</li>
    <li>Sample: {R["sample"]["picked"]} of {R["sample"]["unique_turns"]} unique turns from {R["sample"]["conversations"]} conversations, seed {R["sample"]["seed"]}; nominated by {strata}. Nomination regexes are Claude's; the labels are Opus's.</li>
    <li>Coverage limit: only 66 of 199 candidate AI packages carry a JSON record pointer the decoder reads, 35 unique ChatGPT conversations. Gemini, Perplexity, Claude and Markdown transcripts were not decoded (no second parser).</li>
    <li>Text sent per turn: user up to 4,000 characters, assistant up to 8,000, cut marked. Clef reads only about the first 2K tokens.</li>
  </ul>
  <div class="frame"><table>
    <thead><tr><th>Model</th><th>Agree</th><th>FP</th><th>FN</th>{qhead}<th>Median ms</th><th>$ / 1,000</th></tr></thead>
    <tbody>{"".join(router_rows)}</tbody></table></div>
  <p class="muted">Agree = yes/no checks matching Opus at 0.5, of 900 per model. FP / FN against Opus, summed over the six questions. Question columns are F1 against Opus.</p>
</section>

<section>
  <h2>Test 3 · Messaging gate and the insult trap</h2>
  <p>The 10-26 Phase 1 states (35 stretches plus the reworded pickup check t6), question set <code>phase1-reviewed-v2</code>, plus the Phase 0 trap t4: her "worthless" is about herself, so an insult at Matt is a false positive. Owner calls are Matt's 09-24 reviews as mapped on 10-26; the hostile column is Opus's ten hostile stretches. The 10-26 column re-scores the 10-26 run with the same code.</p>
  <div class="frame"><table>
    <thead><tr><th>Model</th><th>Matt's calls</th><th>10-26</th><th>Hostile</th><th>t4 insult p</th><th>t4 checks</th><th>t6</th><th>FP</th><th>FN</th><th>Failed</th><th>Median ms</th><th>$ / 1,000</th></tr></thead>
    <tbody>{"".join(gate_rows)}</tbody></table></div>
  <p class="muted">FP / FN count the yes/no checks only (model yes where the reference says no, and the reverse), across Matt's calls, the hostile stretches, t4 and t6. Luna's two failures are refusals ("OpenAI refused to answer question …") on c2024-b0211 and c2024-b0466-h228. Span-01 Lite takes yes/no questions only, so it has fewer checks. Tev1 excluded (owner: "DROP TEV").</p>
</section>

<section>
  <h2>Test 2 · Solar Decide with the whole day</h2>
  <p>The six disputed stretches with every message of their day as context, without and with background v2: the exact 10-26 states. Then a control Claude added: the same mode on the seven stretches Matt called neutral. Solar input reached {max(tok):,} tokens (median {sorted(tok)[len(tok) // 2]:,}); Solar Decide took {S["gate"]["models"]["D-P/solar-decide"]["median_ms"] // 1000} s median on the gate and up to 87 s on a whole day, Flash 2–10 s.</p>
  <div class="frame"><table>
    <thead><tr><th>Model (mode)</th><th>Disputed: Matt's calls</th><th>Neutral control: Matt's calls</th><th>Tension flagged (s_tension ≥ 0.5)</th></tr></thead>
    <tbody>{"".join(solar_rows)}</tbody></table></div>
  <p class="muted">17 checks on the disputed six (five tense stretches × 3, b0211 × 2). Rows without a control are the 10-26 runs. On b0211, Solar Flash says Katrina escalates in both modes (Matt's call); Solar Decide says Matt.</p>
</section>

<section>
  <h2>Clairic · field extraction</h2>
  <p>{C["turns"]} of the router turns ({C["selection"]["dated"]} with an Opus-dated event, {C["selection"]["created_work"]} with a created work, {C["selection"]["other"]} others), eight fields, against Opus extracting the same fields. ${C["usd_total"]:.3f} total, {C["median_ms"]} ms median.</p>
  <div class="frame"><table>
    <thead><tr><th>Field</th><th>Null agrees</th><th>Mean p_null: Opus none vs Opus value</th><th>Value match</th><th>Clairic vs Opus</th><th>Exact by confidence band</th></tr></thead>
    <tbody>{"".join(clairic_rows)}</tbody></table></div>
  <p class="muted">Opus found only five event dates and one event time in the 50, so date and time values are barely tested. The field wording is Claude's.</p>
</section>

<section>
  <h2>Cost and evidence</h2>
  <ul>
    <li>OpenRouter billed (usage.cost): router ${cost["router/models"]:.3f}, gate ${cost["gate"]:.3f}, Solar ${cost["solar"]:.3f}, Solar control ${cost["solar_control"]:.3f}, Clairic ${cost["router/clairic"]:.3f}; total ${cost["total"]:.2f}.</li>
    <li>Raw records (devbox): <code>/data/probata/volumes/devbox/home/jev-eval/raw/decision_test_20261112/</code> (<code>router/</code>, <code>gate/</code>, <code>solar/</code>, <code>solar_control/</code>, <code>router/clairic*/</code>), logs <code>logs/decision_test_20261112_*.log</code>.</li>
    <li>Code: <code>scripts/jev_eval/aichat_turns_export.py</code>, <code>aichat_router_sample.py</code>, <code>decision_test_20261112.py</code>, <code>decision_test_20261112_clairic.py</code>, <code>decision_test_20261112_score.py</code>, this page's <code>decision_test_20261112_page.py</code>; scores <code>docs/receipts/jev-eval/decision-test-20261112-scores.json</code>.</li>
  </ul>
</section>

<section>
  <h2>Choices Claude made that Matt did not state</h2>
  <ul class="muted">
    <li>A turn is one user message plus the assistant text after it; the six question wordings; the 4,000/8,000-character cut.</li>
    <li>The stratification regexes and the random fill to 150; at most 15 turns per conversation.</li>
    <li>"Span-02 and Clef on the 35 stretches" read as: all 14 models on the 35 plus t4 and t6, with the 10-26 numbers beside them.</li>
    <li>The Solar neutral control (seven owner-neutral stretches, whole-day mode).</li>
    <li>Clairic's field instructions, the 50-turn selection, and the match rules (dates by prefix; text casefolded; lists as sets).</li>
    <li>Yes = probability ≥ 0.5 for every model; no per-model threshold tuning.</li>
  </ul>
</section>
</main></body></html>
"""
OUT.write_text(PAGE, encoding="utf-8")
print("wrote", OUT, len(PAGE))
