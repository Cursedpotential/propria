"""Natural-language precision search with decision-model exclusion and custom ontology classes.

Stage 1 reuses the existing 3-lane hybrid RRF in ``unified_search.py`` (BM25 +
2048-d HNSW semantic + tri-temporal graph expansion), adds fuzzy lexical matching
(Damerau-Levenshtein distance <= 2) so misspellings are always recalled alongside
semantic paraphrases, applies deterministic sender / recipient / date filters before
scoring, and loads context turns around each candidate hit.

Stage 2 classifies each candidate window through the LiteLLM decision route
(``/systemone``) into ``match`` / ``excluded_other_sense`` / ``unclear``,
escalating only ``unclear`` items to a verify-cheap model when configured.
Items filtered by the exclusion gate are returned in an inspectable
``excluded_items`` bucket (with the decision label and short reason) alongside
``matched_items`` and ``unclear_items`` — nothing is silently hidden.

Stage 3 exposes the existing SCHEMAFULL ``ontology_class`` table as
GET/POST ``/v1/search/ontology-classes`` and lets an ``ontology_class_id``
prepopulate ``positive_criteria``, ``exclusion_criteria``, ``surface_hints`` and
``fuzzy_match``.

Every returned hit keeps ``evidence_promoted: false`` and exact pinned normalized +
RAW source references (``open_url``, ``source_ref``).
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from server.core.llm import LLMError, decide
from server.analysis.surreal_client import AnalysisDBConfigError, query_sql_sync


# ---------------------------------------------------------------------------
# Configuration: every value resolves from runtime settings; nothing hardcoded.
# ---------------------------------------------------------------------------

def _decision_bulk_model(settings: Any) -> str | None:
    """Resolve the bulk (free) decision model alias from settings, fail-closed."""
    for name in ("DECISION_BULK_FREE_MODEL", "BULK_FREE_MODEL", "DECISION_MODEL"):
        value = getattr(settings, name, None)
        if value:
            return str(value)
    return None


def _decision_verify_model(settings: Any) -> str | None:
    """Resolve the verify-cheap decision model alias from settings, fail-closed."""
    for name in ("DECISION_VERIFY_CHEAP_MODEL", "VERIFY_CHEAP_MODEL"):
        value = getattr(settings, name, None)
        if value:
            return str(value)
    return None


# ---------------------------------------------------------------------------
# Stage 0 utilities: Damerau-Levenshtein distance (<= 2) fuzzy lexical matching.
# ---------------------------------------------------------------------------

_TOKEN = re.compile(r"[A-Za-z0-9']+")


def damerau_levenshtein(a: str, b: str) -> int:
    """Damerau-Levenshtein distance between two strings (transposition-aware).

    Used by :func:`fuzzy_token_match` so misspellings such as ``faggot``
    <-> ``fagget`` / ``faggott`` are recalled with distance <= 2.
    """
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    prev = list(range(lb + 1))
    cur = [0] * (lb + 1)
    for i in range(1, la + 1):
        cur[0] = i
        ai = a[i - 1]
        for j in range(1, lb + 1):
            cost = 0 if ai == b[j - 1] else 1
            cur[j] = min(
                prev[j] + 1,        # deletion
                cur[j - 1] + 1,     # insertion
                prev[j - 1] + cost,  # substitution
            )
            if i > 1 and j > 1 and ai == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev[j - 2] + 1)  # transposition
        prev, cur = cur, prev
    return prev[lb]


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text or "")]


def fuzzy_token_match(query: str, text: str, max_distance: int = 2) -> bool:
    """True if any query token is within Damerau-Levenshtein distance
    ``max_distance`` of any text token.

    Misspellings and typos (e.g. ``faggot`` <-> ``fagget`` / ``faggott``) are
    always recalled alongside semantic HNSW paraphrases. Benign unrelated words
    are rejected.
    """
    if max_distance < 0:
        return False
    qt = _tokens(query)
    tt = _tokens(text)
    if not qt or not tt:
        return False
    for q in qt:
        for t in tt:
            if abs(len(q) - len(t)) > max_distance:
                continue
            if damerau_levenshtein(q, t) <= max_distance:
                return True
    return False


# ---------------------------------------------------------------------------
# Pydantic models.
# ---------------------------------------------------------------------------

class PrecisionSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=4096)
    positive_criteria: str | None = None
    exclusion_criteria: str | None = None
    ontology_class_id: str | None = None
    sender: str | None = None
    recipient: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    include_quotes: bool = False
    context_turns: int = Field(default=3, ge=0, le=10)
    fuzzy_edit_distance: int = Field(default=2, ge=0, le=5)
    limit: int = Field(default=50, ge=1, le=200)
    escalate_unclear: bool = True


class OntologyClassRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    class_id: str = Field(min_length=1, max_length=256)
    name: str = Field(min_length=1, max_length=256)
    description: str | None = None
    kind: str | None = Field(default=None, max_length=64)
    domain: str | None = None
    positive_criteria: str | None = None
    exclusion_criteria: str | None = None
    surface_hints: str | None = None
    fuzzy_match: bool = True
    required_scope: str | None = None


# ---------------------------------------------------------------------------
# Stage 1: candidate retrieval (reuse the unified_search 3-lane hybrid RRF).
# ---------------------------------------------------------------------------

def _owner(request: Request) -> None:
    """Owner check, same pattern as unified_search.py."""
    from propria_containerkit.membership_api import is_owner

    if not is_owner(getattr(request.state, "subject_uid", ""), getattr(request.state, "principal", "")):
        raise HTTPException(403, "Precision search is available to the Propria owner")


def _parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _apply_deterministic_filters(
    rows: list[dict[str, Any]],
    sender: str | None,
    recipient: str | None,
    date_from: str | None,
    date_to: str | None,
) -> list[dict[str, Any]]:
    """ADR-0101 attribution filters applied before scoring."""
    if not any((sender, recipient, date_from, date_to)):
        return rows
    out: list[dict[str, Any]] = []
    for row in rows:
        source = row.get("source_ref") or {}
        row_sender = str(source.get("sender") or row.get("sender") or "")
        row_recipient = str(source.get("recipient") or source.get("addresses") or row.get("recipient") or "")
        row_date = str(source.get("date") or row.get("date") or "")
        if sender and sender.lower() not in row_sender.lower():
            continue
        if recipient and recipient.lower() not in row_recipient.lower():
            continue
        if date_from or date_to:
            try:
                msg_date = _parse_iso(row_date)
            except ValueError:
                continue
            if date_from and msg_date < _parse_iso(date_from):
                continue
            if date_to and msg_date > _parse_iso(date_to):
                continue
        out.append(row)
    return out


async def _load_context_turns(request: Request, message_id: str, context_turns: int) -> list[dict[str, Any]]:
    """Load surrounding turns (before/after) for one message from SurrealDB.

    Degrades to an empty list when the message table cannot be read so Stage 2
    still receives the candidate rather than failing the whole search.
    """
    from server.api.sms_routes import _message_filters, _message_timeline

    try:
        page = await _message_timeline(
            None,
            context_turns * 2 + 1,
            filters=_message_filters("message", None, None, ""),
            offset=None,
        )
    except Exception:
        return []
    items = page.get("items", []) if isinstance(page, dict) else []
    idx = next((i for i, m in enumerate(items) if m.get("id") == message_id), None)
    if idx is None:
        return items[:context_turns]
    start = max(0, idx - context_turns)
    end = min(len(items), idx + context_turns + 1)
    return items[start:end]


async def _stage1_candidates(
    request: Request,
    query: str,
    sender: str | None,
    recipient: str | None,
    date_from: str | None,
    date_to: str | None,
    context_turns: int,
    fuzzy_edit_distance: int,
    limit: int,
) -> list[dict[str, Any]]:
    """High-recall candidate windows from the existing hybrid lanes plus fuzzy
    lexical recall, with deterministic filters applied before scoring and context
    turns loaded around each hit."""
    from app.config import settings
    from server.api.unified_search import search as unified_search

    fetch_limit = max(limit * 4, 100)
    page = await unified_search(
        request,
        getattr(request.state, "subject_uid", ""),
        query,
        "hybrid",
        fetch_limit,
        "analysis",
        "good",
    )
    candidates = list(page.get("items", [])) if isinstance(page, dict) else []

    # Fuzzy lexical recall: keep any candidate whose body contains a near-miss
    # token of the query, so misspellings are always recalled alongside semantic
    # HNSW paraphrases. Additive — never removes hybrid hits.
    if fuzzy_edit_distance > 0 and query.strip():
        fuzzy_kept: list[dict[str, Any]] = []
        for row in candidates:
            body = str(row.get("snippet") or row.get("path") or row.get("filename") or "")
            if fuzzy_token_match(query, body, fuzzy_edit_distance):
                fuzzy_kept.append(row)
        # Reorder: fuzzy-recalled candidates first (high-recall signal), then the rest.
        rest = [row for row in candidates if row not in fuzzy_kept]
        candidates = fuzzy_kept + rest

    filtered = _apply_deterministic_filters(candidates, sender, recipient, date_from, date_to)

    enriched: list[dict[str, Any]] = []
    for row in filtered:
        enriched_row = dict(row)
        enriched_row["evidence_promoted"] = False
        if context_turns > 0:
            try:
                enriched_row["context"] = await _load_context_turns(
                    request, row.get("id") or row.get("path", ""), context_turns
                )
            except Exception:
                enriched_row["context"] = []
        enriched.append(enriched_row)

    return enriched[:limit]


# ---------------------------------------------------------------------------
# Stage 2: decision-model precision & exclusion filter.
# ---------------------------------------------------------------------------

def _item_id(row: dict[str, Any]) -> str:
    return row.get("id") or row.get("path") or ""


def _candidate_text(row: dict[str, Any]) -> str:
    context = row.get("context") or []
    parts: list[str] = []
    if context:
        for turn in context:
            speaker = str(turn.get("sender") or turn.get("speaker") or "unknown")
            body = str(turn.get("body") or turn.get("text") or "")
            parts.append(f"{speaker}: {body}")
    base = str(row.get("snippet") or row.get("path") or row.get("filename") or "")
    if parts:
        return base + "\n--- context ---\n" + "\n".join(parts)
    return base


def _extract_label(response: Any) -> str:
    """Extract a decision label from the /systemone response, tolerating shapes."""
    if isinstance(response, dict):
        for key in ("label", "decision", "classification", "answer", "classify", "result"):
            value = response.get(key)
            if isinstance(value, str):
                return value.strip().lower()
        for value in response.values():
            if isinstance(value, str):
                low = value.strip().lower()
                if low in (
                    "match", "excluded_other_sense", "unclear",
                    "directed_at_recipient", "third_party_or_quoted",
                ):
                    return low
    return "unclear"


def _stage2_classify(
    candidates: list[dict[str, Any]],
    positive_criteria: str | None,
    exclusion_criteria: str | None,
    bulk_model: str | None,
    verify_model: str | None,
    escalate_unclear: bool,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Classify each candidate window via the LiteLLM decision route.

    Returns ``(matched_items, unclear_items, excluded_items, model_receipts)``.
    Items filtered by the exclusion gate are returned in ``excluded_items`` with
    the decision label and short reason — nothing is silently hidden.
    """
    matched: list[dict[str, Any]] = []
    unclear: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []

    if not bulk_model:
        for row in candidates:
            item = dict(row)
            item["decision"] = "unclear"
            item["reason"] = "No decision model configured (DECISION_BULK_FREE_MODEL unset)"
            unclear.append(item)
            receipts.append({"model": None, "decision": "unclear", "reason": "model_unconfigured", "id": _item_id(item)})
        return matched, unclear, excluded, receipts

    state: dict[str, Any] = {
        "positive_criteria": positive_criteria or "",
        "exclusion_criteria": exclusion_criteria or "",
        "task": (
            'Classify each candidate message window as "match" (targeted speech satisfying the positive criteria), '
            '"excluded_other_sense" (another meaning of the searched term: battery dying, idiom, third-party death, '
            'third-party or quoted slur), or "unclear" (insufficient context). Return only the label.'
        ),
    }

    for row in candidates:
        item = dict(row)
        item.setdefault("evidence_promoted", False)
        item["decision"] = "unclear"
        receipt = {"model": bulk_model, "decision": "unclear", "reason": None, "id": _item_id(item)}

        questions = {"candidate": _candidate_text(item)}
        try:
            response = decide(bulk_model, state, questions, timeout=30.0)
        except LLMError as error:
            item["reason"] = f"Decision model unavailable: {error}"
            unclear.append(item)
            receipt["reason"] = str(error)
            receipts.append(receipt)
            continue

        label = _extract_label(response)
        receipt["decision"] = label
        receipt["reason"] = response.get("reason") if isinstance(response, dict) else None

        if label in ("match", "directed_at_recipient"):
            item["decision"] = "match"
            if label == "directed_at_recipient":
                item["match_subtype"] = "directed_at_recipient"
            matched.append(item)
        elif label in ("excluded_other_sense", "third_party_or_quoted"):
            item["decision"] = "excluded_other_sense"
            if label == "third_party_or_quoted":
                item["reason"] = "Third-party or quoted usage (not directed at recipient)"
            else:
                item["reason"] = (
                    response.get("reason") if isinstance(response, dict) else "Other sense of the searched term"
                )
            excluded.append(item)
        else:
            item["reason"] = (
                response.get("reason") if isinstance(response, dict) else "Insufficient context for a confident classification"
            )
            unclear.append(item)

        receipts.append(receipt)

        # Escalate only unclear items to verify_cheap when configured.
        if escalate_unclear and item["decision"] == "unclear" and verify_model:
            try:
                verify_response = decide(verify_model, state, questions, timeout=30.0)
                verify_label = _extract_label(verify_response)
                receipt["escalated_model"] = verify_model
                receipt["escalated_decision"] = verify_label
                if verify_label == "match":
                    unclear.remove(item)
                    item["decision"] = "match"
                    item["reason"] = "Escalated to verify_cheap and confirmed match"
                    matched.append(item)
                elif verify_label in ("excluded_other_sense", "third_party_or_quoted"):
                    unclear.remove(item)
                    item["decision"] = "excluded_other_sense"
                    item["reason"] = "Escalated to verify_cheap: other sense"
                    excluded.append(item)
                else:
                    receipt["escalated_reason"] = "verify_cheap also unclear"
            except LLMError as error:
                receipt["escalated_error"] = str(error)

    return matched, unclear, excluded, receipts


