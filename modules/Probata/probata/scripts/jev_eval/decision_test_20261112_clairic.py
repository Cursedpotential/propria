"""Clairic field extraction on ~50 real AI-chat turns, with an Opus extraction of the same fields as the reference.

Byline: Claude Code · Opus 5.5 · 2026-11-12. Owner approved testing Clairic (relayed by the parent session on
2026-11-12; probe receipt docs/receipts/2026-11-12-clairic-extractions-probe.md). Part of the decision-model test,
record docs/receipts/jev-eval/RUNLOG.md (2026-11-12).

Runs on the ovh-files devbox:  python decision_test_20261112_clairic.py <workdir> <stamp> <command>
- ``select``: picks the turns from the router sample using the Opus router labels (raw/<stamp>/router/opus): up to 20
  Opus says hold a dated event, up to 15 that hold a created work, then other turns to 50 (fixed seed). Writes
  router/clairic/ids.json (turn IDs only).
- ``clairic``: OpenRouter ``/api/alpha/extractions`` directly (Clairic is not routable through LiteLLM; D-P/clairic
  goes to chat/completions), model ``cloudflare/clairic``, key OPENROUTER_API_KEY from the environment (env file, never
  printed). State = the router state rendered as plain text. Writes one record per turn and summary.json.
- ``opus``: Claude Opus 5.5 (Agent SDK, owner's token) extracts the same eight fields from the same text: the
  reference. Writes router/clairic_opus/.
Field definitions are Claude's wording for this test. Resumable; failures are recorded, never hidden.
"""

from __future__ import annotations

import asyncio
import datetime
import json
import os
import pathlib
import random
import sys
import time
import urllib.error
import urllib.request

import decision_test_20261112 as D

URL = "https://openrouter.ai/api/alpha/extractions"
MODEL = "cloudflare/clairic"
N_TARGET, N_DATED, N_WORK = 50, 20, 15
FIELDS = {
    "event_date": {
        "type": "date",
        "instructions": "The date of the main real-world event the turn describes (when it "
        "happened or will happen), not the date of the chat. Null if no event date is stated.",
    },
    "event_time": {"type": "text", "instructions": "The time of day of that event, if stated. Null otherwise."},
    "people": {
        "type": "list",
        "items": "text",
        "instructions": "Names of real people mentioned in the turn (not the AI assistant). Empty if none.",
    },
    "places": {
        "type": "list",
        "items": "text",
        "instructions": "Named places: cities, courts, addresses, businesses, schools. Empty if none.",
    },
    "amounts": {
        "type": "list",
        "items": "number",
        "instructions": "Money amounts stated in the turn, as numbers. Empty if none.",
    },
    "created_work_title": {
        "type": "text",
        "instructions": "Title, heading or subject line of a drafted document or "
        "message in the turn (a letter, motion, email, declaration, post). Null if none.",
    },
    "created_work_kind": {
        "type": "text",
        "instructions": "What kind of drafted work the turn contains, in one or two "
        "words (letter, motion, email, declaration, text message, post, script). Null if none.",
    },
    "created_work_date": {
        "type": "date",
        "instructions": "The date written on or for that drafted work. Null if none.",
    },
}


def selected_cases() -> list[dict]:
    """The router cases whose IDs are in router/clairic/ids.json, in that order."""
    ids = json.loads((D.RUN / "router" / "clairic" / "ids.json").read_text(encoding="utf-8"))["turn_ids"]
    by = {c["case"]: c for c in D.router_cases()}
    return [by[i] for i in ids]


def select() -> None:
    """Pick the ~50 turns from the Opus router labels; write ids.json (IDs and why, no text)."""
    opus = {
        r["case"]: r["values"]
        for r in json.loads((D.RUN / "router" / "opus" / "summary.json").read_text())
        if r["http_status"] == 200
    }
    rng = random.Random(20261112)
    ids = sorted(opus)
    rng.shuffle(ids)
    dated = [i for i in ids if opus[i].get("q_dated_event")][:N_DATED]
    work = [i for i in ids if opus[i].get("q_created_work") and i not in dated][:N_WORK]
    rest = [i for i in ids if i not in dated and i not in work][: N_TARGET - len(dated) - len(work)]
    out = D.RUN / "router" / "clairic"
    out.mkdir(parents=True, exist_ok=True)
    (out / "ids.json").write_text(
        json.dumps(
            {"turn_ids": dated + work + rest, "dated": len(dated), "created_work": len(work), "other": len(rest)},
            indent=1,
        ),
        encoding="utf-8",
    )
    D.log(f"clairic selection: {len(dated)} dated, {len(work)} created work, {len(rest)} other")


