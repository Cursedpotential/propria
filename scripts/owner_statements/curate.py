"""Curate scripts/owner_statements/candidates.tsv into docs/OWNER-STATEMENTS.md and the coverage receipt.

Steps: drop non-statements (heading-only lines under 40 characters, npm "owner-flagged" catalog rows),
merge exact and near-exact duplicates (same date, normalised text equal/contained or token Jaccard >= 0.7),
assign one primary topic, mark an earlier statement "superseded by <date>" only when a later
statement on the same topic uses "supersede(s)/superseded" wording and shares >= 6 distinctive terms (best two earlier matches per later statement),
then write one chronological bullet per distinct statement, grouped by topic.
Also writes docs/receipts/2026-11-12-owner-statements-coverage.tsv.

Byline: Claude Code · Sonnet · 2026-11-12
"""
import csv
import os
import re
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CAND = os.path.join(HERE, "candidates.tsv")
OUTMD = os.path.join(ROOT, "docs", "OWNER-STATEMENTS.md")
OUTCOV = os.path.join(ROOT, "docs", "receipts", "2026-11-12-owner-statements-coverage.tsv")

TOPIC_RX = [
    ("Stores and databases", r"surreal|postgres|\bpg\b|duckdb|weaviate|neo4j|milvus|database|namespace|kuzu|parquet|dragonfly|redis|\bsql\b"),
    ("Catalog and index", r"catalog|superindex|\bsi_|unity|lakehouse|\bindex"),
    ("Containers and packages", r"container|package|casevault|case vault|membership|consolidat"),
    ("Storage and B2", r"\bb2\b|\br2\b|bucket|rclone|archive|onedrive|google drive|backup|transfer|mount"),
    ("Ingestion and context", r"ingest|\bcontext\b|intake|chunk|pars(?:e|er|ing)|normaliz|extract|proffer"),
    ("Evidence", r"evidence|custody|hash|promot|immutab|forensic"),
    ("Search", r"search|recall|retriev"),
    ("Models and embedders", r"\bmodels?\b|embed|\bllm\b|\bnim\b|nemotron|litellm|kimi|glm|ollama|openrouter|inference|colab|portkey"),
    ("Deploy and Coolify", r"coolify|deploy|docker|compose|\bvps\b|ovh|tailscale|tailnet|worktree|\bbranch"),
    ("Auth", r"\bauth|login|credential|secret|token|password|oauth|api key"),
    ("UI and Workbench", r"\bui\b|workbench|screen|panel|\btab\b|design|frontend|desktop|mobile|surface|donor|button|page"),
    ("Geo", r"\bgeo|vestigia|traceiq|location|coordinate|\bmap\b|lat,|h3"),
    ("Legal workdesk and family court", r"advocatio|family court|legal|court|toolkit|fl-mcp|motion|filing|custody case|salem"),
    ("Naming", r"naming|rename|retired term|terminology|\bcalled\b|\bunit\b|\bkit\b"),
    ("Process and agent rules", r"agent|subagent|session|task list|todo|handoff|memory|\brules?\b|commit|\bgit\b|drift|byline|\blog\b|\bplan\b|confirm|never|always|sprint"),
]
PATH_HINT = [("Legal workdesk and family court", r"Legal-desktop|family-court|FL-MCP"), ("Geo", r"vestigia")]
ORDER = [t for t, _ in TOPIC_RX] + ["Other"]
STOP = set("the a an and or of to in on for is are was be it this that with as by at from not no we our i you owner matt said says rule decision ruling new old now one all any only also use used using must should will can has have had but if then than so into out up per more".split())


