"""Build a one-file HTML page showing each disputed stretch inside its whole day, for the owner to say what made it tense.

Byline: Claude Code · Opus 5.5 · 2026-10-26. Owner 10-26: "Show me b0084, b0085, b0140, b0179 and b0181 with their day,
and I'll say what made each one tense."

Inputs: argv[1] = jev-eval work dir on ovh-files; bouts/c2024_bouts_v2.jsonl (message text, never in git).
Output: <workdir>/pages/disputed_days_20261026.html, self-contained, light and dark. Each day is shown once, every
message in time order; the stretches are marked with their id, the owner's earlier call, and what the models said.
The same day's b0142 (owner confirmed hostile) is marked for reference. Side effects: that one file.
"""

import html
import json
import pathlib
import sys

WORKDIR = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/data/probata/volumes/devbox/home/jev-eval")
MARKS = {
    "b0084": "Your call: tense. Every model and Opus: neutral, with ±10 messages and with the whole day.",
    "b0085": "Your call: tense. Every model and Opus: neutral, with ±10 messages and with the whole day.",
    "b0140": "Your call: tense. Every model and Opus: neutral. Only Span-02 moved to tense once it had the whole day.",
    "b0142": "For reference: you confirmed this one hostile (Bout Review).",
    "b0179": "Your call: tense. Every model and Opus: neutral, with ±10 messages and with the whole day.",
    "b0181": "Your call: tense. Every model and Opus: neutral, with ±10 messages and with the whole day.",
}
ASK = {"b0084", "b0085", "b0140", "b0179", "b0181"}

bouts = [json.loads(x) for x in (WORKDIR / "bouts/c2024_bouts_v2.jsonl").read_text(encoding="utf-8").split("\n") if x.strip()]
bouts.sort(key=lambda b: b["start_local"])
for b in bouts:
    b["short"] = b["bout_id"].split("-")[-1]  # "c2024-b0084" -> "b0084"
days = sorted({b["day"] for b in bouts if b["short"] in MARKS})

css = """
:root{--bg:#fbfaf7;--fg:#1d1d1b;--muted:#6b6a65;--card:#fff;--line:#e4e1d8;--matt:#e8f0fb;--kat:#f6efe6;
--mark:#c2410c;--markbg:#fff4ec;--ref:#6d28d9;--refbg:#f5f0ff}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#161615;--fg:#ecebe6;--muted:#a3a29b;--card:#1f1f1d;
--line:#33322e;--matt:#1c2737;--kat:#2c241b;--mark:#fb923c;--markbg:#2a1d14;--ref:#c4b5fd;--refbg:#221c33}}
:root[data-theme="dark"]{--bg:#161615;--fg:#ecebe6;--muted:#a3a29b;--card:#1f1f1d;--line:#33322e;--matt:#1c2737;
--kat:#2c241b;--mark:#fb923c;--markbg:#2a1d14;--ref:#c4b5fd;--refbg:#221c33}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
main{max-width:760px;margin:0 auto;padding:16px}h1{font-size:22px;margin:8px 0}h2{font-size:18px;margin:28px 0 8px;
position:sticky;top:0;background:var(--bg);padding:6px 0;border-bottom:1px solid var(--line)}
.lead{color:var(--muted)}.msg{display:flex;gap:10px;padding:5px 8px;border-radius:8px;margin:2px 0}
.msg .t{color:var(--muted);font-variant-numeric:tabular-nums;min-width:44px}.msg .w{font-weight:600;min-width:62px}
.Matt{background:var(--matt)}.Katrina{background:var(--kat)}.txt{overflow-wrap:anywhere}
.stretch{border-left:4px solid var(--mark);background:var(--markbg);padding:8px 8px 8px 10px;margin:10px 0;border-radius:6px}
.stretch.ref{border-color:var(--ref);background:var(--refbg)}.label{font-weight:700;color:var(--mark)}
.ref .label{color:var(--ref)}.note{color:var(--muted);font-size:14px;margin:2px 0 6px}
nav a{margin-right:12px;color:var(--mark)}
"""
out = ["<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>",
       "<title>Disputed Tense Stretches</title><style>", css, "</style></head><body><main>",
       "<h1>Five stretches you called tense</h1>",
       "<p class=lead>Each day is shown in full. Your stretches are marked in orange; b0142, which you confirmed hostile, "
       "is marked in purple for reference. For each orange one, say what made it tense. Your words go into the reference "
       "and the background.</p><nav>"]
out += [f"<a href='#{d}'>{d}</a>" for d in days] + ["</nav>"]
for d in days:
    out.append(f"<h2 id='{d}'>{d}</h2>")
    for b in [b for b in bouts if b["day"] == d]:
        mark = b["short"] in MARKS
        if mark:
            cls = "stretch" + ("" if b["short"] in ASK else " ref")
            out.append(f"<div class='{cls}'><div class=label>{b['short']}</div>"
                       f"<div class=note>{html.escape(MARKS[b['short']])}</div>")
        for m in b["messages"]:
            text = (m.get("text") or "").strip() or ("(attachment)" if m.get("attachment") else "(empty)")
            out.append(f"<div class='msg {m['who']}'><span class=t>{m['ts_local'][:5]}</span>"
                       f"<span class=w>{m['who']}</span><span class=txt>{html.escape(text)}</span></div>")
        if mark:
            out.append("</div>")
out.append("</main></body></html>")
dest = WORKDIR / "pages" / "disputed_days_20261026.html"
dest.write_text("\n".join(out), encoding="utf-8")
print(dest, sum(len(b["messages"]) for b in bouts if b["day"] in days), "messages over", len(days), "days")
