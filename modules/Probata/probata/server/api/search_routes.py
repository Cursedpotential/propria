"""The shared Propria search routes for Workbench and Studio."""

from __future__ import annotations

from fastapi import FastAPI


def register_search_routes(app: FastAPI) -> None:
    """Mount the common search handler and the existing index utilities."""
    from app.runtime.intake_discovery import copies_endpoint, quality_endpoint, search_endpoint
    from server.api.precision_search import (
        ontology_class_create, ontology_class_edit, ontology_class_get, ontology_class_remove, search_context,
        ontology_classes,
        precision_search,
    )

    app.add_api_route("/v1/search/context", search_context, methods=["GET"], tags=["search"])
    for method, endpoint in (("GET", ontology_class_get), ("PUT", ontology_class_edit), ("DELETE", ontology_class_remove)):
        app.add_api_route("/v1/search/ontology-classes/{class_id}", endpoint, methods=[method], tags=["search"])
    app.add_api_route("/v1/search", search_endpoint, methods=["GET"], tags=["search"],
                      summary="Search external Holdings, Cell files, and ingested records")
    app.add_api_route("/v1/search/copies", copies_endpoint, methods=["GET"], tags=["search"],
                      summary="Every recorded copy of one content, by sha1 or md5")
    app.add_api_route("/v1/search/quality", quality_endpoint, methods=["POST"], tags=["search"],
                      summary="Copy quality of catalog files by B2 key")
    app.add_api_route("/v1/search/status", search_status, methods=["GET"], tags=["search"])
    app.add_api_route("/v1/search/precision", precision_search, methods=["POST"], tags=["search"],
                      summary="Natural-language precision search with decision-model exclusion")
    app.add_api_route("/v1/search/ontology-classes", ontology_classes, methods=["GET"], tags=["search"],
                      summary="List custom ontology classes")
    app.add_api_route("/v1/search/ontology-classes", ontology_class_create, methods=["POST"], tags=["search"],
                      summary="Create a custom ontology class")


def search_status() -> dict:
    """Describe the search module without touching any store: its scopes, kinds, settings and cache.

    No inputs. Output: ``{backend, kinds, scopes{name: {available, reason}}, unity_configured,
    vectors_configured, cache}``. Side effects: none (no probe; a scope's ``available`` says whether its stage
    record exists, not whether the stores answer right now). Pick this before calling ``/v1/search`` to learn
    which scopes can answer.
    """
    from app.config import settings
    from app.service import search_cache, search_scopes
    from app.service.search_catalog import catalog_configured

    scopes = {}
    for name in search_scopes.SCOPES:
        try:
            search_scopes.check(name)
            scopes[name] = {"available": True, "reason": None}
        except search_scopes.ScopeNotAvailable as missing:
            scopes[name] = {"available": False, "reason": str(missing)}
    external = bool(settings.holdings_api_url and settings.holdings_workbench_token_file)
    scopes.update({
        "file_system": {"available": True, "reason": None},
        "external": {"available": external, "reason": None if external else "External search is unconfigured"},
        "cells": {"available": True, "reason": None},
        "platform": {"available": True, "reason": None},
        "analysis": {"available": True, "reason": None},
    })
    return {
        "backend": "propria_search",
        "configured": True,
        "kinds": ["names", "vectors", "both", "hybrid"],
        "scopes": scopes,
        "unity_configured": catalog_configured(),
        "vectors_configured": settings.search_vectors_configured,
        "cache": search_cache.status(),
    }
