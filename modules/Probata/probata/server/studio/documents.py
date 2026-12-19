"""Container Studio's document reads on the Platform API's tailnet-open /v1/studio prefix, and their OpenAPI.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidate routes, 22:56)_

CHAT-INFRA plan Steps 5-6. The same read routes the kit serves behind the Workbench sign-in at
``/api/studio/api/documents/...`` are mounted here under ``/v1/studio/documents/...`` for internal callers (the Go
engine, the Brain pipeline, agents through ContextForge); internal services trust the private tailnet (owner,
2026-10-31), so they add no token. ``GET /v1/studio/openapi.json`` describes every ``/v1/studio`` route, so
ContextForge can register them as agent tools (owner, 2026-11-11 13:38). Read-only.

The package-turns route decodes with Probata's existing ``server.analysis.ai_content.decode_native_conversations``
(no second parser): the kit reads the conversation object from the export and this module adapts the decoder so
every turn's JSON Pointer and ID are absolute in the export file, exactly as decoding the whole export would give.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from fastapi import FastAPI, HTTPException, Request

V1_STUDIO = "/v1/studio"


def decode_conversation(conversation: dict[str, Any], pin: dict[str, Any], max_records: int) -> list[dict[str, Any]]:
    """Decode one ChatGPT or Claude conversation object with Probata's native decoder, pointers made export-absolute.

    Inputs: the conversation object (one element of the export), the kit's source pin (``original_object_id`` = the
    export URI, ``original_sha256``, ``source_version_id``, ``version_id``, ``export_json_pointer`` = where the
    conversation sits in the export, e.g. ``/22``) and the record ceiling. Output: the decoder's records with
    ``native_json_pointer`` prefixed by ``export_json_pointer``, ``record_id`` recomputed by the decoder's own formula
    (UUIDv5 of URI + pointer) on that absolute pointer, and ``conversation_index`` set from the export position.
    Effects: none. Raises ``ContentInvalid`` (a ValueError) when the decoder refuses the conversation.
    """
    from server.studio.chat_decoders import decode_native_conversations

    records = decode_native_conversations(conversation, pin, max_records)
    base = pin["export_json_pointer"]
    index = base.rsplit("/", 1)[-1]
    for record in records:
        pointer = base + record["native_json_pointer"]
        record["native_json_pointer"] = pointer
        record["record_id"] = str(uuid5(NAMESPACE_URL, pin["original_object_id"] + pointer))
        record["conversation_index"] = int(index) if index.isdigit() else record.get("conversation_index")
    return records


decode_conversation.decoder_name = (  # type: ignore[attr-defined]
    "server.studio.chat_decoders.decode_native_conversations (ai-content-native-v3)"
)


def register_documents(app: FastAPI, studio: Any) -> None:
    """Add the /v1/studio/documents/... reads and GET /v1/studio/openapi.json to the Platform API.

    Inputs: the Platform API app and the StudioMount. Output: none. Side effects: four read-only routes from the
    kit's ``documents_router`` (list packages, one package, one container with its packages nested, a package's
    turns) and the OpenAPI route. A 503 names the reason when the kit is missing or its database is not connected.
    Register before the kit mount and before the Workbench's SPA catch-all.
    """
    try:
        from propria_containerkit.api import configured_roots, superindex_prefixes
        from propria_containerkit.documents_api import documents_router
    except ImportError:
        documents_router = None

    def workspace():
        """The kit's connected workspace, or a 503 naming why it is unavailable."""
        if studio.workspace is None:
            raise HTTPException(503, studio.error or "Container Studio is not mounted")
        error = getattr(studio.app.state, "database_error", None)
        if error:
            raise HTTPException(503, error)
        return studio.workspace

    if documents_router is not None and studio.workspace is not None:
        roots = {str(k): Path(v).expanduser().resolve() for k, v in configured_roots(os.environ).items()}
        # The kit app's copy-quality gate (Matt 2026-11-24 16:05: candidates never list a bad copy).
        app.include_router(documents_router(workspace, operation_prefix="v1_studio", roots=roots,
                                            prefixes=superindex_prefixes, decoder=decode_conversation,
                                            gate=getattr(getattr(studio.app, "state", None), "copy_quality_gate", None)),
                           prefix=V1_STUDIO)

    @app.get(f"{V1_STUDIO}/openapi.json", include_in_schema=False)
    async def v1_studio_openapi(request: Request) -> dict[str, Any]:
        """OpenAPI 3 for every /v1/studio route (container listing, documents, package turns), for ContextForge.

        Inputs: none. Output: an OpenAPI document whose ``servers`` entry is the address this request came in on.
        Read-only; built from the live route table, so it always matches what is served.
        """
        # FastAPI includes routers lazily, so the route table is not flat: take the app's own schema and keep the
        # /v1/studio paths and the component schemas they reference.
        full = app.openapi()
        paths = {p: v for p, v in full.get("paths", {}).items() if p.startswith(V1_STUDIO + "/")}
        schemas = full.get("components", {}).get("schemas", {})
        keep: set[str] = set()
        pending = [paths]
        while pending:
            node = pending.pop()
            if isinstance(node, dict):
                ref = node.get("$ref")
                if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
                    name = ref.rsplit("/", 1)[-1]
                    if name not in keep and name in schemas:
                        keep.add(name)
                        pending.append(schemas[name])
                pending.extend(node.values())
            elif isinstance(node, list):
                pending.extend(node)
        spec = {"openapi": full.get("openapi", "3.1.0"),
                "info": {"title": "Container Studio (tailnet reads)", "version": "1.1.0",
                         "description": "Read-only Container Studio routes on the Platform API: the containers Matt "
                                        "created and their files, the packages he adopted into them (nested in "
                                        "their container), an adopted AI-conversation package's turns traced to "
                                        "the original file, and, separately, the candidate containers and "
                                        "candidate packages detectors suggested (never containers until Matt "
                                        "creates one and adopts them). Tailnet-open; no token. AI chats are "
                                        "context, never evidence."},
                "paths": paths, "components": {"schemas": {k: schemas[k] for k in sorted(keep)}}}
        spec["servers"] = [{"url": str(request.base_url).rstrip("/")}]
        return spec
