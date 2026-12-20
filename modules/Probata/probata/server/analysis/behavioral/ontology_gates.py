"""Layer 3 lightweight ontology anti-noise gates.

Pure functions over explicit inputs: contradiction anchors, warmth/affection
stretches, reactive-turn lookbacks and turn sequences. SurrealDB anchor
resolution happens at the service boundary and is injected where needed -- no
database client is created or required here. No person-level diagnosis is ever
emitted; every disposition labels an episode or stretch, never a person.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from server.contracts.intermediate_graph import RevisionRef

AnchorScope = Literal[1, 2, 3]

# Dispositions.
GASLIGHTING = "gaslighting"
DECEPTION = "deception"
UNANCHORED_CLAIM_CANDIDATE = "unanchored_claim_candidate"
CONCURRENT_WARMTH_DECEPTION = "concurrent_warmth_deception"
NO_CONCURRENT_ANCHOR = "no_concurrent_anchor"

NEGATIVE_CLAIM_TYPES = frozenset({GASLIGHTING, DECEPTION})

DEFAULT_LOOKBACK_TURNS = (4, 10)
DEFAULT_LOOKBACK_HOURS = 24
DEFAULT_WARMTH_WINDOW_HOURS = (24, 48)


class ContradictionAnchor(BaseModel):
    """One resolved cross-turn / cross-source factual contradiction anchor.

    ``anchor_scope`` is 1 (single turn), 2 (cross-turn) or 3 (cross-source).
    The negative-claim gate requires scope >= 2.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    ref: RevisionRef
    turn_ref: RevisionRef
    anchor_scope: AnchorScope
    statement: str = Field(min_length=1)
    occurred_at: str  # ISO-8601; timezone-aware preferred


class WarmthStretch(BaseModel):
    """A warmth / affection stretch (positive episode) checked against anchors."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    ref: RevisionRef
    turn_ref: RevisionRef
    occurred_at: str
    text: str = Field(min_length=1)


class ReactiveTurn(BaseModel):
    """A turn where reactive distress / anger was detected."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    ref: RevisionRef
    turn_ref: RevisionRef
    occurred_at: str
    ordinal: int  # position in the conversation sequence (oldest = 0)


class GateDecision(BaseModel):
    """The disposition of one gated candidate, with its supporting anchor refs."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    candidate_type: str
    anchored: bool
    disposition: str
    reason: str = Field(min_length=1)
    anchor_refs: list[RevisionRef] = Field(default_factory=list)


def _parse_iso(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.strip())
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _hours_between(earlier: str, later: str) -> float:
    return abs((_parse_iso(later) - _parse_iso(earlier)).total_seconds()) / 3600.0


def _coerce_scope(anchor_scope: int | str | None) -> int:
    """Coerce a scope value (config may arrive as a string) to 1 / 2 / 3."""
    try:
        return int(anchor_scope if anchor_scope is not None else 1)
    except (TypeError, ValueError):
        return 1


def gate_negative_claim(
    candidate_type: str,
    *,
    anchor_scope: AnchorScope,
    contradiction_anchor_refs: list[RevisionRef],
) -> GateDecision:
    """Hard gate for Gaslighting / Deception candidates.

    Requires a Scope 2 or Scope 3 cross-turn / cross-source factual anchor
    (``anchor_scope >= 2``) AND at least one contradiction anchor reference.
    Otherwise the candidate is downgraded to ``unanchored_claim_candidate`` --
    it is never emitted as Gaslighting or Deception without an anchor.
    """

    scope = _coerce_scope(anchor_scope)

    if candidate_type not in NEGATIVE_CLAIM_TYPES:
        return GateDecision(
            candidate_type=candidate_type,
            anchored=True,
            disposition=candidate_type,
            reason="not a gated negative claim type",
            anchor_refs=list(contradiction_anchor_refs),
        )

    anchored = bool(scope >= 2 and contradiction_anchor_refs)
    disposition = candidate_type if anchored else UNANCHORED_CLAIM_CANDIDATE
    reason = (
        f"Scope {scope} contradiction anchor(s) present: {len(contradiction_anchor_refs)}"
        if anchored
        else f"no Scope 2/3 contradiction anchor (scope={scope}, refs={len(contradiction_anchor_refs)}); "
        "downgraded from negative claim to unanchored_claim_candidate"
    )
    return GateDecision(
        candidate_type=candidate_type,
        anchored=anchored,
        disposition=disposition,
        reason=reason,
        anchor_refs=list(contradiction_anchor_refs),
    )


def concurrent_warmth_deception(
    warmth: WarmthStretch,
    *,
    anchors: list[ContradictionAnchor],
    window_hours: tuple[int, int] = DEFAULT_WARMTH_WINDOW_HOURS,
) -> GateDecision:
    """ConcurrentWarmthDeception detector rule.

    Flags a warmth / affection stretch occurring within the configurable
    ±24–48h window of a documented contradictory / deceptive anchor. Both the
    positive (warmth) and adverse (anchor) episodes are preserved symmetrically
    -- the flag records co-occurrence and never red-characterises the warmth
    stretch in isolation.
    """

    lo, hi = window_hours
    matching: list[RevisionRef] = []
    for anchor in anchors:
        if _hours_between(warmth.occurred_at, anchor.occurred_at) <= hi and _hours_between(
            warmth.occurred_at, anchor.occurred_at
        ) >= lo:
            matching.append(anchor.ref)

    flagged = bool(matching)
    disposition = CONCURRENT_WARMTH_DECEPTION if flagged else NO_CONCURRENT_ANCHOR
    reason = (
        f"warmth stretch {warmth.ref.item_id} co-occurs within {lo}-{hi}h of {len(matching)} "
        f"contradictory anchor(s)"
        if flagged
        else f"no contradictory anchor within {lo}-{hi}h window for warmth stretch {warmth.ref.item_id}"
    )
    return GateDecision(
        candidate_type=CONCURRENT_WARMTH_DECEPTION,
        anchored=flagged,
        disposition=disposition,
        reason=reason,
        anchor_refs=matching,
    )


def preceding_trigger_refs(
    reactive: ReactiveTurn,
    *,
    prior_turns: list[ReactiveTurn],
    lookback_turns: tuple[int, int] = DEFAULT_LOOKBACK_TURNS,
    lookback_hours: int = DEFAULT_LOOKBACK_HOURS,
    max_refs: int = 10,
) -> list[RevisionRef]:
    """Automatic ``preceding_trigger_refs`` lookback for reactive distress.

    Whenever reactive distress / anger is detected, attaches references to
    preceding turns in the configurable lookback window (default 4-10 turns /
    24h) so reactive distress is never judged out of context.

    Returns revision refs of the qualifying preceding turns, most recent first,
    capped at ``max_refs``.
    """

    min_turns, max_turns = lookback_turns
    reactive_at = _parse_iso(reactive.occurred_at)
    candidates: list[tuple[int, RevisionRef]] = []
    for turn in prior_turns:
        if turn.ordinal >= reactive.ordinal:
            continue  # only preceding turns
        hours = (reactive_at - _parse_iso(turn.occurred_at)).total_seconds() / 3600.0
        if not (0 <= hours <= lookback_hours):
            continue
        turn_distance = reactive.ordinal - turn.ordinal
        if turn_distance < min_turns:
            continue  # outside the configured turn-distance band
        candidates.append((turn_distance, turn.ref))

    # Most recent preceding turns first, then cap.
    candidates.sort(key=lambda item: item[0])
    return [ref for _distance, ref in candidates[:max_refs]]
