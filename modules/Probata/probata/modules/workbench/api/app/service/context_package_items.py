"""Build review items from original package artifacts without discarding source metadata.

Inputs: complete artifact rows, the exact registered source and current corrections.
Outputs: review items carrying all fields, edges, source pins and supported actions,
plus the inherited placement descriptor. Effects: none (pure functions).
"""
from urllib.parse import quote

IMMUTABLE_FIELDS = ["body", "messages", "turns", "raw_body", "full_text", "message_body", "content", "text", "payload", "raw_reply", "reply", "replies"]


def placement(row: dict) -> dict:
    """Carry persisted placement and its basis without classifying by extension.

    Input: registered source row. Output: inherited placement descriptor. Effects:
    none; unresolved identity stays visible and never becomes a fabricated category.
    """
    return {"domain": row.get("domain"), "category": row.get("category"), "path": row.get("path"),
            "basis": row.get("classification_basis"), "unresolved": not bool(row.get("category")),
            "inherited_from": row.get("package_ref") or row["source_ref"]}


def edges(fields: dict) -> list[dict]:
    """Expose actual relationship arrays unchanged, including unknown relation kinds.

    Input: complete artifact. Output: stored edge objects only. Effects: none;
    no attachment, chronological or identity edge is fabricated for display.
    """
    rows = []
    for key, value in fields.items():
        if key in ("edges", "relations", "relationships") and isinstance(value, list):
            rows.extend(edge for edge in value if isinstance(edge, dict))
        elif isinstance(value, dict):
            rows.extend(edges(value))
        elif isinstance(value, list):
            for child in value:
                if isinstance(child, dict):
                    rows.extend(edges(child))
    return rows


def item(row: dict, source: dict, section: str, index: int, correction: dict | None, handle: str) -> dict:
    """Wrap one original artifact without discarding native metadata or source pins.

    Inputs: complete row, exact source and current correction. Output: review item
    with all fields/edges and supported actions. Effects: none; observations remain
    separate from owner corrections and committed interpretations.
    """
    fields = row.get("fields", row)
    identity = str(row.get("id") or row.get("candidate_id") or row.get("record_id") or row.get("node_id") or row.get("chunk_ref") or row.get("edge_id") or row.get("work_product_ref") or (row.get("content_key") if section == "chunks" else None) or
                   (f"native-record:{source['source_version_ref']}:{row['ordinal']}" if "ordinal" in row else f"{section}:{index}"))
    native = fields.get("native", fields)
    candidate = fields.get("attrs", {}).get("candidate", {}) if isinstance(fields.get("attrs"), dict) else {}
    if not isinstance(candidate, dict):
        candidate = {}
    canonical = fields.get("source_raw_table") == "context.source_version" and bool(candidate.get("source_ref")) and bool(row.get("content_sha256"))
    working_candidate = identity.startswith(("candidate_entity:", "candidate_event:", "candidate_fact:"))
    if not isinstance(native, dict):
        native = fields
    locator = native.get("source_locator") or fields.get("source_locator_ref") or fields.get("locator_ref") or fields.get("source_span") or {"artifact_id": identity, "section": section}
    if canonical:
        locator = {"native_json_pointer": candidate.get("native_json_pointer"), "source_span": candidate.get("source_span"),
                   "span_unit": candidate.get("span_unit"), "prepared_ref": candidate.get("prepared_ref")}
    refs = row.get("source_refs") or fields.get("source_refs") or fields.get("source_pins") or [{"source_ref": source["source_ref"],
        "source_version_ref": source["source_version_ref"], "locator": locator}]
    root = {"source_ref": source["source_ref"], "source_version_ref": source["source_version_ref"], "locator": locator}
    if canonical:
        root.update(source_sha256=candidate.get("source_sha256"), provider_version_id=candidate.get("version_id"))
    if root not in refs:
        refs = [root, *refs]
    current = correction.get("corrected_value", {}) if correction else {}
    revision = correction["correction_ref"] if correction else ""
    state = current.get("review_state", row.get("review_state", "unreviewed"))
    if fields.get("review_state") == "superseded":
        state = "superseded"
    metadata_item = section == "allmetadata"
    operations = ["metadata"] if metadata_item else ["edit", "accept", "reject", "commit"]
    capabilities = []
    for operation in operations:
        allowed = operation != "commit" or state == "accepted"
        reason = "Accept the inspected proposal revision before interpretation commit"
        if working_candidate and not canonical:
            allowed = False
            reason = "This normalized or retained-source candidate uses its existing extraction review/commit route"
        if state in {"superseded", "committed"} or (canonical and state in {"approved", "rejected"}):
            allowed = False
            reason = "Historical candidate revision is preserved for inspection"
        # Native message/chunk text is immutable source data; corrections are
        # bounded assertions, never copies of those full source fields.
        capabilities.append({"operation": operation, "available": allowed,
          "immutable_fields": IMMUTABLE_FIELDS,
          "path": f"/api/context/packages/{quote(handle, safe='')}/review", "method": "POST",
          "body": {"operation": operation, "item_id": row.get("review_item_id", identity), "revision": revision, "source_refs": refs,
                   **({"candidate_content_sha256": row["content_sha256"]} if canonical else {})},
          "scope": "canonical_working_candidate" if canonical else "review_assertion",
          "editable_fields": ["name", "entity_type", "event_type", "predicate", "statement", "confidence", "occurred_at"] if canonical else None,
          **({"reason": reason} if not allowed else {})})
    return {"id": identity, "kind": row.get("kind") or section, "label": str(fields.get("label") or fields.get("name") or fields.get("title") or identity),
      "fields": fields, "source_refs": refs, "edges": [fields] if section == "edges" else edges(fields), "review_state": state,
      "revision": revision, "capabilities": capabilities, "placement": placement(source),
      "content_sha256": row.get("content_sha256"),
      "domain": source.get("domain"), "category": source.get("category"), "path": source.get("path"),
      "classification_basis": source.get("classification_basis"), "correction": current or None}
