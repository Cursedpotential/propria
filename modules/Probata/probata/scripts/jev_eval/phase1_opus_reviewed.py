"""Phase 1 reasoning tier: ask Claude Opus 5.5 the same questions about the owner's 24 reviewed stretches, with background v2.

Byline: Claude Code · Opus 5.5 · 2026-10-26. Owner 10-26: "Yes, test opus" (Opus with the background on his 24 reviewed
stretches, same questions, scored against his calls). Record: docs/receipts/jev-eval/RUNLOG.md (2026-10-26).

Inputs: argv[1] = jev-eval work dir as seen inside the devbox (default /home/kasm-user/jev-eval). Cases are built by
phase1_reviewed_sweep.build_case in background-v2 mode, so the state matches the decision-model run exactly.
CLAUDE_CODE_OAUTH_TOKEN comes from the environment (docker exec --env-file, never stored or printed).
Outputs: <workdir>/raw/phase1_opus_<stamp>/ with one record per stretch (prompt, structured answer, session id, usage,
cost) and summary.json in the same row shape as phase1_reviewed_sweep, so score_phase1_reviewed.py scores it unchanged.
Opus answers yes/no as true/false (scored as 1.0/0.0), choices as labels and the tension level as an integer level; it
gives no probabilities.
Side effects: 24 Claude Agent SDK calls on the owner's subscription, 4 at a time; no tools, no settings loaded.
Pick this to compare the reasoning tier with the decision models on identical states.
"""

import asyncio
import datetime
import json
import pathlib
import sys
import time

WORKDIR = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/home/kasm-user/jev-eval")
# argv[2]: a phase1_reviewed_sweep mode, default "background-v2"; "whole-day-bg" = the six disputed stretches with the
# whole day as context plus the background (owner 10-26). Cases are built exactly as that decision-model run built them.
MODE = sys.argv[2] if len(sys.argv) > 2 else "background-v2"
sys.argv = [sys.argv[0], str(WORKDIR), MODE]
import phase1_reviewed_sweep as P1  # noqa: E402

MODEL = "claude-opus-5-5"
PARALLEL = 4
SYSTEM = (
    "You answer typed questions about a state, the way a decision model does. The state holds `stretch` (the messages "
    "being judged), `context_before` and `context_after` (surrounding messages, for understanding only) and "
    "`background`. Answer each question about exactly what it asks, using its criteria. For yes/no questions answer "
    "true or false; for choice questions answer one of the listed labels; for score questions answer the index of the "
    "situation that fits best (0 is the first). Return only the structured answer."
)


def schema_for(questions: dict) -> dict:
    """JSON schema with one required field per question: boolean, enum of choice labels, or integer level index."""
    props = {}
    for qid, q in questions.items():
        if q["type"] == "noul":
            props[qid] = {"type": "boolean"}
        elif q["type"] == "choice":
            props[qid] = {"type": "string", "enum": list(q["criteria"])}
        else:
            props[qid] = {"type": "integer", "minimum": 0, "maximum": len(q["criteria"]) - 1}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


async def ask(case: dict, sem: asyncio.Semaphore) -> dict:
    """Ask Opus one stretch and return a summary row plus the raw record."""
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    prompt = ("STATE:\n" + json.dumps(case["state"], ensure_ascii=False, indent=1)
              + "\n\nQUESTIONS:\n" + json.dumps(case["questions"], ensure_ascii=False, indent=1))
    opts = ClaudeAgentOptions(model=MODEL, system_prompt=SYSTEM, tools=[], allowed_tools=[], setting_sources=[],
                              max_turns=4, output_format={"type": "json_schema", "schema": schema_for(case["questions"])})
    async with sem:
        t0, res, err = time.monotonic(), None, None
        try:
            async for m in query(prompt=prompt, options=opts):
                if isinstance(m, ResultMessage):
                    res = m
        except Exception as e:  # recorded, never hidden
            err = f"{type(e).__name__}: {e}"[:300]
        ms = round((time.monotonic() - t0) * 1000)
    out = res.structured_output if res is not None and res.subtype == "success" else None
    values = {}
    for qid, v in (out or {}).items():
        values[qid] = (1.0 if v else 0.0) if isinstance(v, bool) else v
    row = {"model": MODEL, "case": case["case"], "group": case.get("group"), "route_used": "claude-agent-sdk",
           "http_status": 200 if out else 0, "latency_ms": ms, "served_model": MODEL,
           "usage": getattr(res, "usage", None), "missing": sorted(set(case["questions"]) - set(out or {})),
           "values": values, "error_head": None if out else (err or str(getattr(res, "result", ""))[:300])}
    raw = {**row, "question_set_version": P1.QUESTION_SET, "prompt": prompt, "system": SYSTEM,
           "session_id": getattr(res, "session_id", None), "cost_usd": getattr(res, "total_cost_usd", None),
           "structured_output": out, "request_ts": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    return {"row": row, "raw": raw}


async def main() -> None:
    """Build the 24 background-v2 cases, ask Opus about each, and write raw records plus summary.json."""
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = WORKDIR / "raw" / f"phase1_opus_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    streams = P1.load_bouts()
    items = json.loads((WORKDIR / "prompts" / "h2h_items_v2.json").read_text(encoding="utf-8"))
    items = [it for it in items if it.get("group") == "reviewed" and it["source"] == "c2024"]
    if P1.WHOLE_DAY:
        items = [it for it in items if (it.get("id") or it["bout_id"]) in P1.DISPUTED]
    cases = [P1.build_case(it, streams[it["source"]]) for it in items]
    print("cases:", len(cases), flush=True)
    sem = asyncio.Semaphore(PARALLEL)
    results = await asyncio.gather(*(ask(c, sem) for c in cases))
    for r in results:
        (out / f"{r['row']['case']}.json").write_text(json.dumps(r["raw"], indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps([r["row"] for r in results], indent=1), encoding="utf-8")
    ok = sum(1 for r in results if r["row"]["http_status"] == 200)
    print(f"saved {len(results)} records ({ok} answered) to {out}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
