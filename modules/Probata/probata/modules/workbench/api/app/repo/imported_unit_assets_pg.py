"""Read media references from the existing normalization-to-raw lineage.

Inputs: server-derived record IDs or generations. Outputs: retained references.
SELECT only through the existing Imported reader; no new schema or media storage.
Byline: ChatGPT, 2026-10-18.
"""
from app.repo import imported_pg as pg

_RAW = """COALESCE((SELECT jsonb_agg(linked.item ORDER BY linked.item->>'raw_record_id')
  FROM (SELECT DISTINCT jsonb_build_object(
    'raw_record_id', raw.id::text, 'raw_source_version_id', raw.source_version_id::text,
    'raw_source_key', src.source_key,
    'native_attachments', raw.native_fields->'attachments',
    'metadata_attachments', raw.native_metadata->'attachments') AS item
  FROM context.normalization_lineage lineage
  JOIN context.raw_record_identity raw ON raw.id = lineage.raw_record_id
  JOIN context.source_version rv ON rv.id = raw.source_version_id
  JOIN context.source src ON src.id = rv.source_id
  WHERE lineage.normalized_record_id = n.id
    AND lineage.normalized_generation_id = n.normalized_generation_id
    AND rv.matter_id = %(matter)s::uuid) linked), '[]'::jsonb) AS raw_attachments"""


def records(matter: str, record_ids: list[str]) -> list[dict]:
    """Read attachment arrays for one actual message page, retaining exact lineage.

    Inputs: matter and at most 100 native message IDs. Output: rows with raw anchors.
    SELECT only; choose for inline media instead of re-reading all unit messages.
    """
    if not record_ids:
        return []
    if len(record_ids) > 100:
        raise ValueError("Attachment read requires one bounded message page")
    return pg._query(f"""SELECT n.id::text AS id,
      n.normalized_generation_id::text AS generation_id, {_RAW}
      FROM context.normalized_record_identity n
      JOIN context.source_version v ON v.id = n.source_version_id
      WHERE v.matter_id = %(matter)s::uuid AND n.id = ANY(%(ids)s::uuid[])""",
      {"matter": matter, "ids": record_ids})


def page(matter: str, generations: list[str], after_id: str | None, limit: int) -> list[dict]:
    """Read attachment-bearing messages throughout a unit before paging.

    Inputs: exact generation set, record cursor, page size. Output: records and
    retained native references. SELECT only; not limited to loaded reader messages.
    """
    return pg._query(f"""WITH selected AS (
      SELECT n.* FROM context.normalized_record_identity n
      JOIN context.source_version v ON v.id = n.source_version_id
      WHERE v.matter_id = %(matter)s::uuid
        AND n.normalized_generation_id = ANY(%(generations)s::uuid[])
        AND (%(after)s::uuid IS NULL OR n.id > %(after)s::uuid)
        AND EXISTS (SELECT 1 FROM context.normalization_lineage l
          JOIN context.raw_record_identity r ON r.id = l.raw_record_id
          WHERE l.normalized_record_id = n.id AND l.normalized_generation_id = n.normalized_generation_id
            AND ((jsonb_typeof(r.native_fields->'attachments') = 'array' AND r.native_fields->'attachments' <> '[]'::jsonb)
              OR (jsonb_typeof(r.native_metadata->'attachments') = 'array' AND r.native_metadata->'attachments' <> '[]'::jsonb)))
      ORDER BY n.id LIMIT %(limit)s)
      SELECT n.id::text AS id, n.normalized_generation_id::text AS generation_id, {_RAW}
      FROM selected n ORDER BY n.id""",
      {"matter": matter, "generations": generations, "after": after_id, "limit": limit + 1})
