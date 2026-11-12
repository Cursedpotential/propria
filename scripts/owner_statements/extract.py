"""Extract candidate owner (Matt) statements from the repository's Markdown files.

Scans every tracked *.md (git ls-files) plus Markdown under every to_be_deleted/ folder,
skipping node_modules, modules/Probata/probata/modules/forks/** and server/vendored/**.
A line is a candidate when it carries an owner attribution (owner / Matt) together with a
2026 date, or an "owner ruling/directive/order/correction/decision" phrase with a date.
Writes scripts/owner_statements/candidates.tsv with columns:
date, time, statement, quoted, source, line, topics.
Run: python extract.py   (from anywhere; paths resolve relative to the repo root)

Byline: Claude Code · Sonnet · 2026-11-12
"""
import csv
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(os.path.dirname(__file__), "candidates.tsv")
SKIP_PARTS = ("node_modules/", "modules/Probata/probata/modules/forks/", "server/vendored/", ".git/")

DATE = re.compile(r"\b(20\d\d-\d\d-\d\d)(?:[ T]+(\d\d:\d\d)(?:\s*[-–]\s*(\d\d:\d\d))?)?")
ATTR = re.compile(r"(?i)\b(owner|matt|matthew)\b")
RULING = re.compile(r"(?i)owner[ ,'s]*(ruling|directive|order|correction|decision|statement|rule|approval|approved|said|says|wrote|asked|clarification)|(ruling|directive|correction) \(owner")
QUOTE = re.compile(r"[\"“]([^\"”]{12,400})[\"”]")

TOPICS = [
    ("stores and databases", r"surreal|postgres|\bpg\b|duckdb|weaviate|neo4j|milvus|database|namespace|kuzu|parquet|dragonfly|redis"),
    ("catalog and index", r"catalog|superindex|\bsi_|unity|index\b|indexes|lakehouse"),
    ("containers and packages", r"container|package|vault|membership|consolidat"),
    ("storage and B2", r"\bb2\b|\br2\b|bucket|rclone|storage|archive|onedrive|drive\b|stream|backup|transfer"),
    ("ingestion and context", r"ingest|context|intake|chunk|parse|parser|normaliz|extract"),
    ("evidence", r"evidence|custody|hash|promot|immutab"),
    ("search", r"search|recall|retriev"),
    ("models and embedders", r"model|embed|llm|nim\b|nemotron|litellm|kimi|glm|ollama|openrouter|inference|colab"),
    ("deploy and Coolify", r"coolify|deploy|docker|container image|compose|vps|ovh|tailscale|tailnet|branch|worktree|main\b"),
    ("auth", r"auth|login|credential|secret|token|password|oauth"),
    ("UI and Workbench", r"\bui\b|workbench|screen|panel|tab\b|design|frontend|desktop|mobile|surface|donor"),
    ("geo", r"geo|vestigia|traceiq|location|coordinate|map\b|lat,"),
    ("legal workdesk / family court", r"advocatio|family court|legal|court|toolkit|fl-mcp|custody case|motion|filing"),
    ("process and agent rules", r"agent|subagent|session|task list|todo|handoff|memory|rule|commit|git\b|doc drift|byline|log\b|plan\b|confirm|never|always"),
    ("naming", r"naming|rename|retired term|term\b|called|\bunit\b|\bkit\b|label"),
]


def topics_of(text):
    t = text.lower()
    return [n for n, rx in TOPICS if re.search(rx, t)]


def files():
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.split("\n")
    seen = {p for p in out if p}
    # moved docs under to_be_deleted/ (tracked or untracked); git listing avoids walking the huge tree
    extra = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "--", "*to_be_deleted*"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8").stdout.split("\n")
    seen |= {p for p in extra if p.lower().endswith(".md")}
    return sorted(p for p in seen if not any(s in "/" + p or p.startswith(s) for s in SKIP_PARTS))


def candidate(line):
    if not DATE.search(line):
        return None
    if not (ATTR.search(line) or RULING.search(line)):
        return None
    # owner/matt must be within 120 chars of a date, or a ruling phrase present
    for d in DATE.finditer(line):
        for a in ATTR.finditer(line):
            if abs(a.start() - d.start()) <= 120:
                return d
    if RULING.search(line):
        return DATE.search(line)
    return None


def main():
    n = 0
    seen_pairs = set()
    with open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["date", "time", "statement", "quoted", "source", "line", "topics"])
        for rel in files():
            try:
                with open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace") as f:
                    lines = f.read().split("\n")
            except OSError:
                continue
            for i, raw in enumerate(lines, 1):
                line = raw.strip()
                if len(line) < 25:
                    continue
                d = candidate(line)
                if not d:
                    continue
                key = (rel, i)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                text = re.sub(r"\s+", " ", line.lstrip("-*>| #").strip())
                if line.startswith("#") and len(text) < 120:
                    # heading carrying the attribution: the statements are the lines under it, up to the next heading
                    body = []
                    for nxt in lines[i:i + 40]:
                        if nxt.strip().startswith("#"):
                            break
                        if nxt.strip():
                            body.append(re.sub(r"\s+", " ", nxt.strip().lstrip("-*>| ")))
                        if len(body) >= 12:
                            break
                    if body:
                        text = text + " :: " + " / ".join(body)
                text = text[:1800]
                quotes = " | ".join(m.group(1) for m in QUOTE.finditer(text))
                time = d.group(2) or ""
                w.writerow([d.group(1), time, text, quotes, rel, i, ";".join(topics_of(text))])
                n += 1
    print("candidates:", n, "->", OUT)


if __name__ == "__main__":
    main()
