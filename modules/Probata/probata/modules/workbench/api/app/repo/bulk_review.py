"""Read source pins and native overlays through the existing Workbench reader.

Inputs: verified matter/court scope and bounded filters. Outputs: reference-only
rows. Effects: SELECT statements only. Choose instead of a new annotation store.
"""

from app.repo import imported_pg as pg
from app.types.bulk_review import MAX_MEMBERS, SelectionQuery

_SOURCE = """SELECT v.id::text AS source_version_ref,s.source_key AS source_ref,
 v.declared_format,s.provenance_class
 FROM context.source_version v JOIN context.source s ON s.id=v.source_id
 WHERE v.matter_id=%(matter)s::uuid AND v.court_case_id=%(court)s::uuid"""


def source(matter: str, court: str, version: str) -> dict:
    """Resolve one registered version in the approved case; SELECT only, no hashes."""
    rows = pg._query(_SOURCE + " AND v.id=%(version)s::uuid", {"matter": matter, "court": court, "version": version})
    if not rows:
        raise pg.ImportedError("Source version is unavailable in this case", 404)
    return rows[0]


def snapshot(matter: str, court: str, query: SelectionQuery) -> list[dict]:
    """Freeze all matching source pins in one statement snapshot, with an overflow row.

    Inputs: supported filters. Output: at most MAX_MEMBERS+1 rows, never just the
    loaded browser page. Effects: SELECT only; caller must refuse overflow.
    """
    params = {"matter": matter, "court": court, "format": query.declared_format,
              "term": query.name_contains, "versions": [str(v) for v in query.source_versions or []],
              "explicit": query.source_versions is not None, "limit": MAX_MEMBERS + 1}
    sql = _SOURCE + """ AND (%(format)s='' OR v.declared_format=%(format)s)
      AND (%(term)s='' OR strpos(lower(coalesce(v.original_filename,'')),lower(%(term)s))>0)
      AND (NOT %(explicit)s OR v.id::text=ANY(%(versions)s))"""
    if query.marked:
        params["field"] = "package:u10:mark:" + query.marked
        sql += """ AND (SELECT c.corrected_value->'fields'->'value'
          FROM context.source_metadata_correction c
          WHERE c.source_version_id=v.id AND c.subject_sha256 IS NULL AND c.field_key=%(field)s
          ORDER BY c.revision DESC LIMIT 1)='true'::jsonb"""
    return pg._query(sql + " ORDER BY v.id LIMIT %(limit)s", params)


def overlays(matter: str, court: str, version: str, item_id: str | None = None) -> list[dict]:
    """Read latest U10 revisions for a source or one saved selection, without writes.

    Inputs: approved scope and optional exact item ID. Output: latest fields,
    actor and receipt. Choose for reopen and retry reconciliation, not history export.
    """
    return pg._query("""SELECT DISTINCT ON(c.field_key) c.field_key,c.correction_ref::text,
      c.receipt_ref,c.corrected_value,c.actor_subject_uid,c.recorded_at
      FROM context.source_metadata_correction c JOIN context.source_version v ON v.id=c.source_version_id
      WHERE v.id=%(version)s::uuid AND v.matter_id=%(matter)s::uuid AND v.court_case_id=%(court)s::uuid
      AND c.subject_sha256 IS NULL AND
        ((%(item)s::text IS NOT NULL AND c.field_key='package:'||%(item)s::text)
         OR (%(item)s::text IS NULL AND (c.field_key LIKE 'package:u10:mark:%%' OR c.field_key LIKE 'package:u10:metadata:%%')))
      ORDER BY c.field_key,c.revision DESC LIMIT 201""",
      {"version": version, "matter": matter, "court": court, "item": item_id})
