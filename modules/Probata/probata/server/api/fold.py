"""Fold a Workbench ``/api/...`` route family into the one ``/v1`` contract.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C). Each route registered under ``old_prefix`` is added
again under ``new_prefix`` with the same handler, so the operation is one function with one ``/v1`` path in the OpenAPI.
The ``/api`` path keeps answering for the current web build but leaves the schema; it goes when the front end has moved.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.routing import APIRoute


def fold_routes(app: FastAPI, old_prefix: str, new_prefix: str) -> list[str]:
    """Serve every ``old_prefix`` route at ``new_prefix`` too, and hide the old path from the schema.

    Output: the new paths. Effects: routes added to ``app``; the old routes' ``include_in_schema`` set False.
    """
    added = []
    for route in list(app.router.routes):
        if not isinstance(route, APIRoute) or not route.path.startswith(old_prefix):
            continue
        path = new_prefix + route.path[len(old_prefix):]
        app.add_api_route(
            path, route.endpoint, methods=sorted(route.methods), status_code=route.status_code,
            response_model=route.response_model, response_class=route.response_class, tags=route.tags,
            summary=route.summary, description=route.description, dependencies=route.dependencies,
            name=route.name, include_in_schema=True,
        )
        route.include_in_schema = False
        added.append(path)
    return added
