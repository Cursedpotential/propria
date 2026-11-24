"""The platform-wide search module at ``/v1/search``: the Workbench's one search function, open on the tailnet.

Matt, 2026-11-16 09:25: the search module on the Unity index is platform-wide, "Everybody can call it". Every module
and agent (Container Studio, Intake, the Go worker, ContextForge MCP tools, Codex/Claude sessions) calls these routes;
the Workbench screen calls the same functions at ``/api/intake/discovery/search`` and ``/copies`` behind its identity
door. ``/v1/*`` is the Platform API's internal tailnet surface with no identity check (the tailnet is the boundary,
no service token; owner 2026-10-31), so no second implementation and no relay exists.

Byline: Claude Code · Opus 5.5 · 2026-11-16
"""

from __future__ import annotations

from fastapi import FastAPI


def register_search_routes(app: FastAPI) -> None:
    """Add ``GET /v1/search``, ``/v1/search/copies``, ``POST /v1/search/quality`` and ``GET /v1/search/status``.

    Inputs: the FastAPI app, after ``modules/workbench/api`` is on ``sys.path``. Output: none. Side effects: four
    read-only routes; the first three are bound to the Workbench handlers. Query parameters, answers and errors are
    exactly those of the Workbench routes:
    ``q``, ``kind`` (vectors|names|both), ``limit`` and ``scope`` (file_system|platform|analysis|evidence|code;
    code = the platform code index, platform_bldr) for search; ``sha1``/``md5``, ``limit`` and ``include_bad`` for
    copies (known-bad copies left out unless asked, intact twin in ``intact_twin``); ``{bucket, keys}`` for quality. 422 for bad input, 501 for a scope whose stage record does not
    exist yet, 502 naming the failing store. Pick these over the ``/api`` routes for any caller without a Workbench
    identity.
    """
    from app.config import settings
    from app.runtime.intake_discovery import copies_endpoint, quality_endpoint, search_endpoint
    from app.service import search_cache, search_scopes

    app.add_api_route("/v1/search", search_endpoint, methods=["GET"], tags=["search"],
                      summary="Search the Unity index (file system, platform, analysis, evidence, code)")
    app.add_api_route("/v1/search/copies", copies_endpoint, methods=["GET"], tags=["search"],
                      summary="Every recorded copy of one content, by sha1 or md5")
    app.add_api_route("/v1/search/quality", quality_endpoint, methods=["POST"], tags=["search"],
                      summary="Copy quality of catalog files by B2 key")

    @app.get("/v1/search/status", tags=["search"])
    async def search_status() -> dict:
        """Describe the search module without touching any store: its scopes, kinds, settings and cache.

        No inputs. Output: ``{backend, kinds, scopes{name: {available, reason}}, unity_configured,
        vectors_configured, cache}``. Side effects: none (no probe; a scope's ``available`` says whether its stage
        record exists, not whether the stores answer right now). Pick this before calling ``/v1/search`` to learn
        which scopes can answer.
        """
        scopes = {}
        for name in search_scopes.SCOPES:
            try:
                search_scopes.check(name)
                scopes[name] = {"available": True, "reason": None}
            except search_scopes.ScopeNotAvailable as missing:
                scopes[name] = {"available": False, "reason": str(missing)}
        return {
            "backend": "unity_search",
            "kinds": ["vectors", "names", "both"],
            "scopes": scopes,
            "unity_configured": bool(settings.search_unity_url and settings.search_b2_key_file),
            "vectors_configured": bool(settings.search_surreal_url and settings.litellm_base_url),
            "cache": search_cache.status(),
        }
