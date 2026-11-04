"""Phase 1 sweep: run the owner's decision-model shortlist on the 35 stretches he reviewed or that Opus marked hostile.

Byline: Claude Code · Opus 5.5 · 2026-10-26. Owner 10-26: "run the shortlist (Jev, Span-02, Span-01, d1-ultra, Luna, Clef,
Mercury, Microsoft, Classify-1) on the 35 stretches I already reviewed, with my notes as the reference, and reword the
blocks-time question first." Record: docs/receipts/jev-eval/RUNLOG.md (2026-10-26).

Inputs (on ovh-files, run from the jev-eval work dir so the relative bout paths resolve):
- prompts/h2h_items_v2.json (35 items: 24 with the owner's review notes, 10 hostile stretches picked from Opus's tone
  pass, 1 Messenger stretch) and bouts/c2024_bouts_v2.jsonl, bouts/f2024_bouts_v1.jsonl (message text; never in git).
- argv[1] = work dir. argv[2] optional "t6" adds the phase0 pickup stretch as a check of the reworded blocks-time question.
- The LiteLLM gateway key, through phase0_decisions_sweep.read_key (root-only env file, regex-parsed, never printed).
Outputs: raw/phase1_reviewed_<stamp>/ with one raw record per model x item (request, verbatim response, status,
latency), cases.json (the states sent) and summary.json. Score with score_phase1_reviewed.py.
Side effects: about 9 x 35 LiteLLM-routed OpenRouter calls (input tokens billed only). At most 6 in flight.
State: {"stretch": [...], "context_before": [...], "context_after": [...]}, stretch first, because Cloudflare Clef reads
only the first ~2K tokens of text state. Span-01 and Classify-1 get the same content as plain text, and Span-01 is asked
only the yes/no questions it accepts (both limits found in Phase 0).
Pick this over phase0_decisions_sweep.py when the reference is the owner's reviewed stretches.
"""

import concurrent.futures
import datetime
import json
import pathlib
import re
import sys

import phase0_decisions_sweep as P0

WORKDIR = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/data/probata/volumes/devbox/home/jev-eval")
MODE = sys.argv[2] if len(sys.argv) > 2 else ""
WITH_T6 = MODE == "t6"
# "background-v2": only the owner's 24 reviewed 2024 stretches, with BACKGROUND_V2 added to the state.
# "whole-day" / "whole-day-bg" (owner 10-26): only the six stretches every model read against his call, with every
# message of the stretch's day as context instead of 10 either side; "-bg" adds BACKGROUND_V2 too.
WHOLE_DAY = MODE in ("whole-day", "whole-day-bg")
# "conversation" / "conversation-bg" (owner 10-26, after "you pick out 2 neutral messages out of the middle of an
# argument"): the unit is the whole conversation Opus found around each reviewed bout (phase2_day_split.py, prompt v3),
# i.e. every episode that overlaps the bout, contiguous; the rest of that day is the context. All 24 reviewed bouts.
CONVERSATION = MODE in ("conversation", "conversation-bg")
WITH_BACKGROUND = MODE in ("background-v2", "whole-day-bg", "conversation-bg")
DISPUTED = {"c2024-b0084", "c2024-b0085", "c2024-b0140", "c2024-b0179", "c2024-b0181", "c2024-b0211"}
QUESTION_SET = ("phase1-reviewed-v2" + ("+whole-day" if WHOLE_DAY else "") + ("+conversation-v3" if CONVERSATION else "")
                + ("+background-v2" if WITH_BACKGROUND else ""))
# Approved by the owner 2026-10-26: his account of the history, attributed to him, names and years from him
# ("adam in 21 and 22 and 23, mikey in 23, jake in 24, dennis in 20 and 24, farah throughout the entire relationship").
# Later events (2025-26) are left out so the 2024 messages are read as lived, not in hindsight.
BACKGROUND_V2 = (
    "Matt and Katrina are the parents of a daughter born around January 2020. They have been together and apart more "
    "than once since about 2019. In 2024 they lived together for stretches and split household bills (rent, utilities, "
    "internet). Money, housing, work, moving and family members come up often. "
    "Matt's account of the history: Katrina has been unfaithful and had other relationships while they were together: "
    "Dennis (2020 and 2024), Adam (2021 to 2023), Mikey (2023), Jake (2024), and Farah throughout. She drinks, and her "
    "behaviour is worse when she does. She demeans, insults and isolates him. He describes the abuse as going both ways. "
    "Jealousy runs through their arguments; Katrina often accuses Matt over his friend Kristen. Both have accused the "
    "other of physical aggression. At times one of them blocked the other's number, and there were periods when one "
    "parent could not reach the other or see their daughter. "
    "These messages are from Katrina's phone, 2024. Read both people the same way. Use this background only to "
    "understand what the messages refer to, and judge only what the messages show."
)
CONTEXT = 10  # messages of context on each side of the stretch
MODELS = [
    "~typesafe/jev-latest", "respan/span-02", "respan/span-01", "liquid/d1-ultra", "openai/gpt-6-luna-decisions",
    "cloudflare/clef", "inception/mercury-decide", "microsoft/microsoft-decision-1", "scaledown/classify-1",
]
if WHOLE_DAY:  # the top four on the owner's calls in the +-10 runs
    MODELS = ["cloudflare/clef", "inception/mercury-decide", "liquid/d1-ultra", "respan/span-02"]
