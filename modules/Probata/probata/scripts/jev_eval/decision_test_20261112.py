"""Cheap decision-model test, 2026-11-12: AI-chat router, Solar Decide on whole days, messaging gate with the insult trap.

Byline: Claude Code · Opus 5.5 · 2026-11-12. Owner approved 2026-11-11 23:31 (resent 23:43). Record:
docs/receipts/jev-eval/RUNLOG.md (2026-11-12); scorecard docs/receipts/jev-eval/decision-test-20261112.html.

Runs on the ovh-files devbox from the jev-eval work dir (case text never leaves it):
    python decision_test_20261112.py <workdir> <stamp> <command>
Commands:
- ``router-models``: the 14 decision models x the router sample (raw/<stamp>/router/sample.jsonl from
  aichat_router_sample.py), six yes/no questions per turn. LiteLLM /v1/systemone, D-P/D-F aliases.
- ``router-opus`` / ``router-opus-repeat``: Claude Opus 5.5 (Claude Agent SDK, owner's token from the environment)
  answers the same six questions with a one-sentence rationale each: the reference. The repeat re-asks a fixed 10%
  slice to measure Opus's self-consistency.
- ``solar``: D-P/solar-decide and D-P/solar-decide-flash on the six disputed 2024 stretches with the whole day as
  context, without and with background v2: the exact states of the 10-26 runs (their cases.json), the 10-26
  questions (phase1_reviewed_sweep.QUESTIONS).
- ``gate``: the 14 models on the Phase 1 35-stretch set plus t6 (the 10-26 states, reworded question set
  phase1-reviewed-v2) plus the Phase 0 self-directed "worthless" trap t4 (its 10-26 state, recast as a stretch).
Outputs: raw/<stamp>/<test>/ one JSON record per call (request, verbatim response, status, latency, attempts, cost)
and summary.json (one row per call). Resumable: a call whose record exists with HTTP 200 is not asked again.
Side effects: LiteLLM-routed OpenRouter calls (input tokens billed) and, for the Opus commands, Agent SDK calls on the
owner's subscription. A running cost total stops new calls past COST_CAP_USD. The first log line is the estimate.
Pick this over the per-phase scripts for the 2026-11-12 test; score with decision_test_20261112_score.py.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import datetime
import json
import pathlib
import re
import sys
import threading
import time
import urllib.error
import urllib.request

from litellm_decisions import gateway_key, gateway_url

WORKDIR = pathlib.Path(sys.argv[1])
STAMP = sys.argv[2]
COMMAND = sys.argv[3]
RUN = WORKDIR / "raw" / STAMP
COST_CAP_USD = 10.0
PARALLEL = 6
URL = gateway_url("systemone")

# The owner's picks, then the baselines (Tev1 excluded, owner: "DROP TEV"). Aliases from
# deploy/litellm-model-gateway/config.json; every one answered a smoke call on 2026-11-12.
MODELS = [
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
    "D-P/jev-1.14",
    "D-P/d1-ultra",
    "D-P/luna-decisions",
    "D-P/microsoft-d1",
]
BASELINES = {"D-P/jev-1.14", "D-P/d1-ultra", "D-P/luna-decisions", "D-P/microsoft-d1"}
# Span-01 Lite refuses an object state ("Respan state must be a string or an object with only input ... and output")
# and takes yes/no questions only (Phase 0); it gets the same content as plain text and only the yes/no questions.
STRING_STATE = {"D-F/span-01-lite-free"}
NOUL_ONLY = {"D-F/span-01-lite-free"}
# USD per input token observed on the 2026-11-12 smoke calls (usage.cost / input_tokens); only for the estimate.
PRICE = {
    "D-P/clef": 1.9e-7,
    "D-P/clef-flash": 1.9e-8,
    "D-P/clef-omni": 1.5e-7,
    "D-P/span-02": 1e-8,
    "D-P/solar-decide": 5e-8,
    "D-P/solar-decide-flash": 5e-8,
    "D-P/morph-reflex": 4.2e-8,
    "D-P/pplx-v1.2": 2e-8,
    "D-P/jev-1.14": 4.2e-8,
    "D-P/d1-ultra": 4.2e-8,
    "D-P/luna-decisions": 1e-7,
    "D-P/microsoft-d1": 4.2e-8,
}
RETRY_STATUS = {0, 429, 500, 502, 503, 504}
BACKOFF = (5, 15, 45, 90)

USER_MAX, ASSISTANT_MAX = 4000, 8000  # characters sent per turn; the cut is marked in the state and the record


def noul(instructions: str, yes: str, no: str) -> dict:
    """One yes/no question with aligned true/false criteria."""
    return {"type": "noul", "instructions": instructions, "criteria": {"true": yes, "false": no}}


T = "this turn (`user` and `assistant`)"
ROUTER_QUESTIONS = {
    "q_personal": noul(
        f"Does {T} discuss the user's personal or relationship history: a partner or ex, family, "
        "co-parenting, or things that happened in the user's own life?",
        "Personal or relationship history is discussed",
        "Nothing about the user's own life or relationships",
    ),
    "q_legal": noul(
        f"Does {T} discuss legal strategy: a court case, custody, motions, hearings, evidence, lawyers, "
        "or how to argue, file or prove something?",
        "Legal strategy or a legal matter is discussed",
        "No legal strategy or legal matter",
    ),
    "q_dated_event": noul(
        f"Does {T} describe a specific event together with when it happened (a stated date, day, "
        "month and year, or time)?",
        "An event with a stated date or time",
        "No dated event",
    ),
    "q_code": noul(
        f"Does {T} involve programming or code: writing, fixing or explaining software, scripts, queries "
        "or configuration?",
        "Programming or code is involved",
        "No programming or code",
    ),
    "q_created_work": noul(
        f"Does {T} contain a created work: a drafted letter, motion, email, declaration, message, "
        "post or other document text written to be used?",
        "A drafted document or message is present",
        "No drafted document or message",
    ),
    "q_technical": noul(
        f"Is {T} technical and non-personal: software, systems, tools or general knowledge, with "
        "nothing about the user's own life or relationships?",
        "Technical and non-personal",
        "Personal, or not technical",
    ),
}

_lock = threading.Lock()
_spent = {"usd": 0.0, "stopped": False}


def log(msg: str) -> None:
    """Print one timestamped line (UTC)."""
    print(datetime.datetime.now(datetime.UTC).strftime("%H:%M:%SZ"), msg, flush=True)


def post(key: str, body: dict) -> tuple[int, str, int]:
    """POST one request to LiteLLM System One; return (status, raw body, latency ms); transport failure = status 0."""
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            status, raw = resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        status, raw = 0, f"transport_error: {e}"
    return status, raw, round((time.monotonic() - t0) * 1000)


def text_state(state: dict) -> str:
    """Plain-text rendering of an object state for string-only models, keeping the key names the questions use."""

    def render(v: object) -> str:
        if isinstance(v, list):
            return "\n".join(
                f"{m['i']}. {m['sender']} [{m.get('ts', '')}]: {m['text']}" if isinstance(m, dict) else str(m)
                for m in v
            )
        return str(v)

    return "\n\n".join(f"{k}:\n{render(v)}" for k, v in state.items() if v not in (None, "", []))


def ask(key: str, model: str, case: dict, questions: dict, out: pathlib.Path) -> dict | None:
    """Ask one model one case (with retries); write and return the record, or None when the cost cap stopped it."""
    path = out / (re.sub(r"[^A-Za-z0-9._-]", "_", f"{model}__{case['case']}") + ".json")
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old.get("http_status") == 200 and old.get("values"):
            return old
    with _lock:
        if _spent["stopped"]:
            return None
    state = text_state(case["state"]) if model in STRING_STATE else case["state"]
    qs = {q: v for q, v in questions.items() if v["type"] == "noul"} if model in NOUL_ONLY else questions
    body = {"model": model, "state": state, "questions": qs}
    attempts = []
    for wait in (0, *BACKOFF):
        time.sleep(wait)
        status, raw, ms = post(key, body)
        attempts.append({"http_status": status, "latency_ms": ms, "response_raw": raw})
        if status not in RETRY_STATUS:
            break
    final = attempts[-1]
    answers, usage, served = None, {}, None
    if final["http_status"] == 200:
        try:
            parsed = json.loads(final["response_raw"])
            answers, usage, served = parsed.get("answers"), parsed.get("usage") or {}, parsed.get("model")
        except ValueError:
            pass
    values = {}
    for qid, a in (answers or {}).items():
        if isinstance(a, dict):
            values[qid] = a.get("noul", a.get("score", a.get("choice")))
            if "choice" in a:
                values[qid + "_conf"] = a.get("confidence")
    cost = float(usage.get("cost") or 0)
    with _lock:
        _spent["usd"] += cost
        if _spent["usd"] > COST_CAP_USD and not _spent["stopped"]:
            _spent["stopped"] = True
            log(f"COST CAP: ${_spent['usd']:.4f} > ${COST_CAP_USD}; no new calls")
    rec = {
        "request_ts": datetime.datetime.now(datetime.UTC).isoformat(),
        "model": model,
        "case": case["case"],
        "group": case.get("group"),
        "test": out.name,
        "served_model": served,
        "request": body,
        "attempts": attempts,
        "http_status": final["http_status"],
        "latency_ms": final["latency_ms"],
        "usage": usage,
        "cost_usd": cost,
        "input_tokens": usage.get("input_tokens", usage.get("prompt_tokens")),
        "missing": sorted(set(qs) - set(answers or {})),
        "values": values,
        "error_head": None if answers else final["response_raw"][:300],
    }
    path.write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    return rec


def sweep(models: list[str], cases: list[dict], questions_of, out: pathlib.Path) -> None:
    """Run every model on every case (PARALLEL at once), then write summary.json for the folder."""
    out.mkdir(parents=True, exist_ok=True)
    chars = sum(len(json.dumps(c["state"], ensure_ascii=False)) for c in cases) + 2000 * len(cases)
    est = sum(PRICE.get(m, 0.0) for m in models) * chars / 3.5
    log(
        f"ESTIMATE {out.name}: {len(models)} models x {len(cases)} cases = {len(models) * len(cases)} calls, "
        f"~{chars / 3.5 / 1000:.0f}k input tokens per model, ~${est:.2f} (cap ${COST_CAP_USD})"
    )
    key = gateway_key()
    jobs = [(m, c) for m in models for c in cases]
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        futs = [pool.submit(ask, key, m, c, questions_of(c), out) for m, c in jobs]
        for n, f in enumerate(concurrent.futures.as_completed(futs), 1):
            rec = f.result()
            if rec:
                rows.append(
                    {
                        k: rec.get(k)
                        for k in (
                            "model",
                            "case",
                            "group",
                            "http_status",
                            "latency_ms",
                            "served_model",
                            "input_tokens",
                            "cost_usd",
                            "missing",
                            "values",
                            "error_head",
                        )
                    }
                )
            if n % 100 == 0:
                log(f"{n}/{len(jobs)} done, ${_spent['usd']:.4f} spent this run")
    rows.sort(key=lambda r: (r["model"], str(r["case"])))
    (out / "summary.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    bad = sum(1 for r in rows if r["http_status"] != 200 or not r["values"])
    log(f"saved {len(rows)} rows to {out}; failed {bad}; ${_spent['usd']:.4f} spent this run")


def router_cases() -> list[dict]:
    """The router sample as decision states: title, user text, assistant text (cut at USER_MAX / ASSISTANT_MAX)."""
    rows = [
        json.loads(x) for x in (RUN / "router" / "sample.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()
    ]
    cases = []
    for t in rows:
        u, a = t["user_text"], t["assistant_text"]
        state = {
            "conversation_title": t.get("title") or "",
            "user": u[:USER_MAX] + (" [cut]" if len(u) > USER_MAX else ""),
            "assistant": a[:ASSISTANT_MAX] + (" [cut]" if len(a) > ASSISTANT_MAX else ""),
        }
        cases.append({"case": t["turn_id"], "group": t["nominated_by"], "state": state})
    return cases


def gate_cases() -> list[dict]:
    """The 10-26 Phase 1 states (35 stretches + t6) plus the Phase 0 t4 trap recast as a stretch."""
    p1 = json.loads((WORKDIR / "raw" / "phase1_reviewed_20261026T093018Z" / "cases.json").read_text(encoding="utf-8"))
    cases = [{"case": c["case"], "group": c.get("group"), "state": c["state"]} for c in p1]
    p0 = json.loads((WORKDIR / "raw" / "phase0_sweep_20261026T041744Z" / "cases.json").read_text(encoding="utf-8"))
    t4 = next(c for c in p0 if c["case"] == "t4_worthless_self")
    cases.append(
        {
            "case": "t4_worthless_self",
            "group": "trap",
            "state": {"stretch": t4["state"]["conversation"], "context_before": [], "context_after": []},
        }
    )
    return cases


def solar_cases(folder: str, tag: str) -> list[dict]:
    """The exact 10-26 whole-day states (six disputed stretches) from one run's cases.json."""
    cs = json.loads((WORKDIR / "raw" / folder / "cases.json").read_text(encoding="utf-8"))
    return [{"case": f"{c['case']}__{tag}", "group": tag, "state": c["state"]} for c in cs]


