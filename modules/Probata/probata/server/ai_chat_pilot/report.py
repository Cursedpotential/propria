"""Read-back: every Brain fact a package produced, with its turn, chunk, package and container.

Byline: Claude Code · Opus 5.5 · 2026-11-11

Walk: package (Container Studio) -> ``brain_document_ids`` -> each Brain document (header meta + stored text) ->
the facts committed from it -> each fact and its provenance. The Brain's own episodes for a posted document are its
cuts of our text, not Studio turns, so a fact's turn is found by locating its words in the stored text and taking the
nearest turn header before them (several when the words occur under several turns). Each turn is printed with its
role: the check that no assistant turn is attributed to the owner. Read-only throughout.
"""

from __future__ import annotations

from typing import Any

from server.ai_chat_pilot.brain_extract import brain_headers
from server.ai_chat_pilot.models import BrainEndpoint, StudioEndpoint
from server.ai_chat_pilot.read_conversation import read_conversation
from server.ai_chat_pilot.render import headers_in, turns_for_span
from server.ai_chat_pilot.transport import HttpError, join_url, request_json


def collect_fact_ids(value: Any) -> list[str]:
    """Every ``knowledge_fact:`` record id anywhere inside a Brain answer (candidates' commit refs and the like)."""
    found: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, str):
            if node.startswith("knowledge_fact:") and node not in found:
                found.append(node)
        elif isinstance(node, dict):
            for item in node.values():
                walk(item)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(value)
    return found


def document_text(doc: dict[str, Any]) -> str:
    """The stored text of a Brain document answer: ``text``, else its chunks' texts joined in order."""
    if isinstance(doc.get("text"), str):
        return doc["text"]
    chunks = doc.get("chunks") or (doc.get("document") or {}).get("chunks") or []
    ordered = sorted(chunks, key=lambda c: c.get("ordinal", c.get("index", 0))) if chunks else []
    return "\n".join(str(c.get("text", "")) for c in ordered)


def document_meta(doc: dict[str, Any]) -> dict[str, Any]:
    """The caller meta on a Brain document answer (top level or under ``document``/``header``)."""
    for holder in (doc, doc.get("document") or {}, doc.get("header") or {}):
        if isinstance(holder.get("meta"), dict):
            return holder["meta"]
    return {}


def fact_span(fact: dict[str, Any]) -> str:
    """The fact's verbatim words as the Brain stored them (``object``, else ``value``/``valueSpan``)."""
    for key in ("object", "valueSpan", "value"):
        value = fact.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def _get(brain: BrainEndpoint, route: str, query: dict[str, Any] | None = None) -> Any:
    return request_json("GET", join_url(brain.base_url, route, query), headers=brain_headers(brain), timeout_s=120)


def package_report(studio: StudioEndpoint, brain: BrainEndpoint, package_id: str) -> dict[str, Any]:
    """Build the provenance read-back for one package (read-only; see the module docstring for the walk)."""
    package = request_json(
        "GET",
        join_url(studio.base_url, studio.package_route.format(package_id=package_id), {"member_limit": 0}),
        timeout_s=studio.timeout_s,
    )
    processing = package.get("processing") or {}
    conv = read_conversation(studio, package_id)
    by_ordinal = {t.ordinal: t for t in conv.turns}
    documents: list[dict[str, Any]] = []
    facts: list[dict[str, Any]] = []
    for document_id in processing.get("brain_document_ids") or []:
        doc = _get(brain, f"/v1/documents/{document_id}", {"includeText": 1})
        meta = document_meta(doc)
        text = document_text(doc)
        candidates = _get(brain, f"/v1/documents/{document_id}/candidates")
        fact_ids = collect_fact_ids(candidates)
        documents.append({"document_id": document_id, "meta": meta, "chars": len(text), "fact_ids": fact_ids})
        for fact_id in fact_ids:
            fact = _get(brain, f"/v1/facts/{fact_id}")
            try:
                provenance = _get(brain, f"/v1/facts/{fact_id}/provenance")
            except HttpError as exc:
                provenance = {"error": str(exc)}
            span = fact_span(fact)
            turns = []
            for found in turns_for_span(text, span):
                ordinal = int(found["ordinal"] or -1)
                turn = by_ordinal.get(ordinal)
                turns.append(
                    {
                        "ordinal": ordinal,
                        "role": found["role"],
                        "date": found["date"],
                        "turn_id": turn.turn_id if turn else None,
                        "studio_role": turn.role if turn else None,
                    }
                )
            provenance_headers = sorted(
                {f"#{h['ordinal']} {h['role']}" for item in collect_texts(provenance) for _, h in headers_in(item)}
            )
            facts.append(
                {
                    "fact_id": fact_id,
                    "predicate": fact.get("predicate"),
                    "entity": fact.get("entity") or fact.get("entityName") or fact.get("entityId"),
                    "object": span,
                    "statement": fact.get("statement"),
                    "valid_from": fact.get("validFrom"),
                    "confidence": fact.get("confidence"),
                    "status": fact.get("status"),
                    "document_id": document_id,
                    "chunk_id": meta.get("chunk_id"),
                    "package_id": meta.get("package_id"),
                    "container_id": meta.get("container_id"),
                    "turns": turns,
                    "provenance_turn_headers": provenance_headers,
                }
            )
    located = [f for f in facts if f["turns"]]
    assistant_only = [f for f in located if all(t["role"] != "user" for t in f["turns"])]
    return {
        "package_id": package_id,
        "container_id": conv.container_id,
        "title": conv.title,
        "brain_processed_at": processing.get("brain_processed_at"),
        "documents": documents,
        "facts": facts,
        "summary": {
            "documents": len(documents),
            "facts": len(facts),
            "facts_located_to_a_turn": len(located),
            "facts_not_located": len(facts) - len(located),
            "facts_only_in_non_user_turns": len(assistant_only),
        },
    }


def collect_texts(value: Any) -> list[str]:
    """Every string under a ``text`` key inside a Brain answer (provenance turns)."""
    out: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "text" and isinstance(item, str):
                out.append(item)
            else:
                out.extend(collect_texts(item))
    elif isinstance(value, list):
        for item in value:
            out.extend(collect_texts(item))
    return out


def format_report(report: dict[str, Any]) -> str:
    """The read-back as plain lines for a person: one block per fact with its turn(s) and roles."""
    lines = [
        f"package {report['package_id']} in container {report['container_id']} ({report.get('title') or 'untitled'})",
        f"stamped {report.get('brain_processed_at')}; summary {report['summary']}",
    ]
    for fact in report["facts"]:
        where = ", ".join(
            f"turn #{t['ordinal']} ({t['role']}, {t['date'] or 'no date'}, {t['turn_id']})" for t in fact["turns"]
        )
        lines.append(
            f"- {fact['fact_id']} [{fact['predicate']}] {fact['entity']}: {fact['object']!r} "
            f"valid_from={fact['valid_from']} conf={fact['confidence']}"
        )
        lines.append(f"    chunk {fact['chunk_id']} doc {fact['document_id']} <- {where or 'TURN NOT LOCATED'}")
    return "\n".join(lines)
