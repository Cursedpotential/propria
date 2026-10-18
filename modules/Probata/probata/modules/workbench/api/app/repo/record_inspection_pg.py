"""Read retained normalization parents and a generation-pinned message neighborhood.

Inputs: server-resolved unit/generation coordinates. Outputs: PostgreSQL rows.
Effects: SELECT through the existing Imported reader, never source/schema writes.
Byline: ChatGPT, 2026-10-18.
"""
from app.repo import imported_pg as pg


def lineage_page(matter: str, record_id: str, generation_id: str,
                 after_id: str | None, limit: int) -> list[dict]:
    """Read every retained raw-to-normalized link through bounded keyset pages.

    Inputs: authorized normalized record/generation and last lineage UUID. Output:
    raw fields, metadata, source coordinates and complete recorded link metadata.
    SELECT only; a raw parser record is not a new verification of original bytes.
    """
    return pg._query("""WITH linked AS (
      SELECT l.id::text AS lineage_id, raw.id::text AS raw_record_id,
        raw.source_version_id::text AS raw_source_version_id,
        src.source_key AS raw_source_key,
        to_jsonb(raw) AS raw_record, to_jsonb(l) AS lineage,
        n.id::text AS normalized_record_id,
        n.normalized_generation_id::text AS normalized_generation_id
      FROM context.normalized_record_identity n
      JOIN context.source_version nv ON nv.id = n.source_version_id
      JOIN context.normalization_lineage l ON l.normalized_record_id = n.id
        AND l.normalized_generation_id = n.normalized_generation_id
      JOIN context.raw_record_identity raw ON raw.id = l.raw_record_id
      JOIN context.source_version rv ON rv.id = raw.source_version_id
      JOIN context.source src ON src.id = rv.source_id
      WHERE n.id = %(record)s::uuid AND n.normalized_generation_id = %(generation)s::uuid
        AND nv.matter_id = %(matter)s::uuid AND rv.matter_id = %(matter)s::uuid
    ), counted AS (SELECT linked.*, count(*) OVER () AS total_links FROM linked)
    SELECT * FROM counted
    WHERE %(after)s::uuid IS NULL OR lineage_id::uuid > %(after)s::uuid
    ORDER BY lineage_id::uuid LIMIT %(limit)s""",
    {"matter": matter, "record": record_id, "generation": generation_id,
     "after": after_id, "limit": limit + 1})


def context_window(matter: str, generations: list[str], record_id: str,
                   pivot_id: str, whole_unit: bool, radius: int) -> list[dict]:
    """Read an anchored window without fetching all messages into the browser.

    Inputs: authorized generation set, selected/pivot UUIDs and radius. Output:
    chronological neighbors and positions; equal times sort by stable record ID.
    SELECT only. Unknown times remain null and sort last; no future-aware ranking.
    """
    return pg._query(f"""WITH {pg._SV}, anchor AS (
      SELECT sv.conv FROM context.normalized_record_identity n
      JOIN sv ON sv.id = n.source_version_id
      WHERE n.id = %(record)s::uuid
        AND n.normalized_generation_id = ANY(%(generations)s::uuid[])
        AND n.record_type = 'message'
    ), ordered AS (
      SELECT n.id, n.source_version_id, n.normalized_generation_id, n.record_ordinal,
        n.occurred_at, sv.source_key, sv.export_key, sv.conv,
        row_number() OVER (ORDER BY n.occurred_at ASC NULLS LAST, n.id ASC) AS position,
        count(*) OVER () AS total_records
      FROM context.normalized_record_identity n JOIN sv ON sv.id = n.source_version_id
      CROSS JOIN anchor
      WHERE n.normalized_generation_id = ANY(%(generations)s::uuid[])
        AND n.record_type = 'message'
        AND (%(whole_unit)s OR sv.conv = anchor.conv)
    ), pivot AS (SELECT position FROM ordered WHERE id = %(pivot)s::uuid), windowed AS (
      SELECT o.* FROM ordered o CROSS JOIN pivot p
      WHERE o.position BETWEEN p.position - %(radius)s AND p.position + %(radius)s
    )
    SELECT w.id::text AS id, w.occurred_at, w.source_version_id::text AS source_version_id,
      w.normalized_generation_id::text AS generation_id, w.record_ordinal,
      w.source_key, w.export_key, w.conv, w.position, w.total_records,
      n.normalized_payload->'content'->>'body' AS body,
      n.normalized_payload->'participants' AS participants,
      n.normalized_payload->>'timestamp_certainty' AS certainty,
      route.projection_kind, m.has_attachments, m.attachment_count,
      (SELECT sn.preview_handle FROM context.proffer_preview_snapshot sn
       WHERE sn.normalized_generation_id = w.normalized_generation_id
       ORDER BY sn.snapshot_seq DESC LIMIT 1) AS preview_handle
    FROM windowed w JOIN context.normalized_record_identity n ON n.id = w.id
    LEFT JOIN working.message m ON m.id = w.id
    LEFT JOIN LATERAL (
      SELECT CASE WHEN count(DISTINCT r.projection_kind) > 1 THEN 'mixed'
                  ELSE min(r.projection_kind::text) END AS projection_kind
      FROM working.message_projection_route r WHERE r.normalized_record_id = w.id
    ) route ON true
    ORDER BY w.position""", {"matter": matter, "generations": generations,
    "record": record_id, "pivot": pivot_id, "whole_unit": whole_unit, "radius": radius})
