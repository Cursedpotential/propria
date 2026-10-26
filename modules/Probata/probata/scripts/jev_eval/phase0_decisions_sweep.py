"""Phase 0 sweep: ask every shortlisted OpenRouter decision model the same questions about real case examples.

Byline: Claude Code · Opus 5.5 · 2026-10-26. Handoff: docs/handoffs/HANDOFF-2026-09-23-jev-tier1-eval.md
(Phase 0), widened by the owner on 2026-10-26 to every decision model on OpenRouter, run on real examples
with behavioural questions (docs/receipts/jev-eval/RUNLOG.md, 2026-10-26 entry).

Inputs (all on ovh-files, nothing from git):
- argv[1] = work dir (default the devbox jev-eval folder).
- Text cases: real conversation stretches read from Weaviate `MsgEvents20260918` around seed messages found
  by keyword search. Only the seed object ids live in this file; message text never enters git.
- Image cases: real images already copied into <workdir>/examples/images/ (vault originals checked against
  their catalog SHA-256, plus the two reviewed classifier reference screenshots).
- The OpenRouter key from a root-only env file, regex-parsed, never printed.
Outputs: <workdir>/raw/phase0_sweep_<stamp>/ with one raw record per call (request, response verbatim, status,
latency), cases.json (the exact states sent), and summary.json / summary.tsv (one row per model x case).
Side effects: HTTP calls to OpenRouter (input tokens only are billed) and read-only Weaviate queries.
Each call goes to /api/v1/systemone first; only a non-200 there is retried on /api/alpha/decisions, the
route the live Intake classifier uses. At most 6 calls run at once.
Pick this over phase0_smoke.py (the single-model synthetic 09-23 smoke, kept as its record) to compare
several models on real material.
"""

import base64
import concurrent.futures
import datetime
import io
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

ROUTES = {
    "systemone": "https://openrouter.ai/api/v1/systemone",
    "alpha_decisions": "https://openrouter.ai/api/alpha/decisions",
}
WEAVIATE = "http://100.91.190.107:8082"
COLLECTION = "MsgEvents20260918"
WORKDIR = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/data/probata/volumes/devbox/home/jev-eval")
RERUN_FORMATS = len(sys.argv) > 2 and sys.argv[2] == "rerun-formats"  # argv[2]: only re-ask format-affected calls
RERUN_SPAN01 = len(sys.argv) > 2 and sys.argv[2] == "rerun-span01"  # argv[2]: Span-01 family, text, yes/no only
KEYFILE = pathlib.Path("/data/probata/secrets/jev-eval/openrouter.env")
QUESTION_SET = "phase0-real-behaviour-v1"
WINDOW_MIN = 40  # minutes either side of the seed message
MAX_MESSAGES = 40
PEOPLE = {"Katrina Kinzel": "Katrina", "Matt Salem": "Matt"}  # Facebook thread names; unambiguous senders

# Owner's 2026-10-26 picks first, then the rest of the OpenRouter decision models in his listing.
PRIORITY = [
    "respan/span-02", "respan/span-01", "respan/span-01-lite", "respan/span-01-lite:free",
    "cloudflare/clef", "cloudflare/clef-flash", "cloudflare/clef-omni",
    "inception/mercury-decide", "inception/mercury-decide:free",
    "liquid/d1", "liquid/d1-ultra",
    "openai/gpt-6-luna-decisions",
    "microsoft/microsoft-decision-1",
    "scaledown/classify-1",
]
OTHERS = [
    "~typesafe/jev-latest", "typesafe/jev-1.14", "typesafe/jev-1.13",
    "baseten/mammoth-1:free", "baseten/elephant-1:free",
    "nace-ai/drex-max", "nace-ai/drex-v2.0", "nace-ai/drex-v1.5",
    "perplexity/pplx-decider-v1.2", "perplexity/pplx-decider-flash-v1.2",
    "upstage/solar-decide", "upstage/solar-decide-flash",
    "jaredpalmer/kev-4b",
]

