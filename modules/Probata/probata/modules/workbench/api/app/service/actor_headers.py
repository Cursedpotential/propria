"""Forward the verified Workbench actor to the Go engine as correlation headers.

Inputs: the authenticated request and an optional bounded idempotency key.
Outputs: the original Go actor headers. Effects: none. Lives in the service layer
so services and runtime routes share one implementation without a backward import.
"""

from fastapi import HTTPException, Request

from app.types.proffer import ProfferDecisionActor


def decision_actor(request: Request) -> ProfferDecisionActor:
    """Read the authenticated subject from request state as an immutable actor.

    Inputs: request whose middleware set `subject_uid` and `principal`.
    Output: a validated `ProfferDecisionActor`. Side effects: none; raises HTTP 401
    when the identity is missing or invalid. Pick this over reading request state
    directly so every caller rejects bad identities identically.
    """
    subject_uid = str(getattr(request.state, "subject_uid", "")).strip()
    username = str(getattr(request.state, "principal", "")).strip()
    if not subject_uid or not username:
        raise HTTPException(status_code=401, detail="authenticated subject identity is unavailable")
    try:
        return ProfferDecisionActor(subject_uid=subject_uid, username=username)
    except ValueError:
        raise HTTPException(status_code=401, detail="authenticated subject identity is invalid") from None


def actor_headers(request: Request, key: str | None = None) -> dict[str, str]:
    """Reuse the personal tailnet actor for Go correlation, without a new login gate.

    Inputs: existing middleware identity and optional click key. Output: original
    Go headers. Effects: none; use for query start/status correlation only.
    """
    actor = decision_actor(request)
    headers = {"X-authentik-uid": actor.subject_uid, "X-authentik-username": actor.username}
    if key is not None:
        if not key.strip() or len(key) > 512:
            raise HTTPException(422, "A bounded Idempotency-Key is required")
        headers["Idempotency-Key"] = key.strip()
    return headers
