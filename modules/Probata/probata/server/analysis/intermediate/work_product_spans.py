"""Exact fenced-content and explicit-draft span detector for recovered works.

Restored from pre-18f167af ai_content.py:1061-1126.
"""

from __future__ import annotations

import re
from typing import Any


def full_work_product_spans(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract complete fenced artifacts and explicitly marked drafts without deduplication.

    Inputs: retained body with native locators. Outputs: complete content and
    exact code-point spans for every occurrence. Effects: none; choose for useful
    artifact content rather than short model quotes. Unmarked prose stays source.
    """
    body = record["body"]
    lines = body.splitlines(keepends=True)
    products, cursor, index = [], 0, 0
    while index < len(lines):
        opening = re.match(r"^[ \t]{0,3}(`{3,}|~{3,})([^\r\n]*)", lines[index])
        if not opening:
            cursor += len(lines[index])
            index += 1
            continue
        start, marker, language = cursor, opening.group(1), opening.group(2).strip()
        content_start = start + len(lines[index])
        cursor = content_start
        index += 1
        content_end, closed = len(body), False
        while index < len(lines):
            line = lines[index]
            if re.fullmatch(
                r"[ \t]{0,3}" + re.escape(marker[0]) + "{" + str(len(marker)) + r",}[ \t]*(?:\r?\n)?", line
            ):
                content_end, closed = cursor, True
                cursor += len(line)
                index += 1
                break
            cursor += len(line)
            index += 1
        products.append(
            {
                "kind": "fenced_content",
                "language": language,
                "closed": closed,
                "body_start": start,
                "body_end": cursor,
                "content": body[start:cursor],
                "inner_body_start": content_start,
                "inner_body_end": content_end,
                "inner_content": body[content_start:content_end],
            }
        )
    markers = list(re.finditer(r"(?im)^[ \t]*(?:#{1,6}[ \t]+)?(?:DRAFT\b[^\r\n]*|Subject:[^\r\n]*)(?:\r?\n|$)", body))
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(body)
        products.append(
            {
                "kind": "explicit_draft_candidate",
                "body_start": marker.start(),
                "body_end": end,
                "content": body[marker.start() : end],
                "closed": None,
                "boundary_method": "next_explicit_draft_marker_or_body_end",
            }
        )
    locator = {k: v for k, v in record.items() if k != "body"}
    products.sort(key=lambda product: (product["body_start"], product["body_end"], product["kind"]))
    return [
        {**product, "occurrence_index": index, "status": "unreviewed_candidate", "locator": locator}
        for index, product in enumerate(products)
    ]


