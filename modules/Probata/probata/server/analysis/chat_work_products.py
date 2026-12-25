"""Extract source-role-attributed work products, legal citations, and artifact leads.

Assistant turns never produce human factual claims, observations, or event candidates.
Fenced transcript drafts do not prove recovered files unless independently matched to
a verified Package created-works manifest digest.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from typing import Any

from server.analysis.chat_legal_citations import extract_legal_citations

_STRATEGY_CUE = re.compile(
    r"\b(?:strategy|strategic|playbook|action\s+plan|step\s+\d+|next\s+steps?|recommend(?:ation)?|"
    r"file\s+a\s+motion|request\s+discovery|subpoena|objection|option\s+\d+|approach)\b",
    re.IGNORECASE,
)
_ASSESSMENT_KIND = (
    ("vulnerability", re.compile(r"\b(?:vulnerabilit(?:y|ies)|weakness(?:es)?|exposure|pitfall)\b", re.IGNORECASE)),
    ("concern", re.compile(r"\b(?:concern|risk|danger|downside|problematic)\b", re.IGNORECASE)),
    ("strength", re.compile(r"\b(?:strength|strongest\s+point|advantage|leverage)\b", re.IGNORECASE)),
    ("feasibility", re.compile(r"\b(?:feasib(?:le|ility)|practical|realistic)\b", re.IGNORECASE)),
    ("opportunity", re.compile(r"\b(?:opportunit(?:y|ies)|opening)\b", re.IGNORECASE)),
)
_THEORY_CUE = re.compile(r"\b(?:theory|hypothesis|explanation|pattern\s+of|narrative)\b", re.IGNORECASE)
_CONDITION_CUE = re.compile(r"\b(?:provided\s+that|contingent\s+on|only\s+if|unless|condition(?:al)?\s+on|if\s+the\s+court)\b", re.IGNORECASE)
_ADOPTION_CUE = re.compile(
    r"\b(?:i(?:'ll|\s+will)\s+(?:use|go\s+with|try|adopt|take)|let's\s+(?:use|go\s+with|try)|"
    r"i\s+(?:partly|partially)\s+agree|good\s+(?:idea|strategy|point),?\s+but|except\s+(?:the\s+date|that))\b",
    re.IGNORECASE,
)
_UNRECOVERED_FILE = re.compile(
    r"(?:https?://\S+|\b[A-Za-z0-9_.-]+\.(?:pdf|docx?|txt|csv|xlsx|json|md|mp3|wav|m4a|png|jpg)\b|"
    r"\b(?:Exhibit\s+[A-Z0-9-]+|attached\s+(?:file|draft|document)|see\s+file)\b)",
    re.IGNORECASE,
)
_DRAFT_TITLE = re.compile(r"^\s*(?:#+\s*)?([^\r\n]{3,120})")
_PARAGRAPH_SPLIT = re.compile(r"\r?\n\s*\r?\n+")


def _strip_fence_for_digest(raw: str) -> str:
    lines = raw.splitlines()
    if lines and lines[0].lstrip().startswith(("```", "~~~")):
        lines = lines[1:]
    if lines and lines[-1].strip() in ("```", "~~~"):
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _match_recovered_work(
    turn_id: str,
    fenced_text: str,
    recovered_works: Mapping[str, Any] | None,
) -> Mapping[str, Any] | None:
    if not recovered_works:
        return None
    revisions = recovered_works.get("revisions") or []
    body_sha = hashlib.sha256(_strip_fence_for_digest(fenced_text).encode("utf-8")).hexdigest()
    matches = [
        rev for rev in revisions
        if rev.get("turn_id") == turn_id and (
            rev.get("sha256") == body_sha
            or (rev.get("artifact_id") and rev.get("artifact_id") in fenced_text)
        )
    ]
    return matches[0] if len(matches) == 1 else None


def _assessment_kind(text: str) -> str | None:
    for kind, pattern in _ASSESSMENT_KIND:
        if pattern.search(text):
            return kind
    return None


def _non_empty_blocks(text: str, lo: int, hi: int) -> list[tuple[int, int]]:
    segment = text[lo:hi]
    blocks: list[tuple[int, int]] = []
    cursor = 0
    for m in _PARAGRAPH_SPLIT.finditer(segment):
        chunk = segment[cursor:m.start()]
        if chunk.strip():
            a = lo + cursor + (len(chunk) - len(chunk.lstrip()))
            b = lo + cursor + len(chunk.rstrip())
            blocks.append((a, b))
        cursor = m.end()
    tail = segment[cursor:]
    if tail.strip():
        a = lo + cursor + (len(tail) - len(tail.lstrip()))
        b = lo + cursor + len(tail.rstrip())
        blocks.append((a, b))
    return blocks


def extract_assistant_and_work_product_units(
    opened: Mapping[str, Any],
    partitioned: Mapping[str, Any],
    *,
    recovered_works: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Extract typed deliberation, draft/work-product, legal-citation, and lead candidates."""
    pieces = opened["pieces"]
    units: list[dict[str, Any]] = []

    def add_unit(
        piece_index: int,
        left: int,
        right: int,
        candidate_type: str,
        reading: str,
        extra_payload: dict[str, Any],
    ) -> None:
        piece = pieces[piece_index]
        text = piece["text"]
        if not (0 <= left < right <= len(text)):
            return
        quote = text[left:right]
        if len(quote) < 3 or len(quote) > 8000:
            return
        role = piece["role"]
        citations = extract_legal_citations(
            quote,
            base_offset=piece.get("start", 0) + left,
            source_role=role,
            turn_id=piece["turn_id"],
            conversation_id=piece["conversation_id"],
            field_pointer=piece["field_pointer"],
        )
        units.append({
            "piece_index": piece_index,
            "left": left,
            "right": right,
            "candidate_type": candidate_type,
            "reading": reading,
            "source_role": role,
            "origin": "ai_proposal" if role == "assistant" else "human_account",
            "statement": quote if len(quote) <= 1200 else quote[:1197] + "...",
            "exact_text": quote,
            "case_law_references": citations,
            "extra_payload": extra_payload,
        })

    # 1. Fenced legal/case drafts
    for entry in partitioned.get("fenced_draft_spans", []):
        idx = entry["piece_index"]
        piece = pieces[idx]
        text = piece["text"]
        lo, hi = entry["local_start"], entry["local_end"]
        raw_block = text[lo:hi]
        inner = _strip_fence_for_digest(raw_block)
        title_m = _DRAFT_TITLE.match(inner)
        title = title_m.group(1).strip() if title_m else "Transcript draft block"
        recovered = _match_recovered_work(piece["turn_id"], raw_block, recovered_works)
        if recovered:
            add_unit(idx, lo, hi, "draft_work", "recovered_draft", {
                "title": recovered.get("title") or title,
                "work_kind": recovered.get("native_type") or "legal_draft",
                "purpose": "Recovered package work artifact",
                "audience": "case_review",
                "draft_origin": "package_recovered_work",
                "verified_recovered_file": True,
                "artifact_id": recovered.get("artifact_id"),
                "revision_ref": recovered.get("revision_ref"),
                "recovered_sha256": recovered.get("sha256"),
                "recovered_path": recovered.get("path"),
            })
        else:
            add_unit(idx, lo, hi, "draft_work", "transcript_fenced_draft", {
                "title": title,
                "work_kind": "transcript_fenced_draft",
                "purpose": "Transcript draft block (unverified file state)",
                "audience": "case_review",
                "draft_origin": "transcript_fenced_block",
                "verified_recovered_file": False,
            })

    # 2. Assistant case prose (work products, legal citations, unrecovered artifact leads)
    for entry in partitioned.get("assistant_case_spans", []):
        idx = entry["piece_index"]
        text = pieces[idx]["text"]
        for lo, hi in _non_empty_blocks(text, entry["local_start"], entry["local_end"]):
            block = text[lo:hi]
            emitted = False
            kind = _assessment_kind(block)
            if kind:
                add_unit(idx, lo, hi, "assessment", f"assistant_{kind}", {
                    "assessment_kind": kind,
                    "work_product_status": "model_proposal",
                })
                emitted = True
            if _STRATEGY_CUE.search(block):
                add_unit(idx, lo, hi, "strategy", "assistant_strategy", {
                    "objective": block[:240],
                    "lifecycle": "proposed",
                    "viability": "unassessed",
                    "authorization": "none_recorded",
                    "work_product_status": "model_proposal",
                })
                emitted = True
            if _THEORY_CUE.search(block):
                add_unit(idx, lo, hi, "theory", "assistant_theory", {
                    "theory_kind": "legal_theory" if re.search(r"\b(?:court|statute|mcl|mcr|v\.|law)\b", block, re.I) else "case_narrative",
                    "lifecycle": "proposed",
                    "work_product_status": "model_proposal",
                })
                emitted = True
            if _CONDITION_CUE.search(block):
                add_unit(idx, lo, hi, "condition", "assistant_condition", {
                    "predicate": block[:240],
                    "state": "unknown",
                    "work_product_status": "model_proposal",
                })
                emitted = True
            if _UNRECOVERED_FILE.search(block):
                add_unit(idx, lo, hi, "lead", "unrecovered_artifact_reference", {
                    "artifact_resolution": "unrecovered_reference",
                    "verified_recovered_file": False,
                })
                emitted = True
            if not emitted:
                cites = extract_legal_citations(block, use_eyecite=True)
                if cites:
                    add_unit(idx, lo, hi, "interpretation", "assistant_context", {
                        "thought_function": "interpretation",
                        "work_product_status": "model_legal_reference_context",
                    })

    # 3. Human deliberation, partial adoption, and unrecovered artifact references
    for entry in partitioned.get("human_case_spans", []):
        idx = entry["piece_index"]
        piece = pieces[idx]
        text = piece["text"]
        prior_assistant = [
            p["turn_id"] for p in pieces[:idx] if p.get("role") == "assistant"
        ]
        for lo, hi in _non_empty_blocks(text, entry["local_start"], entry["local_end"]):
            block = text[lo:hi]
            if _ADOPTION_CUE.search(block) or _STRATEGY_CUE.search(block):
                add_unit(idx, lo, hi, "strategy", "human_strategy", {
                    "objective": block[:240],
                    "lifecycle": "proposed",
                    "viability": "unassessed",
                    "authorization": "none_recorded",
                    "work_product_status": "human_proposal",
                    "adopted_from_turn_id": prior_assistant[-1] if prior_assistant and _ADOPTION_CUE.search(block) else None,
                })
            elif _CONDITION_CUE.search(block):
                add_unit(idx, lo, hi, "condition", "human_condition", {
                    "predicate": block[:240],
                    "state": "unknown",
                })
            kind = _assessment_kind(block)
            if kind:
                add_unit(idx, lo, hi, "assessment", f"human_{kind}", {
                    "assessment_kind": kind,
                    "work_product_status": "human_evaluation",
                })
            if _UNRECOVERED_FILE.search(block):
                add_unit(idx, lo, hi, "lead", "unrecovered_artifact_reference", {
                    "artifact_resolution": "unrecovered_reference",
                    "verified_recovered_file": False,
                })

    return units