def clairic() -> None:
    """Ask Clairic for the eight fields on every selected turn; one record each plus summary.json."""
    key = os.environ["OPENROUTER_API_KEY"].strip().strip("\"'")
    out = D.RUN / "router" / "clairic"
    cases = selected_cases()
    D.log(
        f"ESTIMATE clairic: {len(cases)} calls, ~$0.0001-0.0005 each from the 11-12 probe ($0.000066 for a short "
        "state), under $0.05 total"
    )
    rows, spent = [], 0.0
    for c in cases:
        path = out / f"{c['case']}.json"
        if path.exists() and json.loads(path.read_text()).get("http_status") == 200:
            rec = json.loads(path.read_text())
        else:
            body = {"model": MODEL, "state": D.text_state(c["state"]), "fields": FIELDS}
            attempts = []
            for wait in (0, *D.BACKOFF):
                time.sleep(wait)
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
                attempts.append(
                    {"http_status": status, "latency_ms": round((time.monotonic() - t0) * 1000), "response_raw": raw}
                )
                if status not in D.RETRY_STATUS:
                    break
            final = attempts[-1]
            parsed = {}
            if final["http_status"] == 200:
                try:
                    parsed = json.loads(final["response_raw"])
                except ValueError:
                    parsed = {}
            usage = parsed.get("usage") or {}
            rec = {
                "model": MODEL,
                "case": c["case"],
                "group": c["group"],
                "route": "openrouter-direct /api/alpha/extractions",
                "request": body,
                "attempts": attempts,
                "http_status": final["http_status"],
                "latency_ms": final["latency_ms"],
                "served_model": parsed.get("model"),
                "usage": usage,
                "cost_usd": float(usage.get("cost") or 0),
                "answers": parsed.get("answers"),
                "error_head": None if parsed.get("answers") else final["response_raw"][:300],
                "request_ts": datetime.datetime.now(datetime.UTC).isoformat(),
            }
            path.write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
        spent += rec.get("cost_usd") or 0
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
                    "cost_usd",
                    "answers",
                    "error_head",
                )
            }
        )
        if spent > 1.0:
            D.log(f"clairic cost ${spent:.4f} over its $1 share of the cap; stopping")
            break
    (out / "summary.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    D.log(
        f"clairic saved {len(rows)}; failed {sum(r['http_status'] != 200 or not r['answers'] for r in rows)}; "
        f"${spent:.4f}"
    )


def nullable(t: str) -> dict:
    """JSON-schema type that is the given type or null."""
    return {"type": [t, "null"]}


OPUS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": list(FIELDS),
    "properties": {
        "event_date": nullable("string"),
        "event_time": nullable("string"),
        "people": {"type": "array", "items": {"type": "string"}},
        "places": {"type": "array", "items": {"type": "string"}},
        "amounts": {"type": "array", "items": {"type": "number"}},
        "created_work_title": nullable("string"),
        "created_work_kind": nullable("string"),
        "created_work_date": nullable("string"),
    },
}
OPUS_SYSTEM = (
    "You extract fields from one turn of a conversation between a person and an AI assistant. The state holds "
    "`conversation_title`, `user` and `assistant` (long texts cut and marked [cut]). Fill each field exactly as its "
    "instructions say, using only what the turn states; never guess. Dates as YYYY-MM-DD (YYYY-MM or YYYY when only "
    "that is stated); times as written; names and places as written; amounts as plain numbers. Use null or an empty "
    "list when the turn does not state it."
)


async def opus_one(c: dict, sem: asyncio.Semaphore, out: pathlib.Path) -> dict:
    """Opus extraction of the eight fields for one turn; record written to out."""
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    path = out / f"{c['case']}.json"
    if path.exists() and json.loads(path.read_text()).get("http_status") == 200:
        return json.loads(path.read_text())
    prompt = (
        "STATE:\n"
        + json.dumps(c["state"], ensure_ascii=False, indent=1)
        + "\n\nFIELDS:\n"
        + json.dumps(FIELDS, ensure_ascii=False, indent=1)
    )
    opts = ClaudeAgentOptions(
        model="claude-opus-5-5",
        system_prompt=OPUS_SYSTEM,
        tools=[],
        allowed_tools=[],
        setting_sources=[],
        max_turns=4,
        output_format={"type": "json_schema", "schema": OPUS_SCHEMA},
    )
    async with sem:
        t0, res, err = time.monotonic(), None, None
        try:
            async for m in query(prompt=prompt, options=opts):
                if isinstance(m, ResultMessage):
                    res = m
        except Exception as e:  # noqa: BLE001 - recorded, never hidden
            err = f"{type(e).__name__}: {e}"[:300]
    so = res.structured_output if res is not None and res.subtype == "success" else None
    rec = {
        "model": "claude-opus-5-5",
        "case": c["case"],
        "http_status": 200 if so else 0,
        "latency_ms": round((time.monotonic() - t0) * 1000),
        "fields": so,
        "cost_usd": getattr(res, "total_cost_usd", None),
        "error_head": None if so else (err or str(getattr(res, "result", ""))[:300]),
        "system": OPUS_SYSTEM,
    }
    path.write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    return rec


async def opus() -> None:
    """Opus reference extraction for every selected turn, 4 at a time; summary.json."""
    out = D.RUN / "router" / "clairic_opus"
    out.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(4)
    recs = await asyncio.gather(*(opus_one(c, sem, out) for c in selected_cases()))
    (out / "summary.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False), encoding="utf-8")
    D.log(f"clairic opus reference saved {len(recs)}, answered {sum(r['http_status'] == 200 for r in recs)}")


if __name__ == "__main__":
    cmd = sys.argv[3]
    {"select": select, "clairic": clairic, "opus": lambda: asyncio.run(opus())}[cmd]()
