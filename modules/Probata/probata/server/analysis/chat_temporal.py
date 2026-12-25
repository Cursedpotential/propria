"""Bounded fuzzy relative-date matching and non-destructive retelling reconciliation.

Never defaults occurrence dates to ingestion/import time or statement time, never collapses
competing or repeated retellings, and never forces a midpoint on incompatible ranges.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_WORDS_TO_NUM = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_US_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_MONTH_DAY_YEAR = re.compile(
    r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+"
    r"(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b",
    re.IGNORECASE,
)
_MONTH_YEAR = re.compile(
    r"\b(?:(early|mid|late)\s+)?"
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+"
    r"(\d{4})\b",
    re.IGNORECASE,
)
_EXACT_YEAR = re.compile(r"(?<![\w-])([12]\d{3})(?![\w-])")
_FUZZY_REL = re.compile(
    r"\b(?P<approx>about|around|roughly|approximately|approx\.?|maybe|nearly)?\s*"
    r"(?:(?P<couple>a\s+couple(?:\s+of)?)|(?P<few>a\s+few)|"
    r"(?P<num>\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve))\s+"
    r"(?P<unit>days?|weeks?|months?|years?)\s+"
    r"(?P<dir>before|earlier|ago|prior\s+to|after|later)\b",
    re.IGNORECASE,
)
_DAY_WORDS = re.compile(r"\b(today|yesterday|last\s+weekend|last\s+week|last\s+month|last\s+year|this\s+year)\b", re.IGNORECASE)
_UNANCHORED_EVENT_REL = re.compile(r"\b(?:before|after|during|around)\s+the\s+(?:call|hearing|meeting|visit|argument|incident|exchange)\b", re.IGNORECASE)
_NEGATION = re.compile(r"\b(?:no|not|never|didn't|did not|wasn't|was not|hadn't|neither|denied)\b", re.IGNORECASE)
_STOPWORDS = frozenset({
    "the", "and", "that", "this", "with", "from", "about", "around", "before", "after",
    "there", "their", "they", "them", "when", "where", "what", "which", "said", "told",
    "weeks", "week", "days", "day", "months", "month", "years", "year", "into", "onto",
})


def parse_zoned_datetime(value: str | datetime | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    elif isinstance(value, datetime):
        dt = value
    else:
        return None
    if dt.utcoffset() is None:
        return None
    return dt


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _day_bounds(year: int, month: int, day: int, tz) -> tuple[datetime, datetime]:
    start = datetime(year, month, day, 0, 0, 0, tzinfo=tz)
    end = datetime(year, month, day, 23, 59, 59, tzinfo=tz)
    return start, end


def _unknown(raw: str, reason: str, precision: str = "unknown", **extra: Any) -> dict[str, Any]:
    return {
        "precision": precision,
        "start": None,
        "end": None,
        "stated_words": raw,
        "basis": reason,
        "unresolved_note": reason,
        **extra,
    }


def _find_anchor(
    entry: Mapping[str, Any],
    said_at: datetime | None,
    anchor_times: Sequence[Mapping[str, Any]],
) -> tuple[datetime | None, str | None, str]:
    rel = entry.get("relative_to")
    if rel is not None:
        for candidate in anchor_times:
            if candidate.get("source_role") == "assistant":
                continue
            if candidate.get("ref") == rel or candidate.get("source") == rel:
                resolved = parse_zoned_datetime(candidate.get("start") or candidate.get("anchor_at"))
                if resolved is not None:
                    return resolved, candidate.get("item_id"), "explicit_in_text_anchor"
                return None, None, "Referenced in-text anchor is unresolved"
        return None, None, "Relative anchor is unresolved or context-only"
    if said_at is not None:
        return said_at, None, "statement_clock"
    return None, None, "Missing offset-bearing statement timestamp or anchor"


def resolve_temporal_expression(
    entry: Mapping[str, Any],
    *,
    said_at: str | datetime | None,
    anchor_times: Sequence[Mapping[str, Any]] = (),
    tz_name: str | None = None,
    tz_source: str | None = None,
) -> dict[str, Any]:
    """Resolve one source-pinned temporal phrase into a bounded time_bound or explicit unknown."""
    raw = str(entry.get("text") or entry.get("stated_words") or "").strip()
    if not raw:
        return _unknown("", "Empty temporal expression")

    anchor_dt = parse_zoned_datetime(said_at)
    tz = anchor_dt.tzinfo if anchor_dt is not None else UTC
    anchor_offset = anchor_dt.utcoffset() if anchor_dt is not None else None
    offset_min = int(anchor_offset.total_seconds() // 60) if anchor_offset is not None else None

    if _UNANCHORED_EVENT_REL.search(raw) and not entry.get("relative_to"):
        return _unknown(raw, "Event-relative phrase has no resolved dated anchor", precision="relative")

    for pat, order in ((_ISO_DATE, "ymd"), (_US_DATE, "mdy")):
        m = pat.search(raw)
        if m:
            try:
                if order == "ymd":
                    y, mo, d = int(m[1]), int(m[2]), int(m[3])
                else:
                    mo, d, y = int(m[1]), int(m[2]), int(m[3])
                s, e = _day_bounds(y, mo, d, tz)
                return {
                    "precision": "exact",
                    "start": _iso(s),
                    "end": _iso(e),
                    "stated_words": raw,
                    "basis": "Explicit calendar date in source wording",
                    "tz_name": tz_name,
                    "tz_offset_min": offset_min,
                    "tz_source": tz_source or ("statement_offset" if anchor_dt else None),
                }
            except ValueError:
                return _unknown(raw, "Invalid calendar date in source wording")

    m_mdy = _MONTH_DAY_YEAR.search(raw)
    if m_mdy:
        mo = _MONTHS[m_mdy[1].lower()]
        try:
            s, e = _day_bounds(int(m_mdy[3]), mo, int(m_mdy[2]), tz)
            return {
                "precision": "day",
                "start": _iso(s),
                "end": _iso(e),
                "stated_words": raw,
                "basis": "Explicit month-day-year in source wording",
                "tz_name": tz_name,
                "tz_offset_min": offset_min,
                "tz_source": tz_source or ("statement_offset" if anchor_dt else None),
            }
        except ValueError:
            return _unknown(raw, "Invalid month-day-year in source wording")

    m_my = _MONTH_YEAR.search(raw)
    if m_my:
        part, mo, y = (m_my[1] or "").lower(), _MONTHS[m_my[2].lower()], int(m_my[3])
        last_day = calendar.monthrange(y, mo)[1]
        if part == "early":
            d1, d2, prec = 1, 10, "range"
        elif part == "mid":
            d1, d2, prec = 11, 20, "range"
        elif part == "late":
            d1, d2, prec = 21, last_day, "range"
        else:
            d1, d2, prec = 1, last_day, "month"
        s = datetime(y, mo, d1, 0, 0, 0, tzinfo=tz)
        e = datetime(y, mo, d2, 23, 59, 59, tzinfo=tz)
        return {
            "precision": prec,
            "start": _iso(s),
            "end": _iso(e),
            "stated_words": raw,
            "basis": f"Month-level source wording ({part or 'full month'})",
            "tz_name": tz_name,
            "tz_offset_min": offset_min,
            "tz_source": tz_source or ("statement_offset" if anchor_dt else None),
        }

    m_rel = _FUZZY_REL.search(raw)
    if m_rel:
        ref_dt, ref_id, ref_note = _find_anchor(entry, anchor_dt, anchor_times)
        if ref_dt is None:
            return _unknown(raw, ref_note, precision="relative")
        if m_rel.group("couple"):
            qty, fuzzy = 2, True
        elif m_rel.group("few"):
            qty, fuzzy = 3, True
        else:
            token = m_rel.group("num").lower()
            qty = int(token) if token.isdigit() else _WORDS_TO_NUM[token]
            fuzzy = bool(m_rel.group("approx"))
        unit = m_rel.group("unit").lower().rstrip("s")
        direction = -1 if m_rel.group("dir").lower() in {"before", "earlier", "ago", "prior to"} else 1
        unit_days = {"day": 1, "week": 7, "month": 30, "year": 365}[unit]
        nominal_days = qty * unit_days
        if fuzzy:
            pad_days = max(2, round(0.25 * nominal_days))
        else:
            pad_days = 1 if unit in {"day", "week"} else max(2, round(0.15 * nominal_days))
        lo_days = max(0, nominal_days - pad_days)
        hi_days = nominal_days + pad_days
        if direction < 0:
            start_dt = ref_dt - timedelta(days=hi_days)
            end_dt = ref_dt - timedelta(days=lo_days)
        else:
            start_dt = ref_dt + timedelta(days=lo_days)
            end_dt = ref_dt + timedelta(days=hi_days)
        tz_pad_note = ""
        if ref_dt.utcoffset() == timedelta(0) and not tz_source:
            start_dt -= timedelta(hours=12)
            end_dt += timedelta(hours=12)
            tz_pad_note = "; +/-12h speaker timezone uncertainty"
        prefix = "~" if fuzzy else ""
        sign = "-" if direction < 0 else "+"
        ref_offset = ref_dt.utcoffset()
        return {
            "precision": "relative",
            "start": _iso(start_dt),
            "end": _iso(end_dt),
            "stated_words": raw,
            "relative_offset": f"{prefix}{sign}{qty}{unit[0]}",
            "relative_anchor": ref_id,
            "basis": f"Bounded relative proposal from {ref_note}{tz_pad_note}",
            "tz_name": tz_name,
            "tz_offset_min": int(ref_offset.total_seconds() // 60) if ref_offset is not None else None,
            "tz_source": tz_source or ("statement_offset" if ref_note == "statement_clock" else "anchor_offset"),
        }

    m_day = _DAY_WORDS.search(raw)
    if m_day:
        phrase = " ".join(m_day.group(1).lower().split())
        ref_dt, ref_id, ref_note = _find_anchor(entry, anchor_dt, anchor_times)
        if ref_dt is None:
            return _unknown(raw, ref_note, precision="relative")
        if phrase in {"today", "yesterday"}:
            target = ref_dt if phrase == "today" else ref_dt - timedelta(days=1)
            s, e = _day_bounds(target.year, target.month, target.day, ref_dt.tzinfo)
            note = "statement_offset"
            if ref_dt.utcoffset() == timedelta(0) and not tz_source:
                s -= timedelta(hours=12)
                e += timedelta(hours=12)
                note = "statement_offset_with_tz_padding"
            return {
                "precision": "day" if tz_source or ref_dt.utcoffset() != timedelta(0) else "relative",
                "start": _iso(s),
                "end": _iso(e),
                "stated_words": raw,
                "relative_offset": "0d" if phrase == "today" else "-1d",
                "relative_anchor": ref_id,
                "basis": f"Relative day from {ref_note}",
                "tz_name": tz_name,
                "tz_offset_min": offset_min,
                "tz_source": tz_source or note,
            }
        if phrase == "last weekend":
            # Most recent Saturday-Sunday strictly before ref_dt's weekday
            days_since_sunday = (ref_dt.weekday() + 1) % 7 or 7
            sun = ref_dt - timedelta(days=days_since_sunday)
            sat = sun - timedelta(days=1)
            s = datetime(sat.year, sat.month, sat.day, 0, 0, 0, tzinfo=ref_dt.tzinfo)
            e = datetime(sun.year, sun.month, sun.day, 23, 59, 59, tzinfo=ref_dt.tzinfo)
            return {
                "precision": "range",
                "start": _iso(s),
                "end": _iso(e),
                "stated_words": raw,
                "relative_offset": "-1weekend",
                "relative_anchor": ref_id,
                "basis": "Preceding calendar weekend proposal from statement clock",
                "tz_name": tz_name,
                "tz_offset_min": offset_min,
                "tz_source": tz_source or "statement_offset",
            }
        if phrase == "this year":
            s = datetime(ref_dt.year, 1, 1, 0, 0, 0, tzinfo=ref_dt.tzinfo)
            e = datetime(ref_dt.year, 12, 31, 23, 59, 59, tzinfo=ref_dt.tzinfo)
            return {
                "precision": "year",
                "start": _iso(s),
                "end": _iso(e),
                "stated_words": raw,
                "relative_offset": "0y",
                "relative_anchor": ref_id,
                "basis": "Statement year from offset-bearing statement clock",
                "tz_name": tz_name,
                "tz_offset_min": offset_min,
                "tz_source": tz_source or "statement_offset",
            }
        return _unknown(raw, f"Coarse relative phrase {phrase!r} kept as open proposal", precision="relative")

    years = [int(y) for y in _EXACT_YEAR.findall(raw)]
    if len(years) == 1:
        y = years[0]
        s = datetime(y, 1, 1, 0, 0, 0, tzinfo=tz)
        e = datetime(y, 12, 31, 23, 59, 59, tzinfo=tz)
        return {
            "precision": "year",
            "start": _iso(s),
            "end": _iso(e),
            "stated_words": raw,
            "basis": "Year-precision source wording",
            "tz_name": tz_name,
            "tz_offset_min": offset_min,
            "tz_source": tz_source or ("statement_offset" if anchor_dt else None),
        }

    return _unknown(raw, "Unresolved temporal wording", precision=str(entry.get("precision") or "unknown"))


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z]{3,}", text.casefold()) if t not in _STOPWORDS}


def _places(candidate: Mapping[str, Any]) -> set[str]:
    mentions = candidate.get("mentions") or candidate.get("payload", {}).get("mentions") or []
    return {
        str(m.get("text") or "").strip().casefold()
        for m in mentions
        if m.get("label") in {"GPE", "LOC", "FAC"} and str(m.get("text") or "").strip()
    }


def _interval(candidate: Mapping[str, Any]) -> tuple[datetime, datetime] | None:
    tb = candidate.get("occurred_stated") or candidate.get("payload", {}).get("occurred_stated") or {}
    s = parse_zoned_datetime(tb.get("start"))
    e = parse_zoned_datetime(tb.get("end"))
    if s is not None and e is not None and s <= e:
        return s, e
    return None


def propose_event_reconciliations(candidates: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Propose non-destructive event comparisons across distinct source-account occurrences."""
    proposals: list[dict[str, Any]] = []
    items = list(candidates)
    for i in range(len(items)):
        a = items[i]
        a_id = str(a.get("candidate_id") or a.get("id") or i)
        a_text = str(a.get("exact_text") or a.get("statement") or "")
        a_toks = _tokens(a_text)
        a_places = _places(a)
        a_neg = bool(_NEGATION.search(a_text))
        a_int = _interval(a)
        for j in range(i + 1, len(items)):
            b = items[j]
            b_id = str(b.get("candidate_id") or b.get("id") or j)
            if a_id == b_id:
                continue
            b_text = str(b.get("exact_text") or b.get("statement") or "")
            b_toks = _tokens(b_text)
            b_places = _places(b)
            b_neg = bool(_NEGATION.search(b_text))
            b_int = _interval(b)

            shared = sorted(a_toks & b_toks)
            if not shared and not (a_places & b_places):
                continue

            conflicts: list[str] = []
            if a_neg != b_neg:
                conflicts.append("Polarity or negation differs between accounts")
            if a_places and b_places and not (a_places & b_places):
                conflicts.append(f"Incompatible places: {sorted(a_places)} vs {sorted(b_places)}")

            intersection: dict[str, Any] | None = None
            if a_int and b_int:
                lo = max(a_int[0], b_int[0])
                hi = min(a_int[1], b_int[1])
                if lo > hi:
                    conflicts.append(
                        f"Disjoint reported intervals: [{_iso(a_int[0])}, {_iso(a_int[1])}] vs [{_iso(b_int[0])}, {_iso(b_int[1])}]"
                    )
                elif not conflicts:
                    intersection = {
                        "precision": "range",
                        "start": _iso(lo),
                        "end": _iso(hi),
                        "basis": "Compatible intersection of independently reported intervals",
                    }

            resolution = "defer" if conflicts else ("same_event" if (len(shared) >= 2 or intersection is not None) else "related_distinct")
            proposals.append({
                "candidate_a_id": a_id,
                "candidate_b_id": b_id,
                "compared_event_refs": [a_id, b_id],
                "proposed_resolution": resolution,
                "shared_features": shared,
                "conflict_features": conflicts,
                "proposed_interval_intersection": intersection,
                "rationale": (
                    "Incompatible details retained as competing alternatives; no merge or midpoint"
                    if conflicts else
                    "Proposed candidate cluster across separate source occurrences; no source merge"
                ),
            })
    return proposals