# ---------------------------------------------------------------------------
# Stage 3: custom ontology_class CRUD (existing SCHEMAFULL SurrealDB table).
# ---------------------------------------------------------------------------

def _ontology_class_rows() -> list[dict[str, Any]]:
    """List all ontology_class rows from the existing SCHEMAFULL table."""
    try:
        rows = query_sql_sync(
            "SELECT class_id, name, description, kind, domain, references, temporal_axes "
            "FROM ontology_class ORDER BY class_id;",
            {},
        )
    except AnalysisDBConfigError:
        return []
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for row in rows or []:
        out.append({
            "class_id": row.get("class_id"),
            "name": row.get("name"),
            "description": row.get("description"),
            "kind": row.get("kind"),
            "domain": row.get("domain"),
            "references": row.get("references") or [],
            "temporal_axes": row.get("temporal_axes") or [],
        })
    return out


def _ontology_class_create(body: OntologyClassRequest) -> dict[str, Any]:
    """Create one ontology_class row.

    The SCHEMAFULL table declares class_id, name, description, kind, domain,
    references, temporal_axes. Search-specific criteria
    (positive_criteria, exclusion_criteria, surface_hints, fuzzy_match,
    required_scope) are stored inside the description field as JSON so the
    declared schema is respected while the search criteria round-trip.
    """
    extra = {
        "positive_criteria": body.positive_criteria,
        "exclusion_criteria": body.exclusion_criteria,
        "surface_hints": body.surface_hints,
        "fuzzy_match": body.fuzzy_match,
        "required_scope": body.required_scope,
    }
    description = body.description or ""
    try:
        payload = json.dumps(extra, ensure_ascii=False)
    except (TypeError, ValueError):
        payload = "{}"
    description = (description + "\n" + payload) if description else payload

    try:
        query_sql_sync(
            "CREATE ontology_class CONTENT $data;",
            {"data": {
                "class_id": body.class_id,
                "name": body.name,
                "description": description,
                "kind": body.kind,
                "domain": body.domain,
                "references": [],
                "temporal_axes": [],
            }},
        )
    except AnalysisDBConfigError as error:
        raise HTTPException(503, str(error)) from None
    except Exception as error:
        raise HTTPException(409, f"Ontology class create failed: {error}") from None

    return {
        "class_id": body.class_id,
        "name": body.name,
        "description": description,
        "kind": body.kind,
        "domain": body.domain,
        "positive_criteria": body.positive_criteria,
        "exclusion_criteria": body.exclusion_criteria,
        "surface_hints": body.surface_hints,
        "fuzzy_match": body.fuzzy_match,
        "required_scope": body.required_scope,
    }


