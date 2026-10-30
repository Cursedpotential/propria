"""Build deterministic source-backed dataset compilation artifacts.

Inputs: a pinned canonical dataset snapshot. Outputs: cited wiki, tree, graph,
mindmap and date-mention views. Effects: none; Activities own publication and no
model claims, event times or global graph vocabulary are inferred here.
"""

import re
from datetime import date

from .store import DatasetError


def valid_date(value: str) -> bool:
    """Validate a calendar expression without inventing an event occurrence time.

    Inputs: literal ISO-shaped source expression. Outputs: calendar validity.
    Effects: none; invalid expressions remain separately cited raw mentions.
    """
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def compile_content(value: dict, request: dict) -> tuple[dict, list[dict], int, int]:
    """Build deterministic source-cited views over enabled published chunk generations.

    Inputs: exact dataset snapshot and compilation run. Outputs: five template
    bodies, complete source pins/counts. Effects: none; graph edges express actual
    containment/support, date mentions remain mentions and no legal facts are inferred.
    """
    documents = [
        row
        for row in value["documents"].values()
        if row["status"] != "deleted"
        and row["enabled"]
        and (not request.get("document_id") or row["id"] == request["document_id"])
    ]
    ids = {row["id"] for row in documents}
    chunks = [
        row
        for row in value["chunks"].values()
        if row["document_id"] in ids
        and row["enabled"]
        and row["status"] == "active"
        and (
            row.get("origin") == "manual"
            or row["generation_id"] == value["documents"][row["document_id"]]["generation_id"]
        )
    ]
    chunks.sort(key=lambda row: (row["document_id"], row["ordinal"], row["id"]))
    if not chunks:
        raise DatasetError("Compile requires enabled, published source generations", 409)
    documents = [
        row for row in documents if any(chunk["document_id"] == row["id"] for chunk in chunks)
    ]
    if len(chunks) > min(request.get("max_chunks") or 4096, 4096) or len(documents) > 1024:
        raise DatasetError("Compilation exceeds the explicit document/chunk bound", 413)
    citations = [
        {
            "chunk_id": row["id"],
            "chunk_revision": row["revision"],
            "document_id": row["document_id"],
            "generation_id": row["generation_id"],
            "source": row["source"],
            "locator": row["locator"],
        }
        for row in chunks
    ]
    by_document = [
        {
            "document_id": row["id"],
            "name": row["name"],
            "generation_id": row["generation_id"],
            "generation_ids": sorted(
                {chunk["generation_id"] for chunk in chunks if chunk["document_id"] == row["id"]}
            ),
            "chunk_ids": [chunk["id"] for chunk in chunks if chunk["document_id"] == row["id"]],
        }
        for row in documents
    ]
    nodes = (
        [{"id": value["id"], "type": "dataset", "label": value["name"]}]
        + [{"id": row["id"], "type": "document", "label": row["name"]} for row in documents]
        + [
            {"id": row["id"], "type": "chunk", "label": f"Chunk {row['ordinal'] + 1}"}
            for row in chunks
        ]
    )
    edges = [
        {"source": value["id"], "target": row["id"], "predicate": "contains"} for row in documents
    ] + [
        {
            "source": row["document_id"],
            "target": row["id"],
            "predicate": "contains",
            "citation_chunk_id": row["id"],
        }
        for row in chunks
    ]
    mentions = [
        {
            "date_text": match.group(0),
            "kind": "date_mention",
            "occurred_at": None,
            "precision": "day",
            "calendar_valid": valid_date(match.group(0)),
            "chunk_id": row["id"],
            "document_id": row["document_id"],
            "chunk_char_start": match.start(),
            "chunk_char_end": match.end(),
        }
        for row in chunks
        for match in re.finditer(r"\b\d{4}-\d{2}-\d{2}\b", row["content"])
    ]
    base = {
        "contract": "dataset-compilation-v1",
        "dataset_id": value["id"],
        "source_dataset_revision": value["revision"],
        "request_id": request["request_id"],
        "config": value["config"],
        "citations": citations,
        "inference": "none",
    }
    bodies = {
        "wiki": base
        | {
            "template_id": "source-excerpt-wiki-v1",
            "sections": [
                {
                    "document_id": row["document_id"],
                    "chunk_id": row["id"],
                    "excerpt": row["content"][:500],
                    "excerpt_char_start": 0,
                    "excerpt_char_end": min(500, len(row["content"])),
                    "source_length": len(row["content"]),
                }
                for row in chunks
            ],
        },
        "tree": base
        | {
            "template_id": "source-containment-tree-v1",
            "root": {"dataset_id": value["id"], "documents": by_document},
        },
        "graph": base
        | {
            "template_id": "source-containment-graph-v1",
            "nodes": nodes,
            "edges": edges,
            "vocabulary_scope": "containment projection only; canonical graph vocabulary unchanged",
        },
        "mindmap": base
        | {
            "template_id": "source-document-mindmap-v1",
            "root": {"label": value["name"], "branches": by_document},
        },
        "timeline": base
        | {
            "template_id": "explicit-date-mentions-v1",
            "entries": sorted(
                (item for item in mentions if item["calendar_valid"]),
                key=lambda item: item["date_text"],
            ),
            "unvalidated_date_mentions": [item for item in mentions if not item["calendar_valid"]],
            "undated_chunk_ids": [
                row["id"] for row in chunks if not any(m["chunk_id"] == row["id"] for m in mentions)
            ],
            "date_policy": "Mention order only; no event occurrence time inferred",
        },
    }
    return bodies, [row["source"] for row in documents], len(chunks), len(documents)