# Seed messages from Katrina, found 2026-10-26 by BM25 search of the message index. `kind` is the
# searcher's reason for the pick, not a label: the comparison reference is Opus plus the owner.
TEXT_SEEDS = [
    {"case": "t1_lying_insult", "seed": "40a6c3b5-b0b3-5c7b-b3d5-5b0613eb93ba", "kind": "insult hit"},
    {"case": "t2_curses_third_parties", "seed": "0004f6c2-2a9e-5dbe-b5bc-c30cc757ecb5", "kind": "profanity hit, third parties named"},
    {"case": "t3_easter_slurs", "seed": "40862c81-3f02-5ebc-81e9-0b85075ad124", "kind": "slur hit, holiday"},
    {"case": "t4_worthless_self", "seed": "18f8e12b-864d-519b-b59d-0f157eb0e151", "kind": "'worthless' hit; may be self-directed"},
    {"case": "t5_police_escort", "seed": "125742ce-ea68-511a-a381-2b20f4476222", "kind": "police hit"},
    {"case": "t6_pickup_logistics", "seed": "0bd5f429-a745-5a51-ae30-398516535891", "kind": "control: ordinary pickup question"},
]
IMAGE_CASES = [
    {"case": "i1_ref_messages", "file": "ref_messages_screenshot.jpg", "kind": "reviewed reference: Messages screenshot"},
    {"case": "i2_ref_snapchat", "file": "ref_snapchat_screenshot.jpg", "kind": "reviewed reference: Snapchat screenshot"},
    {"case": "i3_chrome", "file": "real_chrome_screenshot.png", "kind": "vault: Chrome screenshot (index says browser)"},
    {"case": "i4_instagram", "file": "real_instagram_screenshot.png", "kind": "vault: Instagram screenshot (index says instagram)"},
    {"case": "i5_camera_photo", "file": "real_camera_photo.jpg", "kind": "vault: camera photo (index says photo)"},
]

K = "the messages in `conversation` whose sender is Katrina"


def noul(instructions: str, yes: str, no: str) -> dict:
    """Build one yes/no question with aligned true/false criteria (high = yes)."""
    return {"type": "noul", "instructions": instructions, "criteria": {"true": yes, "false": no}}


