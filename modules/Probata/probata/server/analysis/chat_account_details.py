"""Normalize only ages and occurrence years supported by exact chat spans."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any


_YEAR = re.compile(r"(?<![\w-])[12][0-9]{3}(?![\w-])")
_THIS_YEAR = re.compile(r"\bthis year\b", re.IGNORECASE)
_OTHER_RELATIVE_YEAR = re.compile(
    r"\b(?:last|next|previous|following) year\b|\byears?\s+(?:ago|earlier|later|from now)\b",
    re.IGNORECASE,
)
_AGE_PREFIX = re.compile(r"\b(?:turn(?:s|ed|ing)?|age(?: of)?|aged)\s+$", re.IGNORECASE)
_AGE_SUFFIX = re.compile(r"^(?:\s+years?\s+old\b|[-‑–]year[-‑–]old\b)", re.IGNORECASE)


def occurrence_year(
    times: Iterable[Mapping[str, Any]],
    *,
    turn_id: str,
    span_start: int,
    span_end: int,
) -> int | None:
    """Resolve agreeing year-precision occurrence expressions in one pinned passage.

    The input rows are already checked against the source. Relative years use
    the recorded statement clock, never the ingestion or processing time.
    """
    years: set[int] = set()
    for time in times:
        start, end = time.get("start"), time.get("end")
        if (
            time.get("clock") != "occurrence"
            or time.get("turn_id") != turn_id
            or type(start) is not int
            or type(end) is not int
            or not span_start <= start < end <= span_end
        ):
            continue
        words = time.get("text")
        if time.get("precision") != "year" or not isinstance(words, str):
            return None

        explicit = {int(value) for value in _YEAR.findall(words)}
        if _OTHER_RELATIVE_YEAR.search(words):
            return None
        if _THIS_YEAR.search(words):
            said_at = time.get("said_at")
            if isinstance(said_at, str):
                try:
                    said_at = datetime.fromisoformat(said_at)
                except ValueError:
                    return None
            if not isinstance(said_at, datetime) or said_at.utcoffset() is None:
                return None
            explicit.add(said_at.year)
        if len(explicit) != 1:
            return None
        years.update(explicit)
    return next(iter(years)) if len(years) == 1 else None


def without_age_date_mentions(
    mentions: Iterable[dict[str, Any]] | None, *, source_text: str, source_start: int = 0
) -> list[dict[str, Any]]:
    """Keep source mentions except DATE labels on explicit numeric ages."""
    kept = []
    for mention in mentions or ():
        start, end = mention.get("start"), mention.get("end")
        if mention.get("label") == "DATE" and type(start) is int and type(end) is int:
            left, right = start - source_start, end - source_start
            if 0 <= left < right <= len(source_text):
                age = source_text[left:right]
                if (
                    age == mention.get("text")
                    and re.fullmatch(r"[0-9]{1,3}", age)
                    and int(age) <= 130
                    and (_AGE_PREFIX.search(source_text[:left]) or _AGE_SUFFIX.match(source_text[right:]))
                ):
                    continue
        kept.append(mention)
    return kept