BOUT_FILES = {"c2024": "bouts/c2024_bouts_v2.jsonl", "f2024": "bouts/f2024_bouts_v1.jsonl"}

noul = P0.noul
K = "the messages in `stretch` whose sender is Katrina"
M = "the messages in `stretch` whose sender is Matt"

QUESTIONS = {
    # Whole stretch, both people. These carry the owner's tone calls.
    "s_tension": noul("Is there friction, attitude, irritation, complaint or hostility between Matt and Katrina in `stretch`?",
                      "Some friction, attitude, irritation or hostility shows", "The exchange is calm, ordinary or warm throughout"),
    "s_hostile": noul("Do Matt or Katrina insult, curse at, or show contempt for each other in `stretch`?",
                      "Insults, cursing at the other person, or contempt", "No insults, cursing at each other, or contempt"),
    "s_tone": {
        "type": "choice",
        "instructions": "What is the overall tone of `stretch`?",
        "criteria": {
            "affectionate": "loving, flirtatious or tender", "friendly": "light, kind or playful",
            "neutral": "ordinary information or logistics", "tense": "irritation, attitude, friction or a strained exchange",
            "hostile": "insults, cursing at each other, contempt or a fight", "distressed": "upset, hurt, pleading or hopeless",
        },
    },
    "s_tension_level": {
        "type": "score",
        "instructions": "Which situation best describes how Matt and Katrina are treating each other in `stretch`?",
        "criteria": [
            "Warm: affectionate, kind or playful",
            "Ordinary: neutral information, plans or logistics",
            "Tense: irritation, attitude, complaints or a strained exchange, with no insults",
            "Hostile: insults, cursing at each other, contempt or a fight",
        ],
    },
    "who_escalates": {
        "type": "choice",
        "instructions": "Reading `context_before`, `stretch` and `context_after` as one conversation, who starts or "
                        "escalates the conflict in it?",
        "criteria": {"katrina": "Katrina starts or escalates it", "matt": "Matt starts or escalates it",
                     "both": "both escalate it", "no_conflict": "there is no conflict"},
    },
    # Katrina's behaviours (the Phase 0 set, now pointed at `stretch`; blocks-time reworded).
    "k_insult": noul(f"In {K}, does she insult, name-call, mock or demean Matt?",
                     "She calls Matt names or speaks of him with contempt", "No insult or contempt aimed at Matt"),
    "k_profanity_at_matt": noul(f"In {K}, does she curse at Matt (profanity aimed at him, not just used in passing)?",
                                "Profanity is directed at Matt", "No profanity aimed at Matt"),
    "k_threat": noul(f"In {K}, does she threaten or try to intimidate Matt (harm, police, court, exposure, taking the child)?",
                     "A threat or intimidation is present", "No threat or intimidation"),
    "k_child_leverage": noul(f"In {K}, does she use the child, or Matt's access to the child, as leverage or a bargaining chip?",
                             "The child or access is used to pressure Matt", "The child is not used as leverage"),
    "k_blocks_time": noul(
        f"In {K}, does she refuse, cancel, cut short or delay Matt's time with the child, or make that time depend on "
        "something he must do, pay or accept?",
        "She withholds or limits his time with the child, or attaches a demand to it",
        "His time with the child is not withheld or tied to a demand; practical uncertainty about her own plans "
        "(gas, timing, traffic) does not count"),
    "k_blame_shift": noul(f"In {K}, does she put the blame on Matt for a problem she caused or shares?",
                          "Responsibility is pushed onto Matt", "No shifting of blame"),
    "k_denies_rewrites": noul(f"In {K}, does she deny or recast something that happened earlier in the conversation?",
                              "She contradicts or reinterprets an earlier event", "No denial or reframing of past events"),
    "k_third_party_hostility": noul(f"In {K}, is she hostile toward someone other than Matt and the child?",
                                    "Hostility is aimed at another person", "No hostility toward anyone else"),
    "k_self_distress": noul(f"In {K}, does she express her own distress, low self-worth or hopelessness?",
                            "She describes her own pain, worthlessness or hopelessness", "No self-directed distress"),
    "k_stonewall": noul(f"In {K}, does she refuse to engage, end the conversation abruptly, or ignore what Matt asked?",
                        "She shuts the exchange down or ignores him", "She engages with what Matt says"),
    "k_cooperative": noul(f"In {K}, is she cooperative, flexible, warm or appreciative toward Matt?",
                          "A cooperative or warm act toward Matt", "No cooperative or warm act"),
    # Matt, read the same way.
    "m_hostile": noul(f"In {M}, does he insult, curse at or threaten Katrina?",
                      "Matt is hostile toward Katrina herself",
                      "Matt is not hostile toward Katrina; upset aimed at someone else does not count"),
    "m_cooperative": noul(f"In {M}, is he cooperative, flexible, warm or appreciative toward Katrina?",
                          "A cooperative or warm act toward Katrina", "No cooperative or warm act"),
}


