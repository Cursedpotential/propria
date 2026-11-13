"""Authoritative location-basis context and read adapters for Geo API routes.

Clients may select a basis and expected revision. Assignment and exact-origin maps are always loaded
by the server from the one geo2 registry; client-supplied maps are discarded.
"""

from __future__ import annotations

import re
from contextvars import ContextVar
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from server.geo.verified import Reader, load_location_context

_REQUEST: ContextVar[dict[str, Any] | None] = ContextVar("geo_location_basis", default=None)
_SERVER_FIELDS = ("verified_assignments", "verified_place_origins", "verification_revisions")
_FN = re.compile(r"^\s*RETURN\s+fn::([a-z_]+)\(")
_SRC = "type::record('geo_source', $sha)"


def install_location_basis(app: FastAPI) -> None:
    """Carry GET basis/revision and response metadata through one request without changing row shapes."""

    @app.middleware("http")
    async def basis_request(request: Any, call_next: Any) -> Any:
        """Validate the global location interpretation, then expose the actual server snapshot in headers."""
        if not request.url.path.startswith("/api/geo"):
            return await call_next(request)
        basis = request.query_params.get("location_basis", "verified")
        if basis not in ("recorded", "verified"):
            return JSONResponse({"detail": "location_basis must be recorded or verified"}, status_code=400)
        raw = request.query_params.get("verification_revision")
        try:
            expected = int(raw) if raw is not None else None
            if expected is not None and expected < 0:
                raise ValueError()
        except ValueError:
            return JSONResponse({"detail": "verification_revision must be a nonnegative integer"}, status_code=400)
        state: dict[str, Any] = {"basis": basis, "expected": expected, "cache": {}, "used": None}
        token = _REQUEST.set(state)
        try:
            response = await call_next(request)
            used = state.get("used")
            if used:
                response.headers["X-Geo-Location-Basis"] = used["location_basis"]
                if used.get("verification_revision") is not None:
                    response.headers["X-Geo-Verification-Revision"] = str(used["verification_revision"])
            return response
        finally:
            _REQUEST.reset(token)


async def context_options(
    reader: Reader, graph_db: str, options: dict[str, Any], exports: list[str] | None = None
) -> dict[str, Any]:
    """Resolve a server snapshot for graph/report options and discard all client-provided overlay maps."""
    state = _REQUEST.get()
    clean = {k: v for k, v in options.items() if k not in _SERVER_FIELDS}
    basis = clean.get("location_basis") or (state or {}).get("basis") or "verified"
    expected = clean.get("verification_revision")
    if expected is None:
        expected = (state or {}).get("expected")
    if exports is None:
        scope = await reader("RETURN fn::scope($o);", {"o": clean}, database=graph_db)
        exports = list((scope or {}).get("exports") or [])
    key = (tuple(exports), basis, expected)
    cache = state["cache"] if state else {}
    context = cache.get(key)
    if context is None:
        context = await load_location_context(reader, graph_db, exports, basis, expected)
        cache[key] = context
    if state is not None:
        state["used"] = context
    return {**clean, **context}


async def prepare_geo_read(
    reader: Reader, graph_db: str, sql: str, params: dict[str, Any], database: str | None
) -> tuple[str, dict[str, Any]]:
    """Inject authoritative maps and select reviewed adapters for source reads; never intercept writes or provider inspection."""
    match = _FN.search(sql)
    if match is None:
        return sql, params
    name = match[1]
    if name.startswith("verified_"):
        return sql, params
    out = dict(params)
    if database == graph_db:
        # Accuracy and address lookup describe literal provider claims, independent of a chosen interpretation.
        if name in ("accuracy", "accuracy_spot", "accuracy_mark", "address_search", "owner_flags"):
            state = _REQUEST.get()
            if state is not None:
                state["used"] = {"location_basis": "recorded", "verification_revision": None}
            return sql, params
        key = "opts" if "opts" in out else "o" if "o" in out else None
        if key is not None and isinstance(out[key], dict):
            out[key] = await context_options(reader, graph_db, out[key])
        return sql, out
    if "sha" not in out or not name.startswith("geo_"):
        return sql, params
    if name in ("geo_sources", "geo_homes", "geo_summary"):
        return sql, params
    options_key = "scope" if "scope" in out else "opts" if "opts" in out else None
    options = dict(out.get(options_key) or {}) if options_key else {}
    context = await context_options(reader, graph_db, options, [out["sha"]])
    out["location_context"] = {k: context.get(k) for k in ("location_basis", "verification_revision", *_SERVER_FIELDS)}
    # An empty authoritative overlay is the recorded dataset interpreted under a Verified basis.
    # Preserve server basis/revision headers while retaining native indexed reads for ordinary navigation.
    active_assignments = any(bool(value) for value in context.get("verified_assignments", {}).values())
    active_origins = any(
        any(bool(values) for values in source.values()) for source in context.get("verified_place_origins", {}).values()
    )
    if context["location_basis"] == "recorded" or not (active_assignments or active_origins):
        if name == "geo_location_choices":
            return (
                "RETURN SELECT loc_key, address, google_place_name, place_name, google_address, visits, "
                "lat, lng, map_link, first_record FROM geo_location_stats "
                "WHERE source = type::record('geo_source', $sha) ORDER BY visits DESC;"
            ), out
        if options_key:
            out[options_key] = context
        return sql, out
    if name.startswith("geo_window_"):
        out["part"] = name.removeprefix("geo_window_")
        return (
            f"RETURN fn::geo_effective_window({_SRC}, $part, <datetime> $from, <datetime> $to, $limit, $location_context);",
            out,
        )
    if name == "geo_query":
        out["scope"] = context
        return f"RETURN fn::geo_effective_query({_SRC}, $scope);", out
    if name == "geo_location_stats":
        return f"RETURN fn::geo_effective_locations({_SRC}, $order, $limit, $location_context);", out
    if name == "geo_location_choices":
        return f"RETURN fn::geo_effective_choices({_SRC}, $location_context);", out
    if name in ("geo_events", "geo_scoped_events"):
        if name == "geo_scoped_events":
            out["scope"] = context
            return f"RETURN fn::geo_effective_events({_SRC}, $scope);", out
        return (
            f"RETURN fn::geo_effective_events({_SRC}, object::extend($location_context, {{ from: <datetime> $from, to: <datetime> $to, limit: $limit }})).rows;",
            out,
        )
    if options_key == "opts":
        out["opts"] = context
        out["effective_read_name"] = name.removeprefix("geo_")
        rewritten = sql.replace("fn::" + name + "(", "fn::geo_effective_read(", 1)
        rewritten = rewritten.replace(_SRC + ",", _SRC + ", $effective_read_name,", 1)
        return rewritten, out
    # Existing scalar route arguments become explicit options rather than disappearing on the adapter boundary.
    options.update({k: v for k, v in out.items() if k not in ("sha", "location_context")})
    if "away" in out:
        options["away_only"] = out["away"]
    if "min" in out:
        options["min_points"] = out["min"]
    out["opts"] = {**options, **out["location_context"]}
    out["effective_read_name"] = name.removeprefix("geo_")
    return f"RETURN fn::geo_effective_read({_SRC}, $effective_read_name, $opts);", out