def norm(t):
    t = re.sub(r"[`*_~>#\[\]()\"'\u201c\u201d\u2019]", "", t.lower())
    t = re.sub(r"20\d\d-\d\d-\d\d|\b\d\d:\d\d(?:[-\u2013]\d\d:\d\d)?\b|\b(?:est|edt|utc)\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def toks(t):
    return {w for w in re.findall(r"[a-z0-9_\-]{3,}", t) if w not in STOP}


def primary_topic(text, src):
    low = text.lower()
    scores = []
    for i, (name, rx) in enumerate(TOPIC_RX):
        n = len(re.findall(rx, low))
        if name == "Process and agent rules":
            n = n * 0.4
        if n:
            scores.append((-n, i, name))
    for name, rx in PATH_HINT:
        if re.search(rx, src):
            scores.append((-1.2, 99, name))
    if not scores:
        return "Other"
    scores.sort()
    return scores[0][2]


def main():
    rows = list(csv.DictReader(open(CAND, encoding="utf-8"), delimiter="\t"))
    total = len(rows)
    kept, dropped = [], defaultdict(int)
    dropped_by_src = Counter()
    for r in rows:
        st = r["statement"]
        reason = None
        if "owner-flagged" in st and "npm-community" in r["source"]:
            reason = "npm catalog owner-flagged row"
        elif len(st) < 40 and "|" not in st:
            reason = "heading only"
        if reason:
            dropped[reason] += 1
            if reason == "npm catalog owner-flagged row":
                dropped_by_src[r["source"]] += 1
        else:
            kept.append(r)
    bydate = defaultdict(list)
    for r in kept:
        bydate[r["date"]].append(r)
    clusters = []
    for d, rs in bydate.items():
        cl = []
        for r in rs:
            n = norm(r["statement"])
            tk = toks(n)
            hit = None
            for c in cl:
                if n == c["n"] or (len(n) > 45 and (n in c["n"] or c["n"] in n)):
                    hit = c
                    break
                u = len(tk | c["t"])
                if u and len(tk & c["t"]) / u >= 0.7:
                    hit = c
                    break
            if hit:
                hit["rows"].append(r)
                if len(r["statement"]) > len(hit["best"]["statement"]):
                    hit["best"] = r
                if r["time"] and not hit["time"]:
                    hit["time"] = r["time"]
            else:
                cl.append({"n": n, "t": tk, "rows": [r], "best": r, "date": d, "time": r["time"]})
        clusters += cl
    for c in clusters:
        c["topic"] = primary_topic(c["best"]["statement"], c["best"]["source"])
        c["quoted"] = " | ".join(dict.fromkeys(q for r in c["rows"] for q in r["quoted"].split(" | ") if q))
    by_topic = defaultdict(list)
    for c in clusters:
        by_topic[c["topic"]].append(c)
    for t, cs in by_topic.items():
        cs.sort(key=lambda c: (c["date"], c["time"] or ""))
        sup = [c for c in cs if re.search(r"(?i)\bsupersed", c["best"]["statement"])]
        for later in sup:
            lt = toks(norm(later["best"]["statement"]))
            cands = []
            for earlier in cs:
                if earlier["date"] >= later["date"] or earlier.get("sup"):
                    continue
                shared = {w for w in (toks(earlier["n"]) & lt) if len(w) > 5}
                if len(shared) >= 6:
                    cands.append((len(shared), earlier))
            for _, earlier in sorted(cands, key=lambda x: -x[0])[:2]:
                earlier["sup"] = later["date"]
    srcs = sorted({r["source"] for c in clusters for r in c["rows"]})
    cnt_topics = len([t for t in ORDER if by_topic.get(t)])
    L = []
    L.append("# Owner statements log\n")
    L.append("One log of Matt's (the owner's) dated statements, collected from every tracked Markdown document in the monorepo "
             "plus the docs moved under `to_be_deleted/` folders on 2026-11-12, so that old documents holding nothing else unique can be retired. "
             "It was built by `scripts/owner_statements/extract.py` (scans the files, writes `candidates.tsv`) and `scripts/owner_statements/curate.py` "
             "(drops heading-only and npm-catalog noise, merges same-date duplicates, groups by topic, orders chronologically). "
             "Topic grouping and supersession marks are heuristic: a bullet is marked superseded only when a later statement in the same topic "
             "uses \"supersede\" wording and shares distinctive terms, so read both. Current truth is `docs/OWNER-RULES.md` and the root `AGENTS.md`; this log is history and does not edit them. "
             "Statement text is the full source line (lines over 700 characters are cut, with Matt's quoted words appended when the cut removed them).\n")
    L.append(f"- Candidates extracted: {total}")
    L.append(f"- Dropped as non-statements: {sum(dropped.values())} ({', '.join(f'{k}: {v}' for k, v in dropped.items())})")
    L.append(f"- Distinct statements: {len(clusters)}")
    L.append(f"- Source documents: {len(srcs)}")
    L.append(f"- Topics: {cnt_topics}\n")
    L.append("_Byline: Claude Code · Sonnet · 2026-11-12_\n")
    for t in ORDER:
        cs = by_topic.get(t)
        if not cs:
            continue
        L.append(f"\n## {t}\n")
        for c in sorted(cs, key=lambda c: (c["date"], c["time"] or "", c["n"])):
            st = re.sub(r"\s+", " ", c["best"]["statement"])
            if len(st) > 700:
                st = st[:700].rsplit(" ", 1)[0] + " ..."
                qs = [q for q in c["quoted"].split(" | ") if q and q not in st]
                if qs:
                    st += " [quoted: " + " | ".join(f'"{q}"' for q in qs[:3]) + "]"
            when = c["date"] + (" " + c["time"] if c["time"] else "")
            seen, ss = set(), []
            for r in c["rows"]:
                k = f"{r['source']}:{r['line']}"
                if k not in seen:
                    seen.add(k)
                    ss.append(k)
            sup = f" (superseded by {c['sup']})" if c.get("sup") else ""
            L.append(f"- {when} — {st}{sup} — source: {', '.join(ss)}")
    os.makedirs(os.path.dirname(OUTMD), exist_ok=True)
    with open(OUTMD, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    found = Counter(r["source"] for r in rows)
    incl = Counter(r["source"] for c in clusters for r in c["rows"])
    os.makedirs(os.path.dirname(OUTCOV), exist_ok=True)
    with open(OUTCOV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["path", "statements_found", "all_in_owner_statements_md", "dropped_as_noise"])
        for s in sorted(found):
            dn = dropped_by_src.get(s, 0)
            w.writerow([s, found[s], "yes" if incl[s] == found[s] - dn else "no", dn])
    print("candidates", total, "kept", len(kept), "clusters", len(clusters), "sources", len(srcs), "topics", cnt_topics)
    print("superseded marks", sum(1 for c in clusters if c.get("sup")), dict(dropped))
    print({t: len(v) for t, v in by_topic.items()})


if __name__ == "__main__":
    main()
