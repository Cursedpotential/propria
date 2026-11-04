"""Single-source start.

Byline: Codex · GPT-6.1-Sol · 2026-10-05.
Byline amendment: Claude Code · Opus 5.5 · 2026-10-31 (Dev removed: no durable operating-mode proof or preview-mode cache)
"""

from app.service.matter_mode import require_scope
from app.types.matter_mode import LIVE, MatterMode
from app.types.proffer import ProfferStartRequest, ProfferStartResponse


async def start(request: ProfferStartRequest, *, mode: MatterMode = LIVE) -> ProfferStartResponse:
    """Start one Live import and return its preview handle.

    Inputs: fixed-case source request. Output: preview handle. Effects: optional placement admission, then one
    engine POST. Pick over batch start for one source.
    """
    from app.service import proffer

    proffer._mode_call(require_scope, request.matter_id, request.court_case_id)
    from app.service.placement import admitted_source

    if request.placement_proof is not None:
        await admitted_source(request.placement_proof, request.source_ref)
    response = await proffer._request(
        "POST",
        "/reference-import/start",
        json={**request.model_dump(mode="json", exclude={"matter_mode"}), "operating_mode": mode},
    )
    return proffer._validated(
        ProfferStartResponse,
        proffer._mode_payload(proffer._json_payload(response, "start response"), "start response", mode),
        "start response",
    )