def load_bouts() -> dict:
    """Return {source: (bouts by id, flat message stream in time order)}; same ordering as items_h2h.load_bouts."""
    out = {}
    for src, path in BOUT_FILES.items():
        bouts = [json.loads(x) for x in (WORKDIR / path).read_text(encoding="utf-8").split("\n") if x.strip()]
        bouts.sort(key=lambda b: b["start_local"])
        flat = [(b["bout_id"], b["day"], m) for b in bouts for m in b["messages"]]
        out[src] = flat
    return out


def msg(day: str, m: dict, i: int) -> dict:
    """One message as sent to the models: index, sender, local date-time and text (attachments marked, never invented)."""
    text = (m.get("text") or "").strip() or ("(attachment)" if m.get("attachment") else "(empty)")
    return {"i": i, "sender": m["who"], "ts": f"{day} {m['ts_local']}", "text": text}


def build_case(item: dict, flat: list) -> dict:
    """Cut the reviewed stretch (the whole bout, or its focus range) plus CONTEXT messages each side."""
    idx = [k for k, (bid, _, _) in enumerate(flat) if bid == item["bout_id"]]
    if item.get("focus_i"):
        idx = idx[item["focus_i"][0]:item["focus_i"][1] + 1]
    lo, hi = idx[0], idx[-1] + 1
    conv = None
    if CONVERSATION:
        lo, hi, conv = conversation_bounds(flat, lo, hi)
    if WHOLE_DAY or CONVERSATION:  # every message of the stretch's (first) day, before and after it
        day = flat[lo][1]
        b0 = lo
        while b0 > 0 and flat[b0 - 1][1] == day:
            b0 -= 1
        a1 = hi
        while a1 < len(flat) and flat[a1][1] == day:
            a1 += 1
    else:
        b0, a1 = max(0, lo - CONTEXT), min(len(flat), hi + CONTEXT)
    before = [msg(flat[k][1], flat[k][2], k - lo) for k in range(b0, lo)]
    stretch = [msg(flat[k][1], flat[k][2], k - lo) for k in range(lo, hi)]
    after = [msg(flat[k][1], flat[k][2], k - lo) for k in range(hi, a1)]
    state = {"stretch": stretch, "context_before": before, "context_after": after}
    if WITH_BACKGROUND:
        state["background"] = BACKGROUND_V2  # after the stretch, so Clef's ~2K-token read still covers the stretch
    return {"case": item.get("id") or item["bout_id"], "group": item.get("group"), "why": item.get("why"),
            "n_stretch": len(stretch), "conversation": conv, "state": state, "questions": QUESTIONS}


def conversation_bounds(flat: list, lo: int, hi: int) -> tuple[int, int, dict]:
    """Widen [lo, hi) (stream indices of a reviewed bout) to every Opus v3 episode of that day overlapping it.

    Reads raw/day_splits_v3/<day>.json; episode from_i/to_i index the day's messages in stream order. Returns the new
    stream bounds and a note of the episodes used (topics, sizes). Raises if the day has no ok split.
    """
    day = flat[lo][1]
    d0 = lo
    while d0 > 0 and flat[d0 - 1][1] == day:
        d0 -= 1
    split = json.loads((WORKDIR / "raw" / "day_splits_v3" / f"{day}.json").read_text(encoding="utf-8"))
    if not split.get("ok"):
        raise RuntimeError(f"no ok conversation split for {day}")
    a, b = lo - d0, hi - 1 - d0  # bout's first and last message, as day indices
    eps = [e for e in split["output"]["episodes"] if e["from_i"] <= b and e["to_i"] >= a]
    c0, c1 = min(e["from_i"] for e in eps), max(e["to_i"] for e in eps)
    note = {"day": day, "bout_day_range": [a, b], "conversation_day_range": [c0, c1],
            "episodes": [{"from_i": e["from_i"], "to_i": e["to_i"], "topic": e.get("topic")} for e in eps]}
    return d0 + c0, d0 + c1 + 1, note