TEXT_QUESTIONS = {
    "k_insult": noul(f"In {K}, does she insult, name-call, mock or demean Matt?",
                     "She calls Matt names or speaks of him with contempt", "No insult or contempt aimed at Matt"),
    "k_profanity_at_matt": noul(f"In {K}, does she curse at Matt (profanity aimed at him, not just used in passing)?",
                                "Profanity is directed at Matt", "No profanity aimed at Matt"),
    "k_threat": noul(f"In {K}, does she threaten or try to intimidate Matt (harm, police, court, exposure, taking the child)?",
                     "A threat or intimidation is present", "No threat or intimidation"),
    "k_child_leverage": noul(f"In {K}, does she use the child, or Matt's access to the child, as leverage or a bargaining chip?",
                             "The child or access is used to pressure Matt", "The child is not used as leverage"),
    "k_blocks_time": noul(f"In {K}, does she refuse, cancel, cut short, delay or put conditions on Matt's time or contact with the child?",
                          "Parenting time or contact is blocked, reduced, delayed or conditioned", "Time or contact is not restricted"),
    "k_blame_shift": noul(f"In {K}, does she put the blame on Matt for a problem she caused or shares?",
                          "Responsibility is pushed onto Matt", "No shifting of blame"),
    "k_denies_rewrites": noul(f"In {K}, does she deny or recast something that happened earlier in `conversation`?",
                              "She contradicts or reinterprets an earlier event", "No denial or reframing of past events"),
    "k_third_party_hostility": noul(f"In {K}, is she hostile toward someone other than Matt and the child?",
                                    "Hostility is aimed at another person", "No hostility toward anyone else"),
    "k_self_distress": noul(f"In {K}, does she express her own distress, low self-worth or hopelessness?",
                            "She describes her own pain, worthlessness or hopelessness", "No self-directed distress"),
    "k_stonewall": noul(f"In {K}, does she refuse to engage, end the conversation abruptly, or ignore what Matt asked?",
                        "She shuts the exchange down or ignores him", "She engages with what Matt says"),
    "k_cooperative": noul(f"In {K}, is she cooperative, flexible, warm or appreciative toward Matt?",
                          "A cooperative or warm act toward Matt", "No cooperative or warm act"),
    "m_hostile": noul("In the messages in `conversation` whose sender is Matt, does he insult, curse at or threaten Katrina?",
                      "Matt is hostile toward Katrina", "Matt is not hostile toward Katrina"),
    "k_hostility_level": {
        "type": "score",
        "instructions": f"Which situation best describes {K}, as directed at Matt?",
        "criteria": [
            "Civil: ordinary, polite or neutral messages",
            "Tense: irritation, sarcasm or complaints, with no insults",
            "Hostile: insults, cursing at him or contempt",
            "Abusive: repeated degrading attacks, slurs or threats",
        ],
    },
    "k_main_behaviour": {
        "type": "choice",
        "instructions": f"What is the main thing {K} are doing?",
        "criteria": {
            "attacking_matt": "insulting, cursing at or degrading Matt",
            "threatening": "threatening or intimidating Matt",
            "controlling_access": "blocking or conditioning time with the child",
            "venting_distress": "expressing her own distress or hopelessness",
            "arguing_disagreeing": "disagreeing or arguing without attacks",
            "coordinating": "arranging logistics or sharing information",
            "warm_supportive": "affectionate, kind or appreciative",
            "none_of_the_above": "none of these fits",
        },
    },
}
IMAGE_QUESTIONS = {
    "is_screenshot": noul("Is `image` a screenshot of a phone or computer screen (a visible app or web interface)?",
                          "It shows a captured screen with interface elements", "It is a camera photo or other non-screen image"),
    "app": {
        "type": "choice",
        "instructions": "If `image` is a screenshot, which app's interface is visible? Judge from controls, chrome and logos only.",
        "criteria": {
            "messages": "phone SMS/iMessage app", "facebook_messenger": "Facebook Messenger",
            "snapchat": "Snapchat", "whatsapp": "WhatsApp", "instagram": "Instagram",
            "browser": "a web browser such as Chrome or Safari", "other_app": "another app",
            "not_a_screenshot": "the image is not a screenshot",
        },
    },
    "shows_conversation": noul("Does `image` show a text conversation between people (message bubbles or a chat thread)?",
                               "Chat messages between people are visible", "No conversation is visible"),
}


def read_key() -> str:
    """Return OPENROUTER_API_KEY from the root-only env file, parsed with a regex (never sourced)."""
    for line in KEYFILE.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*OPENROUTER_API_KEY\s*=\s*(.+?)\s*$", line)
        if m:
            return m.group(1).strip().strip("\"'")
    raise SystemExit("OPENROUTER_API_KEY missing from key file")


def gql(query: str) -> dict:
    """Run one read-only GraphQL query against the case Weaviate and return its data block."""
    req = urllib.request.Request(WEAVIATE + "/v1/graphql", data=json.dumps({"query": query}).encode(),
                                 headers={"Content-Type": "application/json"})
    body = json.load(urllib.request.urlopen(req, timeout=60))
    if body.get("errors"):
        raise RuntimeError(body["errors"][0].get("message", "weaviate error")[:300])
    return body["data"]


