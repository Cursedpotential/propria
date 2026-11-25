"""Discovery capabilities for the pre-intake catalog surfaces.

Search itself no longer lives here: ``/api/intake/discovery/search`` calls ``app.service.search_core.search``
(Find-5) over the SurrealDB vectors and the Unity file list. The old bridge to the Superindex service and
The vector index (``search_index``, ``neighbors``, ``INTAKE_DISCOVERY_INDEX_URL``) was removed by Find-6; the catalog
tree and unit lookups still read PostgreSQL ``si`` until their own conversion.

Byline: Codex · 2026-09-20; Find-6 rewrite Claude Code · Fable 5 · 2026-11-10.
"""
from __future__ import annotations

from app.repo.intake_discovery import DiscoveryError, _query, configured


def capabilities() -> dict:
    """Report which discovery backends answer right now, with one probe each.

    Inputs: none. Output: a dict naming the search modes (vectors, names, both — served by Find-5), whether
    the legacy catalog tree and unit lookups are available, and plain-language limitations. Side effects:
    up to four bounded PostgreSQL probes for the legacy surfaces. Pick this over guessing from settings when
    a screen needs to know what to draw.
    """
    catalog = configured()
    verified = False
    units_verified = False
    unit_types: list[str] = []
    if catalog:
        try:
            _query("SELECT rel FROM si.si_intake_catalog_fs_20260917 LIMIT 1", ())
            _query("SELECT rel FROM si.si_intake_catalog_dirs_20260917 LIMIT 1", ())
            verified = True
        except DiscoveryError:
            pass
        try:
            _query("SELECT unit_id FROM si.si_atomic_units LIMIT 1", ())
            _query("SELECT unit_id FROM si.si_atomic_unit_members LIMIT 1", ())
            unit_types = [row["unit_type"] for row in _query(
                "SELECT DISTINCT unit_type FROM si.si_atomic_units WHERE unit_type IS NOT NULL ORDER BY unit_type LIMIT 100", ()
            )]
            units_verified = True
        except DiscoveryError:
            pass
    return {
        "backend": "find5_search",
        "catalog_configured": catalog,
        "availability_verified": verified,
        "modes": {"vectors": True, "names": True, "both": True, "grep": False},
        "tree": verified, "coverage": "unknown",
        "filters": {"parent": False, "file_type": False, "atomic_unit": False},
        "zip_contents": False, "bulk_intake": False, "atomic_unit_catalog": units_verified,
        "unit_types": unit_types,
        "backend_status": {"catalog": "ready" if verified else "unavailable",
                           "atomic_units": "ready" if units_verified else "unavailable"},
        "limitations": ["Vector search covers the files that have vectors; file-name search covers the whole file list.",
                         "Search takes no folder, file-type or unit filters yet; grep mode (bounded) is not built.",
                         "Vector results are one row per chunk and show the chunk's first recorded copy.",
                         "Selection preserves occurrences; intake requires a resolved source reference."],
    }
