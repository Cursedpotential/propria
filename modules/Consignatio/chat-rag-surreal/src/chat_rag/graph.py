"""Entity and keyword extraction as content enters, written as chunk -[mentions]-> entity edges.

Adapted from the blog's keyword graph: an LLM infers keywords, here also named entities, but per window of turns (one
call covers several turns and attributes entities to turn numbers) instead of per message, and the vocabulary is a
closed list of kinds. SurrealDBGraph (langchain-surrealdb) is not used for writes: its CREATE-only node insert fails
when a second chunk mentions an entity that already exists, which is the whole point of a shared entity node.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

import hashlib
import re
from concurrent.futures import ThreadPoolExecutor

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate

from .config import Config
from .llm import make_llm, parse_json_object
from .store import IngestResult, run

KINDS = ("person", "org", "project", "tool", "file", "place", "topic", "decision")
WINDOW = 6
TURN_CLIP = 1200

PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You tag chat turns for a knowledge graph. For each numbered turn list the named entities and topic "
            "keywords it actually mentions. Keep full names exactly as written. kind must be one of: "
            + ", ".join(KINDS)
            + ". Use kind topic for general concepts and keywords. At most 8 items per turn; empty list if none. "
            'Reply with one JSON object only: {{"turns":[{{"i":<turn number>,"entities":[{{"name":"...","kind":"..."}}]}}]}}',
        ),
        ("user", "{turns}"),
    ]
)


def _entity_id(kind: str, name: str) -> str:
    return hashlib.sha1(f"{kind}|{name}".encode()).hexdigest()[:24]


def _normalise(raw: dict, valid: set[int]) -> dict[int, list[tuple[str, str]]]:
    out: dict[int, list[tuple[str, str]]] = {}
    for t in raw.get("turns", []):
        i = t.get("i")
        if i not in valid:
            continue
        for e in t.get("entities", []):
            name = re.sub(r"\s+", " ", str(e.get("name", ""))).strip().lower()
            kind = str(e.get("kind", "topic")).strip().lower()
            if name and 1 < len(name) <= 80:
                out.setdefault(i, []).append((name, kind if kind in KINDS else "topic"))
    return out


def _extract_window(chains, window: list[Document]) -> dict[int, list[tuple[str, str]]]:
    text = "\n\n".join(f"[{d.metadata['seq']}] ({d.metadata['role']}) {d.page_content[:TURN_CLIP]}" for d in window)
    valid = {d.metadata["seq"] for d in window}
    last: Exception | None = None
    for chain in chains:  # second chain = retry with thinking on; reasoning models sometimes return empty or junk
        try:
            return _normalise(parse_json_object(chain.invoke({"turns": text}).content), valid)
        except Exception as exc:  # noqa: BLE001 - surfaced after the retry, never defaulted silently
            last = exc
    raise RuntimeError(f"entity extraction failed twice for turns {sorted(valid)}: {last}")


def extract_and_link(conn, cfg: Config, docs: list[Document]) -> IngestResult:
    chains = [PROMPT | make_llm(cfg, json_mode=True), PROMPT | make_llm(cfg, json_mode=True, retry=True)]
    by_seq: dict[int, list[Document]] = {}
    for d in docs:
        by_seq.setdefault(d.metadata["seq"], []).append(d)
    seqs = sorted(by_seq)
    windows = [[by_seq[s][0] for s in seqs[i : i + WINDOW]] for i in range(0, len(seqs), WINDOW)]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda w: _extract_window(chains, w), windows))

    result = IngestResult()
    seen: set[str] = set()
    for per_turn in results:
        rows = []
        for seq, ents in per_turn.items():
            for d in by_seq[seq]:
                for name, kind in set(ents):
                    rows.append({"chunk": d.id, "ent": _entity_id(kind, name), "name": name, "kind": kind})
        if not rows:
            continue
        run(
            conn,
            """
            FOR $r IN $rows {
                UPSERT type::record('entity', $r.ent) SET name = $r.name, kind = $r.kind, run_tag = $tag;
                DELETE mentions WHERE in = type::record('chunk', $r.chunk) AND out = type::record('entity', $r.ent);
                RELATE (type::record('chunk', $r.chunk))->mentions->(type::record('entity', $r.ent));
            };
            """,
            {"rows": rows, "tag": cfg.run_tag},
        )
        seen.update(r["ent"] for r in rows)
        result.mentions += len(rows)
    result.entities = len(seen)
    return result