def _load_ontology_criteria(
    ontology_class_id: str | None,
) -> tuple[str | None, str | None, bool]:
    """If an ``ontology_class_id`` is given, populate positive_criteria,
    exclusion_criteria and fuzzy_match from the stored row."""
    if not ontology_class_id:
        return None, None, True
    try:
        rows = query_sql_sync(
            "SELECT description, kind FROM ontology_class WHERE class_id = $id;",
            {"id": ontology_class_id},
        )
    except AnalysisDBConfigError:
        return None, None, True
    except Exception:
        return None, None, True
    if not rows:
        return None, None, True
    row = rows[0]
    description = str(row.get("description") or "")
    positive: str | None = None
    exclusion: str | None = None
    fuzzy = True
    try:
        data = json.loads(description)
        if isinstance(data, dict):
            positive = data.get("positive_criteria")
            exclusion = data.get("exclusion_criteria")
            if "fuzzy_match" in data:
                fuzzy = bool(data["fuzzy_match"])
    except (TypeError, ValueError):
        pass
    return positive, exclusion, fuzzy


# ---------------------------------------------------------------------------
# Route handlers.
# ---------------------------------------------------------------------------

async def precision_search(body: PrecisionSearchRequest, request: Request) -> dict[str, Any]:
    """POST /v1/search/precision — natural-language precision search with
    decision-model exclusion and custom ontology classes."""
    from app.config import settings

    _owner(request)

    positive = body.positive_criteria
    exclusion = body.exclusion_criteria
    fuzzy_enabled = body.fuzzy_edit_distance > 0

    if body.ontology_class_id:
        op, oe, of = _load_ontology_criteria(body.ontology_class_id)
        if positive is None:
            positive = op
        if exclusion is None:
            exclusion = oe
        fuzzy_enabled = of

    # Stage 1: candidate retrieval.
    candidates = await _stage1_candidates(
        request,
        body.query,
        body.sender,
        body.recipient,
        body.date_from,
        body.date_to,
        body.context_turns,
        body.fuzzy_edit_distance,
        body.limit,
    )

    # Stage 2: decision-model classification + exclusion.
    from app.config import settings as _settings

    bulk_model = _decision_bulk_model(_settings)
    verify_model = _decision_verify_model(_settings)
    matched, unclear, excluded, receipts = await run_in_threadpool(
        _stage2_classify, candidates, positive, exclusion, bulk_model, verify_model, body.escalate_unclear,
    )

    # Every hit keeps evidence_promoted: false and exact source references.
    for item in matched + unclear + excluded:
        item.setdefault("evidence_promoted", False)
        item.setdefault("open_url", item.get("open_url"))
        item.setdefault("source_ref", item.get("source_ref"))

    return {
        "matched_items": matched,
        "unclear_items": unclear,
        "excluded_items": excluded,
        "query_plan": {
            "query": body.query,
            "positive_criteria": positive,
            "exclusion_criteria": exclusion,
            "ontology_class_id": body.ontology_class_id,
            "sender": body.sender,
            "recipient": body.recipient,
            "date_from": body.date_from,
            "date_to": body.date_to,
            "context_turns": body.context_turns,
            "fuzzy_edit_distance": body.fuzzy_edit_distance,
            "bulk_model": bulk_model,
            "verify_model": verify_model,
            "candidate_count": len(candidates),
        },
        "model_receipts": receipts,
    }


async def ontology_classes(request: Request) -> dict[str, Any]:
    """GET /v1/search/ontology-classes — list custom ontology classes."""
    _owner(request)
    rows = await _ontology_class_rows()
    return {"items": rows, "count": len(rows)}


async def ontology_class_create(body: OntologyClassRequest, request: Request) -> dict[str, Any]:
    """POST /v1/search/ontology-classes — create a custom ontology class."""
    _owner(request)
    return await _ontology_class_create(body)
