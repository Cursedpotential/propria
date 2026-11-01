"""Bridge retained general PDF extraction results into the AI print-page profile.

Inputs: exact source/result references, tool revision and existing extractor output.
Outputs: decoded AI-context export and its bounded page-profile bytes. Effects: none.
Use after a separate documents.extract-text Activity; this bridge runs no PDF/OCR
engine, fetches no source and does not normalize AI messages.
"""

from __future__ import annotations

import copy
import json

from .native import NativeExport, decode
from .reopen import MAX_FILE_BYTES, MAX_RECORDS, MasterInvalid


def from_extraction(
    source: dict, result: dict, *, tool_id: str, tool_revision: str, original_ref: dict, result_ref: dict
) -> tuple[NativeExport, bytes]:
    """Convert documents.extract-text pages without inventing page or OCR provenance.

    Inputs: source-version receipt, retained extractor result, exact tool revision,
    original/result refs each carrying source_version_id and locator. Outputs:
    native print-page export plus exact derivative input bytes for verification.
    Effects: none. Pick for AI print/PDF ingestion after extraction, not general
    document extraction. Callers retain the original binary and result separately.
    """
    if tool_id != "documents.extract-text" or not isinstance(tool_revision, str) or not tool_revision.strip():
        raise MasterInvalid("AI print bridge requires the page-preserving extractor and its exact revision")
    for ref in (original_ref, result_ref):
        if not isinstance(ref, dict) or any(
            not isinstance(ref.get(k), str) or not ref[k] for k in ("source_version_id", "locator")
        ):
            raise MasterInvalid("AI print bridge requires exact original/result source references")
    pages, stats = result.get("pages"), result.get("stats")
    if (
        not isinstance(pages, list)
        or not pages
        or len(pages) > MAX_RECORDS
        or any(not isinstance(p, str) for p in pages)
    ):
        raise MasterInvalid("extractor pages are missing or not page-local text")
    if (
        not isinstance(stats, dict)
        or type(stats.get("ocr_used")) is not bool
        or not isinstance(stats.get("method"), str)
    ):
        raise MasterInvalid("extractor method/OCR provenance is missing")
    if type(stats.get("page_count")) is not int or stats["page_count"] != len(pages):
        raise MasterInvalid("extractor page count disagrees with retained pages")
    if result.get("text") != "\n".join(pages).strip():
        raise MasterInvalid("extractor aggregate has content not represented by its pages; retain result for review")
    if sum(len(p.encode("utf-8")) for p in pages) > MAX_FILE_BYTES:
        raise MasterInvalid("extracted pages exceed bounded AI print bridge")
    receipt = copy.deepcopy(source)
    receipt["format"] = "print-role-pages"
    provenance = {
        "tool": tool_id,
        "tool_revision": tool_revision,
        "representation": "ocr_text" if stats["ocr_used"] else "pdf_text",
        "original_ref": copy.deepcopy(original_ref),
        "result_ref": copy.deepcopy(result_ref),
        "page_number_basis": "one-based extractor page-array position",
        "region_precision": "page text only; bounding boxes unavailable",
    }
    receipt.setdefault("extensions", {})["propria.extraction"] = provenance
    payload = {
        "extractor_metadata": {k: copy.deepcopy(v) for k, v in result.items() if k not in ("text", "pages")},
        "aggregate_text_projection": "newline-join-pages-then-strip",
        "pages": [{"page": index + 1, "text": text} for index, text in enumerate(pages)],
    }
    raw = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    return decode(receipt, raw)[0], raw