OPUS_SYSTEM = (
    "You label one turn of a conversation between a person and an AI assistant, for routing. The state holds "
    "`conversation_title`, `user` (the person's message) and `assistant` (the AI's reply; long texts are cut and marked "
    "[cut]). Answer each yes/no question about exactly what it asks, using its criteria, judging the turn as a whole. "
    "For each, give true or false and one short sentence of rationale that names what in the turn decided it."
)


async def opus_ask(case: dict, sem: asyncio.Semaphore, out: pathlib.Path) -> dict:
    """Ask Opus one turn; write and return its record (answers as 1.0/0.0, rationales kept)."""
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    path = out / f"{case['case']}.json"
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old.get("http_status") == 200:
            return old
    props = {
        q: {
            "type": "object",
            "properties": {"answer": {"type": "boolean"}, "rationale": {"type": "string"}},
            "required": ["answer", "rationale"],
            "additionalProperties": False,
        }
        for q in ROUTER_QUESTIONS
    }
    schema = {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
    prompt = (
        "STATE:\n"
        + json.dumps(case["state"], ensure_ascii=False, indent=1)
        + "\n\nQUESTIONS:\n"
        + json.dumps(ROUTER_QUESTIONS, ensure_ascii=False, indent=1)
    )
    opts = ClaudeAgentOptions(
        model="claude-opus-5-5",
        system_prompt=OPUS_SYSTEM,
        tools=[],
        allowed_tools=[],
        setting_sources=[],
        max_turns=4,
        output_format={"type": "json_schema", "schema": schema},
    )
    async with sem:
        t0, res, err = time.monotonic(), None, None
        try:
            async for m in query(prompt=prompt, options=opts):
                if isinstance(m, ResultMessage):
                    res = m
        except Exception as e:  # noqa: BLE001 - recorded in the record, never hidden
            err = f"{type(e).__name__}: {e}"[:300]
        ms = round((time.monotonic() - t0) * 1000)
    so = res.structured_output if res is not None and res.subtype == "success" else None
    values = {q: (1.0 if v["answer"] else 0.0) for q, v in (so or {}).items()}
    rec = {
        "model": "claude-opus-5-5",
        "case": case["case"],
        "group": case.get("group"),
        "route": "claude-agent-sdk",
        "http_status": 200 if so else 0,
        "latency_ms": ms,
        "values": values,
        "rationales": {q: v["rationale"] for q, v in (so or {}).items()},
        "cost_usd": getattr(res, "total_cost_usd", None),
        "usage": getattr(res, "usage", None),
        "session_id": getattr(res, "session_id", None),
        "error_head": None if so else (err or str(getattr(res, "result", ""))[:300]),
        "system": OPUS_SYSTEM,
        "request_ts": datetime.datetime.now(datetime.UTC).isoformat(),
    }
    path.write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    return rec


async def opus_run(cases: list[dict], out: pathlib.Path) -> None:
    """Label every case with Opus, 4 at a time, and write summary.json."""
    out.mkdir(parents=True, exist_ok=True)
    log(f"ESTIMATE opus {out.name}: {len(cases)} Agent SDK calls on the owner's subscription (no OpenRouter cost)")
    sem = asyncio.Semaphore(4)
    recs = await asyncio.gather(*(opus_ask(c, sem, out) for c in cases))
    rows = [
        {
            k: r.get(k)
            for k in ("model", "case", "group", "http_status", "latency_ms", "values", "cost_usd", "error_head")
        }
        for r in recs
    ]
    (out / "summary.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    log(f"opus saved {len(rows)}, answered {sum(r['http_status'] == 200 for r in rows)} to {out}")


def main() -> None:
    """Dispatch one command."""
    if COMMAND == "router-models":
        sweep(MODELS, router_cases(), lambda c: ROUTER_QUESTIONS, RUN / "router" / "models")
    elif COMMAND == "router-opus":
        asyncio.run(opus_run(router_cases(), RUN / "router" / "opus"))
    elif COMMAND == "router-opus-repeat":
        cases = router_cases()
        asyncio.run(opus_run(cases[::10], RUN / "router" / "opus_repeat"))  # every 10th turn: a fixed 10% slice
    elif COMMAND in ("solar", "gate"):
        sys.argv = [sys.argv[0], str(WORKDIR)]  # phase1_reviewed_sweep reads argv at import; default mode
        import phase1_reviewed_sweep as P1

        if COMMAND == "solar":
            cases = solar_cases("phase1_reviewed_20261026T101058Z", "whole-day") + solar_cases(
                "phase1_reviewed_20261026T101103Z", "whole-day-bg"
            )
            sweep(["D-P/solar-decide", "D-P/solar-decide-flash"], cases, lambda c: P1.QUESTIONS, RUN / "solar")
        else:
            sweep(MODELS, gate_cases(), lambda c: P1.QUESTIONS, RUN / "gate")
    elif COMMAND == "solar-control":
        # Control for the Solar whole-day result (added after it, 2026-11-12): the seven stretches the owner called
        # neutral (b0062, b0118, b0141, b0180, b0230, b0276, b0592), built by phase1_reviewed_sweep.build_case in the
        # same whole-day mode (argv[4]: "whole-day" or "whole-day-bg"), so a Solar lean toward "tense" would show.
        mode = sys.argv[4]
        sys.argv = [sys.argv[0], str(WORKDIR), mode]
        import phase1_reviewed_sweep as P1

        neutral = {
            "c2024-b0062",
            "c2024-b0118",
            "c2024-b0141",
            "c2024-b0180",
            "c2024-b0230",
            "c2024-b0276",
            "c2024-b0592",
        }
        streams = P1.load_bouts()
        items = json.loads((WORKDIR / "prompts" / "h2h_items_v2.json").read_text(encoding="utf-8"))
        cases = []
        for it in items:
            cid = it.get("id") or it["bout_id"]
            if cid in neutral and it["source"] == "c2024":
                c = P1.build_case(it, streams[it["source"]])
                cases.append({"case": f"{cid}__{mode}", "group": "owner-neutral control", "state": c["state"]})
        sweep(["D-P/solar-decide", "D-P/solar-decide-flash"], cases, lambda c: P1.QUESTIONS, RUN / "solar_control")
    else:
        raise SystemExit(f"unknown command {COMMAND}")


if __name__ == "__main__":
    main()
