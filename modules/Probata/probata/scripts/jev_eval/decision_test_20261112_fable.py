"""Fable spot check of the Opus reference labels from the 2026-11-12 decision-model test.

Byline: Claude Code · Sonnet 5.5 · 2026-11-12. Requested by the owner 2026-11-12 17:33 ("Have fable spot check opus"),
sample size set 17:34 ("Start at 30 random ones"). Record: docs/receipts/jev-eval/RUNLOG.md.

Runs on the ovh-files devbox from the jev-eval work dir (case text never leaves it):
    python decision_test_20261112_fable.py <workdir> decision_test_20261112 <command>
Commands:
- ``select``: router sample = 30 of the 150 turns, drawn purely at random (seed ROUTER_SEED, no stratification);
  extraction sample = 15 of the 50 Clairic turns: every turn where the Opus extraction found an event date, then
  seeded random fill (seed CLAIRIC_SEED). Writes router/fable/ids.json (turn IDs only).
- ``router`` / ``extract``: Claude Fable 5.2 answers the same six questions / extracts the same eight fields.
It REUSES the Opus code paths (decision_test_20261112.opus_run and decision_test_20261112_clairic.opus_one): same system
prompt, same per-turn input, same schema and parsing; only the model id is swapped by wrapping ClaudeAgentOptions.
Billing: Claude Agent SDK on the owner's subscription (token from the environment), 4 calls at a time.
"""

from __future__ import annotations

import asyncio
import json
import random
import sys

import claude_agent_sdk
import decision_test_20261112 as D
import decision_test_20261112_clairic as C

MODEL = "claude-fable-5-2"
ROUTER_SEED = 20261117
CLAIRIC_SEED = 20261118
N_ROUTER, N_EXTRACT = 30, 15

_Orig = claude_agent_sdk.ClaudeAgentOptions


def _opts(*a, **kw):
    """ClaudeAgentOptions with the model replaced; everything else exactly as the Opus path passes it."""
    kw["model"] = MODEL
    return _Orig(*a, **kw)


claude_agent_sdk.ClaudeAgentOptions = _opts  # the Opus functions import it at call time

OUT = D.RUN / "router" / "fable"
OUT_X = D.RUN / "router" / "fable_extract"


def select() -> None:
    """Pick the two samples; write IDs only."""
    all_ids = [c["case"] for c in D.router_cases()]
    router = random.Random(ROUTER_SEED).sample(all_ids, N_ROUTER)
    opus_x = {r["case"]: r for r in json.loads((D.RUN / "router" / "clairic_opus" / "summary.json").read_text())}
    ids = json.loads((D.RUN / "router" / "clairic" / "ids.json").read_text())["turn_ids"]
    dated = [i for i in ids if (opus_x[i].get("fields") or {}).get("event_date")]
    rest = [i for i in ids if i not in dated]
    fill = random.Random(CLAIRIC_SEED).sample(rest, N_EXTRACT - len(dated))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ids.json").write_text(
        json.dumps(
            {
                "router_seed": ROUTER_SEED,
                "router_turn_ids": router,
                "clairic_seed": CLAIRIC_SEED,
                "extract_turn_ids": dated + fill,
                "extract_opus_dated": len(dated),
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    D.log(f"fable select: {len(router)} router turns, {len(dated)} dated + {len(fill)} random extraction turns")


def _ids() -> dict:
    return json.loads((OUT / "ids.json").read_text(encoding="utf-8"))


def _relabel(out) -> None:
    """The reused Opus code stamps its own model id in the record; set the real one."""
    for p in out.glob("*.json"):
        if p.name in ("summary.json", "ids.json"):
            continue
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("model") != MODEL:
            r["model"] = MODEL
            p.write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")


def router() -> None:
    """Fable on the random 30 router turns."""
    want = set(_ids()["router_turn_ids"])
    cases = [c for c in D.router_cases() if c["case"] in want]
    asyncio.run(D.opus_run(cases, OUT))
    _relabel(OUT)


async def _extract() -> None:
    OUT_X.mkdir(parents=True, exist_ok=True)
    want = _ids()["extract_turn_ids"]
    by = {c["case"]: c for c in C.selected_cases()}
    sem = asyncio.Semaphore(4)
    recs = await asyncio.gather(*(C.opus_one(by[i], sem, OUT_X) for i in want))
    (OUT_X / "summary.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False), encoding="utf-8")
    D.log(f"fable extraction saved {len(recs)}, answered {sum(r['http_status'] == 200 for r in recs)}")


def extract() -> None:
    """Fable on the 15 extraction turns."""
    asyncio.run(_extract())
    _relabel(OUT_X)


if __name__ == "__main__":
    {"select": select, "router": router, "extract": extract}[sys.argv[3]]()
