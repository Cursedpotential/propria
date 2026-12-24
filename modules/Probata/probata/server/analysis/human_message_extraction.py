"""Adapt exact normalized human-message turns to the existing semantic extraction pack.

Preview only: no candidate or graph write, no claim of factual truth, and no fake AI-export citation.
A caller must first resolve its owner-selected source scope and pinned task settings.
"""

from __future__ import annotations

from datetime import datetime

from server.analysis.chat_claim_runs import KINDS, key
from server.analysis.chat_passes import first_read
from server.analysis.chat_semantic import semantic_pass

RECIPE = "human-message-typed-preview/v1"
TYPED_READINGS = {"assertion", "allegation", "experience", "reported", "observation", "event_candidate"}


def said_at(turn: dict) -> str:
    value = turn.get("said_at") or turn["date"]
    return value.isoformat() if isinstance(value, datetime) else str(value)


def message_window(turns: list[dict]) -> dict:
    """Return bounded source pieces with anonymous model-side participant labels."""
    if not 2 <= len(turns) <= 32 or sum(len(turn.get("body") or "") for turn in turns) > 12000:
        raise ValueError("Select a bounded message stretch")
    if len({turn.get("thread_id") for turn in turns}) != 1 or not turns[0].get("thread_id"):
        raise ValueError("Select messages from one recorded conversation")
    fields = ("source_id", "raw_id", "revision", "source_version", "actor", "actor_revision", "date")
    if any(not all(turn.get(field) for field in fields) for turn in turns):
        raise ValueError("All turns require exact message, raw, version and actor pins")
    if len({turn["source_id"] for turn in turns}) != len(turns):
        raise ValueError("Select each message once")
    stamps = [datetime.fromisoformat(said_at(turn)) for turn in turns]
    if any(before > after for before, after in zip(stamps, stamps[1:])):
        raise ValueError("Select turns in source order")
    participants = {}
    pieces = []
    for index, turn in enumerate(turns):
        participant = participants.setdefault(turn["actor"], len(participants) + 1)
        pieces.append(
            {
                "role": "human",
                "turn": index + 1,
                "turn_id": turn["source_id"],
                "participant": participant,
                "text": turn.get("body") or "",
                "start": 0,
            }
        )
    return {"source_kind": "human_messaging", "pieces": pieces, "neighbors": []}


def _span(turns: list[dict], position: list) -> dict:
    index, left, right = position
    if not (0 <= index < len(turns) and 0 <= left < right <= len(turns[index].get("body") or "")):
        raise ValueError("Extraction reference must address exact selected message text")
    turn = turns[index]
    return {
        "source_id": turn["source_id"],
        "raw_id": turn["raw_id"],
        "revision": turn["revision"],
        "source_version": turn["source_version"],
        "actor": turn["actor"],
        "actor_revision": turn["actor_revision"],
        "said_at": said_at(turn),
        "cp_start": left,
        "cp_end": right,
        "exact_text": turn["body"][left:right],
    }


def _reading(turns: list[dict], proposal: dict) -> dict | None:
    index, left, right, reading = proposal["unit"]
    if reading not in TYPED_READINGS:
        return None
    anchor = _span(turns, [index, left, right])
    roles = {
        role: _span(turns, proposal[role]) if isinstance(proposal[role], list) else proposal[role]
        for role in ("speaker", "subject", "recipient")
    }
    times = [
        {
            **time,
            "source": _span(turns, time["source"]),
            "relative_to": _span(turns, time["relative_to"]) if time.get("relative_to") else None,
        }
        for time in proposal.get("times", [])
    ]
    candidate_type = KINDS.get(reading, reading)
    return {
        "preview_id": key(
            [
                RECIPE,
                anchor["source_id"],
                anchor["revision"],
                anchor["source_version"],
                left,
                right,
                reading,
                proposal["form"],
                {k: v for k, v in proposal.items() if k not in ("classification_check", "attribution_check", "reason")},
            ]
        ),
        "candidate_type": candidate_type,
        "status": "preview",
        "reading": reading,
        "statement": anchor["exact_text"],
        "anchor": anchor,
        "reporter": {"actor": anchor["actor"], "actor_revision": anchor["actor_revision"]},
        "roles": roles,
        "times": times,
        "qualifiers": [_span(turns, span) for span in proposal.get("qualifiers", [])],
        "form": proposal["form"],
        "knowledge_basis": proposal["knowledge_basis"],
        "uncertainty": proposal["uncertainty"],
        "classification_check": proposal.get("classification_check"),
        "attribution_check": proposal.get("attribution_check"),
        "occurred": {"precision": "unknown"},
    }


def preview_message_readings(turns: list[dict], tasks: dict) -> dict:
    """Use the existing extraction/omission and classification/attribution pack; no durable records."""
    opened = message_window(turns)
    first = first_read(opened["pieces"])
    extracted = semantic_pass(opened, tasks, first)
    audit = semantic_pass(opened, tasks, first + extracted["units"], audit=True)
    results = {}
    for proposal in extracted["metadata"] + audit["metadata"]:
        reading = _reading(turns, proposal)
        if reading is not None:
            results.setdefault(reading["preview_id"], reading)
    return {
        "recipe": RECIPE,
        "status": "preview",
        "candidates": list(results.values()),
        "issues": sorted(set(extracted["issues"] + audit["issues"])),
        "model_calls": extracted["calls"] + audit["calls"],
    }