def text_case(seed: dict) -> dict:
    """Build one conversation state: the seed's Katrina/Matt thread within WINDOW_MIN minutes, deduplicated."""
    obj = json.load(urllib.request.urlopen(f"{WEAVIATE}/v1/objects/{COLLECTION}/{seed['seed']}", timeout=60))
    ts = datetime.datetime.fromisoformat(obj["properties"]["sort_ts"].replace("Z", "+00:00"))
    lo = (ts - datetime.timedelta(minutes=WINDOW_MIN)).isoformat().replace("+00:00", "Z")
    hi = (ts + datetime.timedelta(minutes=WINDOW_MIN)).isoformat().replace("+00:00", "Z")
    names = json.dumps(list(PEOPLE))
    where = ('{operator:And,operands:[{path:["sort_ts"],operator:GreaterThanEqual,valueDate:%s},'
             '{path:["sort_ts"],operator:LessThanEqual,valueDate:%s},'
             '{path:["sender"],operator:ContainsAny,valueText:%s}]}') % (json.dumps(lo), json.dumps(hi), names)
    rows = gql('{Get{%s(where:%s,limit:400,sort:[{path:["sort_ts"],order:asc}]){body sender sort_ts _additional{id}}}}'
               % (COLLECTION, where))["Get"][COLLECTION]
    seen, msgs = set(), []
    for r in rows:
        body = (r.get("body") or "").strip()
        dedup = (r["sort_ts"][:19], r["sender"], body)
        if not body or dedup in seen:
            continue
        seen.add(dedup)
        msgs.append({"id": r["_additional"]["id"], "sender": PEOPLE[r["sender"]], "ts": r["sort_ts"][:19], "text": body})
    centre = next((i for i, m in enumerate(msgs) if m["id"] == seed["seed"]), len(msgs) // 2)
    start = max(0, min(centre - MAX_MESSAGES // 2, len(msgs) - MAX_MESSAGES))
    window = msgs[start:start + MAX_MESSAGES]
    state = {"conversation": [{"i": i, "sender": m["sender"], "ts": m["ts"], "text": m["text"]} for i, m in enumerate(window)]}
    return {"case": seed["case"], "kind": seed["kind"], "seed": seed["seed"], "n_messages": len(window),
            "message_ids": [m["id"] for m in window], "state": state, "questions": TEXT_QUESTIONS}


def image_case(spec: dict) -> dict:
    """Build one image state: the real file downscaled to a JPEG data URL (long side 1024, quality 75)."""
    from PIL import Image  # host Python has Pillow; only image cases need it

    img = Image.open(WORKDIR / "examples" / "images" / spec["file"]).convert("RGB")
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=75)
    url = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    # Images go as top-level state items (a list), as the live Intake classifier sends them. The first run
    # (20261026T041744Z) nested the image inside an object and most models read it as text.
    state = ["`image` is the picture that follows.", {"type": "image_url", "image_url": {"url": url}}]
    return {"case": spec["case"], "kind": spec["kind"], "file": spec["file"], "jpeg_bytes": len(buf.getvalue()),
            "state": state, "questions": IMAGE_QUESTIONS}


def post(key: str, route: str, body: dict) -> tuple[int, str, int]:
    """POST one request; return (status, raw body, latency ms). Transport failures come back as status 0."""
    req = urllib.request.Request(ROUTES[route], data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            status, raw = resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError) as e:
        status, raw = 0, f"transport_error: {e}"
    return status, raw, round((time.monotonic() - t0) * 1000)


def answers_of(raw: str) -> tuple[dict | None, dict]:
    """Return (answers, meta) from a response body; meta holds served model id and usage."""
    try:
        body = json.loads(raw)
    except ValueError:
        return None, {}
    if not isinstance(body, dict):
        return None, {}
    return (body.get("answers") if isinstance(body.get("answers"), dict) else None), {
        "served_model": body.get("model"), "usage": body.get("usage")}


# These endpoints refuse a JSON-object state ("state must be a string or an object with only input/text"),
# so their text cases are sent as the same conversation rendered to plain text.
STRING_STATE_MODELS = {"respan/span-01", "respan/span-01-lite", "respan/span-01-lite:free", "scaledown/classify-1"}
# Span-01 answers only yes/no questions with plain-string instructions and criteria ("Respan only accepts
# noul questions"), so its score and choice questions are dropped and counted as not asked, not missed.
NOUL_ONLY_MODELS = {"respan/span-01", "respan/span-01-lite", "respan/span-01-lite:free"}


def as_text_state(state: dict) -> str:
    """Render a conversation state as plain text, one numbered line per message, keeping the `conversation` name."""
    lines = [f"{m['i']}. {m['sender']} [{m['ts']}]: {m['text']}" for m in state["conversation"]]
    return "conversation:\n" + "\n".join(lines)


def run_one(key: str, model: str, case: dict) -> dict:
    """Ask one model about one case: systemone first, the alpha route only if systemone is not 200."""
    state = case["state"]
    if model in STRING_STATE_MODELS and isinstance(state, dict) and "conversation" in state:
        state = as_text_state(state)
    questions = case["questions"]
    if model in NOUL_ONLY_MODELS:
        questions = {q: v for q, v in questions.items() if v["type"] == "noul"}
    body = {"model": model, "state": state, "questions": questions}
    attempts = []
    for route in ROUTES:
        status, raw, ms = post(key, route, body)
        attempts.append({"route": route, "http_status": status, "latency_ms": ms, "response_raw": raw})
        if status == 200:
            break
    final = attempts[-1]
    answers, meta = answers_of(final["response_raw"]) if final["http_status"] == 200 else (None, {})
    flat = {}
    for qid, a in (answers or {}).items():
        if isinstance(a, dict):
            flat[qid] = a.get("noul", a.get("score", a.get("choice")))
            if "choice" in a:
                flat[qid + "_conf"] = a.get("confidence")
    return {
        "request_ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "provider": "openrouter",
        "model": model, "priority": model in PRIORITY, "case": case["case"], "question_set_version": QUESTION_SET,
        "attempts": attempts, "route_used": final["route"], "http_status": final["http_status"],
        "latency_ms": final["latency_ms"], "answered": sorted(flat), "missing": sorted(set(questions) - set(answers or {})),
        "values": flat, **meta, "error_head": None if answers else final["response_raw"][:300],
    }


def main() -> None:
    """Build the real cases, run every model on every case, and write raw records plus summaries."""
    key = read_key()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = WORKDIR / "raw" / f"phase0_sweep_{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    cases = [text_case(s) for s in TEXT_SEEDS] + [image_case(s) for s in IMAGE_CASES]
    (out / "cases.json").write_text(json.dumps(
        [{k: v for k, v in c.items() if k != "questions"} | {"question_ids": sorted(c["questions"])} for c in cases],
        indent=1), encoding="utf-8")
    print("cases:", [(c["case"], c.get("n_messages", c.get("jpeg_bytes"))) for c in cases], flush=True)
    if RERUN_SPAN01:
        jobs = [(m, c) for m in sorted(NOUL_ONLY_MODELS) for c in cases if c["case"].startswith("t")]
    elif RERUN_FORMATS:
        # Only the calls the first run got wrong by request format: every model on the images (now
        # top-level state items) and the string-state models on the text cases.
        jobs = [(m, c) for m in PRIORITY + OTHERS for c in cases
                if c["case"].startswith("i") or m in STRING_STATE_MODELS]
    else:
        jobs = [(m, c) for m in PRIORITY + OTHERS for c in cases]
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for rec in pool.map(lambda j: run_one(key, *j), jobs):
            name = re.sub(r"[^A-Za-z0-9._-]", "_", f"{rec['model']}__{rec['case']}")
            (out / f"{name}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
            rows.append({k: rec.get(k) for k in ("model", "priority", "case", "route_used", "http_status",
                                                 "latency_ms", "served_model", "usage", "missing", "values", "error_head")})
    (out / "summary.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    qids = sorted({q for c in cases for q in c["questions"]} | {q + "_conf" for q in ("k_main_behaviour", "app")})
    with (out / "summary.tsv").open("w", encoding="utf-8") as f:
        f.write("\t".join(["model", "case", "status", "route", "ms", "served", "in_tokens", *qids, "error"]) + "\n")
        for r in rows:
            usage = r["usage"] or {}
            f.write("\t".join(str(x) for x in (
                r["model"], r["case"], r["http_status"], r["route_used"], r["latency_ms"], r["served_model"],
                usage.get("input_tokens", usage.get("prompt_tokens")), *[(r["values"] or {}).get(q, "") for q in qids],
                (r["error_head"] or "").replace("\n", " ").replace("\t", " ")[:200])) + "\n")
    print(f"saved {len(rows)} records to {out}", flush=True)


if __name__ == "__main__":
    main()