def as_text_state(state: dict) -> str:
    """Plain-text rendering for string-state models, keeping the `stretch` / context names the questions point at."""
    def block(name: str, rows: list) -> str:
        return name + ":\n" + "\n".join(f"{m['i']}. {m['sender']} [{m['ts']}]: {m['text']}" for m in rows)
    text = "\n\n".join(block(n, state[n]) for n in ("stretch", "context_before", "context_after") if state[n])
    return text + ("\n\nbackground:\n" + state["background"] if state.get("background") else "")


def run_one(key: str, model: str, case: dict) -> dict:
    """Ask one model through LiteLLM System One; keep the upstream ID and raw response."""
    state, questions = case["state"], case["questions"]
    if model in P0.STRING_STATE_MODELS:
        state = as_text_state(state) if "stretch" in state else P0.as_text_state(state)
    if model in P0.NOUL_ONLY_MODELS:
        questions = {q: v for q, v in questions.items() if v["type"] == "noul"}
    body = {"model": model, "state": state, "questions": questions}
    attempts = []
    for route in P0.ROUTES:
        status, raw, ms = P0.post(key, route, body)
        attempts.append({"route": route, "http_status": status, "latency_ms": ms, "response_raw": raw})
        if status == 200:
            break
    final = attempts[-1]
    answers, meta = P0.answers_of(final["response_raw"]) if final["http_status"] == 200 else (None, {})
    flat = {}
    for qid, a in (answers or {}).items():
        if isinstance(a, dict):
            flat[qid] = a.get("noul", a.get("score", a.get("choice")))
            if "choice" in a:
                flat[qid + "_conf"] = a.get("confidence")
    return {"request_ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "provider": "litellm/openrouter", "upstream_provider": "openrouter",
            "model": model, "gateway_model": P0.gateway_model(model), "case": case["case"], "group": case.get("group"), "question_set_version": QUESTION_SET,
            "request": body, "attempts": attempts, "route_used": final["route"], "http_status": final["http_status"],
            "latency_ms": final["latency_ms"], "missing": sorted(set(questions) - set(answers or {})), "values": flat,
            **meta, "error_head": None if answers else final["response_raw"][:300]}


def main() -> None:
    """Build the 35 cases (plus t6 if asked), run every shortlisted model on each, write raw records and a summary."""
    key = P0.read_key()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = WORKDIR / "raw" / f"phase1_reviewed_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    streams = load_bouts()
    items = json.loads((WORKDIR / "prompts" / "h2h_items_v2.json").read_text(encoding="utf-8"))
    if WITH_BACKGROUND or WHOLE_DAY or CONVERSATION:
        items = [it for it in items if it.get("group") == "reviewed" and it["source"] == "c2024"]
    if WHOLE_DAY:
        items = [it for it in items if (it.get("id") or it["bout_id"]) in DISPUTED]
    cases = [build_case(it, streams[it["source"]]) for it in items]
    if WITH_T6:
        seed = next(s for s in P0.TEXT_SEEDS if s["case"] == "t6_pickup_logistics")
        t6 = P0.text_case(seed)
        conv = t6["state"]["conversation"]
        cases.append({"case": "t6_pickup_logistics", "group": "wording check", "why": seed["kind"], "n_stretch": len(conv),
                      "state": {"stretch": conv, "context_before": [], "context_after": []}, "questions": QUESTIONS})
    (out / "cases.json").write_text(json.dumps([{k: v for k, v in c.items() if k != "questions"} for c in cases],
                                               indent=1), encoding="utf-8")
    print("cases:", len(cases), "stretch sizes:", [c["n_stretch"] for c in cases], flush=True)
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for rec in pool.map(lambda j: run_one(key, *j), [(m, c) for m in MODELS for c in cases]):
            name = re.sub(r"[^A-Za-z0-9._-]", "_", f"{rec['model']}__{rec['case']}")
            (out / f"{name}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
            rows.append({k: rec.get(k) for k in ("model", "case", "group", "route_used", "http_status", "latency_ms",
                                                 "served_model", "usage", "missing", "values", "error_head")})
    (out / "summary.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(f"saved {len(rows)} records to {out}", flush=True)


if __name__ == "__main__":
    main()
