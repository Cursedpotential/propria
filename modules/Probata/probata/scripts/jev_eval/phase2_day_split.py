"""Phase 2 step 1: Opus splits each of the owner's reviewed 2024 days into conversations, with prompt v3.

Byline: Claude Code · Opus 5.5 · 2026-10-26. Owner 10-26: "have Opus split each reviewed day into conversations with
prompt v3, then rerun the shortlist and Opus on the conversation containing each reviewed bout, scored against my
calls." (After: "you pick out 2 neutral messages out of the middle of an argument and ask ... tense versus not tense.")

Inputs (devbox, run from the jev-eval dir with the jev-eval venv; CLAUDE_CODE_OAUTH_TOKEN via docker exec --env-file):
- bouts/c2024_bouts_v2.jsonl (message text; never in git), prompts/h2h_items_v2.json (which days were reviewed),
  prompts/block_examples_v2.json (the owner's six worked examples; none of them is a reviewed bout).
Outputs: raw/day_splits_v3/<day>.json per day: the model's episodes (from_i..to_i over the day's messages, topic,
summary, labels), the message ids in day order, coverage problems found by block_review_llm.check, usage and cost.
Days already split ok are skipped, so a rerun resumes. Side effects: one Claude Agent SDK call per day, 4 at a time.
Pick this to get conversation boundaries for a whole day; phase1_reviewed_sweep.py "conversation" mode reads them.
"""

import concurrent.futures
import datetime
import json
import pathlib
import time

import block_review_llm as B
import items_h2h as H

MODEL = "claude-opus-5-5"
OUT = pathlib.Path("raw/day_splits_v3")
DAY_NOTE = ("\n\nThe block is one whole day of messages, from the first message of the day to the last. A conversation "
            "may have started the day before or carry on into the next day. Split all of it into conversations and label "
            "every message.")


def day_text(msgs: list[dict], day: str) -> str:
    """The day as v3 expects it: one line per message, '[i] date time who: text', no silence dividers."""
    return "\n".join(f"[{i}] {day} {m['ts_local']} {m['who']}: {(m.get('text') or '').strip() or '(attachment)'}"
                     for i, m in enumerate(msgs))


def split_day(day: str, msgs: list[dict], system: str) -> dict:
    """Ask Opus to split one day; return the stored record (never raises: failures are recorded)."""
    t0 = time.monotonic()
    rec = {"day": day, "model": MODEL, "prompt": "v3", "n_messages": len(msgs), "msg_ids": [m["msg_id"] for m in msgs],
           "request_ts": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        raw, meta = H.call_claude(MODEL, day_text(msgs, day), system, B.SCHEMA_V2)
        out = json.loads(raw)
        rec.update(ok=True, output=out, problems=B.check(out, len(msgs), B.LABELS_V2), **meta)
    except Exception as e:  # recorded so the day can be retried
        rec.update(ok=False, error=f"{type(e).__name__}: {e}"[:400])
    rec["seconds"] = round(time.monotonic() - t0, 1)
    return rec


def main() -> None:
    """Split every reviewed day that has no ok split yet; print one line per day."""
    OUT.mkdir(parents=True, exist_ok=True)
    bouts = [json.loads(x) for x in pathlib.Path("bouts/c2024_bouts_v2.jsonl").read_text(encoding="utf-8").split("\n") if x.strip()]
    bouts.sort(key=lambda b: b["start_local"])
    items = json.loads(pathlib.Path("prompts/h2h_items_v2.json").read_text(encoding="utf-8"))
    reviewed = {it["bout_id"] for it in items if it.get("group") == "reviewed" and it["source"] == "c2024"}
    examples = json.loads(pathlib.Path("prompts/block_examples_v2.json").read_text(encoding="utf-8"))
    assert not {e["bout_id"] for e in examples} & reviewed, "an example bout is a reviewed bout"
    system = B.system_v3(examples) + DAY_NOTE
    days = sorted({b["day"] for b in bouts if b["bout_id"] in reviewed})
    todo = []
    for d in days:
        f = OUT / f"{d}.json"
        if f.exists() and json.loads(f.read_text(encoding="utf-8")).get("ok"):
            continue
        todo.append((d, [m for b in bouts if b["day"] == d for m in b["messages"]]))
    print(f"{len(days)} reviewed days, {len(todo)} to split", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for rec in pool.map(lambda j: split_day(j[0], j[1], system), todo):
            (OUT / f"{rec['day']}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
            eps = len((rec.get("output") or {}).get("episodes") or [])
            print(rec["day"], rec["n_messages"], "msgs", "ok" if rec["ok"] else "FAILED", eps, "conversations",
                  rec.get("problems") or rec.get("error") or "", f"{rec['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
