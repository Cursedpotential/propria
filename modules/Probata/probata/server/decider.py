"""The one owner check for every decision on the platform API, and the one list of /v1 paths that need an identity.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C, slice 3). The rule is the review rule as it stood
(server/review/routes.py, moved here unchanged), now applied to every /v1 decision route:

- Matt decides: Container Studio's ``is_owner`` on the identity the Workbench middleware set (a tailnet peer counts as the
  owner path; owner 2026-11-24 "Internal calls should not be gated like this").
- A principal listed in REVIEW_AGENT_PRINCIPALS submits for Matt (owner 2026-11-30 11:39, "Loosen the fucking guard");
  the principal is stored with the decision as ``acted_by``.
- The dedicated test client (``keycloak-sa:<REVIEW_TEST_CLIENT_ID>``) decides only on a run named in REVIEW_TEST_WORKFLOW_IDS.
- Everyone else gets 403.

``/v1`` is otherwise open on the tailnet; the paths matched by ``needs_identity`` go through the Workbench identity
middleware so the decider has an identity to check.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import HTTPException, Request

# /v1 paths that carry a decision (or read Matt's review queue) and so need the caller's identity.
IDENTITY_PATHS = tuple(re.compile(p) for p in (
    r"^/v1/me$",
    r"^/v1/search(?:/(?:precision|context|ontology-classes(?:/[^/]+)?))?$",
    r"^/v1/review/",
    r"^/v1/analysis/behavior/stretch-reviews/",
    r"^/v1/chat-model-settings(?:/(?:catalog|prompts|test))?$",
    r"^/v1/extraction/runs(?:/[^/]+)?$",
    r"^/v1/extraction/conversations(?:/chat-conversation-[0-9a-f]{64}(?:/candidates)?)?$",
    r"^/v1/runs/[^/]+/(continue|abort|review-actions)$",
    r"^/v1/knowledge-reconcile/reviews/[^/]+/decision$",
    r"^/v1/matters/[^/]+/evidence-items/[^/]+/reviews$",
    r"^/v1/sms/timeline/withdraw$",
    r"^/v1/sms/thread-decisions$",
    r"^/v1/sms/review$",
    r"^/v1/sms/tables/(?:message|katrina_message)/records/[^/]+$",
    r"^/v1/sms/annotation$",
    r"^/v1/sms/contacts$",
    r"^/v1/sms/semantic-search$",
    r"^/v1/sms/tables/[^/]+/facets$",
    r"^/v1/sms/sentiment/runs(?:/[^/]+(?:/review)?)?$",
    r"^/v1/sms/packages/[^/]+/process$",
    r"^/v1/sms/sources/[^/]+/threads$",
    r"^/v1/sms/runs/[^/]+/(?:phone|alias)-confirmations$",
))

CELL_IDENTITY_PATHS = (
    ("POST", re.compile(r"^/v1/cells/placement-preview$")),
    ("POST", re.compile(r"^/v1/cells(?:/[^/]+/(?:packages(?:/placement-preview)?|home))?$")),
    ("PATCH", re.compile(r"^/v1/(?:cells|packages)/[^/]+$")),
    ("DELETE", re.compile(r"^/v1/cells/[^/]+$")),
)


def needs_identity(path: str, method: str = "GET") -> bool:
    """Whether a /v1 path must pass the identity middleware (decision routes)."""
    return any(p.match(path) for p in IDENTITY_PATHS) or any(
        method == verb and pattern.match(path) for verb, pattern in CELL_IDENTITY_PATHS)


@dataclass(frozen=True)
class Decider:
    """Who decided: the subject and principal the middleware set; ``is_test`` for the dedicated test client."""

    subject: str
    principal: str
    is_test: bool = False


def _csv(value: str | None) -> set[str]:
    """Split a comma-separated setting into its non-blank parts."""
    return {part.strip() for part in (value or "").split(",") if part.strip()}


def test_client_principal(env: dict[str, str]) -> str | None:
    """``keycloak-sa:<REVIEW_TEST_CLIENT_ID>``, or None when no test client is configured."""
    client_id = (env.get("REVIEW_TEST_CLIENT_ID") or "").strip()
    return f"keycloak-sa:{client_id}" if client_id else None


def owner_check() -> Callable[[str, str], bool]:
    """Container Studio's ``is_owner`` (the one owner check), or 503 when the kit is not installed."""
    try:
        from propria_containerkit.membership_api import is_owner  # type: ignore[import-not-found]
    except ImportError as exc:
        raise HTTPException(503, f"the owner check (propria_containerkit) is not installed: {exc}") from None
    return is_owner


def authorize(request: Request, env: dict[str, str] | None = None, *, workflow_id: str | None = None,
              owner_factory: Callable[[], Callable[[str, str], bool]] | None = None) -> Decider:
    """Decide whether this caller may make this decision; 403 for anyone but Matt or an agent acting for him.

    ``workflow_id`` is the run the decision is about; only then can the test client pass (on its listed runs).
    """
    env = dict(os.environ) if env is None else env
    subject = str(getattr(request.state, "subject_uid", "") or "")
    principal = str(getattr(request.state, "principal", "") or "")
    if not subject:
        raise HTTPException(403, "A decision needs a signed-in identity")
    if (owner_factory or owner_check)()(subject, principal):
        return Decider(subject, principal)
    if principal and principal in _csv(env.get("REVIEW_AGENT_PRINCIPALS")):
        return Decider(subject, principal)
    tester = test_client_principal(env)
    if tester and principal == tester and subject.startswith("keycloak-sa:"):
        if workflow_id and workflow_id in _csv(env.get("REVIEW_TEST_WORKFLOW_IDS")):
            return Decider(subject, principal, True)
        raise HTTPException(403, "The test client may decide only on a throwaway run named in REVIEW_TEST_WORKFLOW_IDS")
    raise HTTPException(403, "Only Matt decides; agents and service accounts list what waits and stop there")


def require_decider(request: Request) -> Decider:
    """FastAPI dependency for a decision route that is not about one package run."""
    return authorize(request)
