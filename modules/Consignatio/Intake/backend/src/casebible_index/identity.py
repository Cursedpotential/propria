"""Resolve the caller identity (subject and matter) from request headers, in one place.

Inputs: X-Propria-Subject (or X-authentik-uid) and X-Propria-Matter-Id. Outputs: an Identity.
Effects: none. These headers are identity, not authentication; the private tailnet and the
Workbench sign-in are the boundary. Every Intake route that needs a caller depends on `caller`.
Routes that start package processing or read its progress depend on `verified_caller`, and the
older routes that commit without a review depend on `owner_caller`: neither accepts these headers
(task gates, Claude Code · Opus 5.5 · 2026-11-16).
"""

from __future__ import annotations

from typing import NamedTuple

from fastapi import HTTPException, Request


class Identity(NamedTuple):
    """The signed-in subject and the approved matter (empty when the caller sent none)."""

    subject: str
    matter: str

    def need_matter(self) -> str:
        """Return the matter ID, or answer 403 naming the missing X-Propria-Matter-Id header."""
        if not self.matter:
            raise HTTPException(403, "Send the X-Propria-Matter-Id header with the approved matter")
        return self.matter


def _clean(value: str, name: str) -> str:
    """Reject over-long or control-character header values with a clear 403."""
    if len(value) > 512 or any(c in value for c in "\x00\r\n"):
        raise HTTPException(403, f"{name} header must be at most 512 printable characters")
    return value.strip()


def caller(request: Request) -> Identity:
    """Resolve subject and matter from the request headers.

    Inputs: the request. Output: Identity. Effects: none. Two subject headers that disagree are
    refused; a missing subject is refused naming X-Propria-Subject. Use as a FastAPI dependency.
    """
    first = request.headers.get("X-Propria-Subject", "")
    second = request.headers.get("X-authentik-uid", "")
    if first and second and first != second:
        raise HTTPException(403, "X-Propria-Subject and X-authentik-uid disagree")
    subject = _clean(first or second, "X-Propria-Subject")
    if not subject:
        raise HTTPException(403, "Send the X-Propria-Subject header with the signed-in subject")
    matter = _clean(request.headers.get("X-Propria-Matter-Id", ""), "X-Propria-Matter-Id")
    return Identity(subject, matter)


def verified_caller(request: Request) -> Identity:
    """Resolve a caller whose identity the host verified, never from caller-sent headers.

    Owner, 2026-11-16 11:13: "You should be able to start a flow. Just container creation,
    package membership and final commit to stores stops at me." Agents start flows under their
    own verified Keycloak token; Matt keeps his own Workbench session. Inputs: the request.
    Output: Identity(subject, approved matter). Effects: none.

    The Platform API overrides this dependency (``server/intake/mount.py``): on its ``/api/...``
    paths the Workbench identity middleware has verified the caller (a Keycloak service-account
    Bearer token on the Serve or Traefik door, or Matt's signed-in session) and the matter is the
    one approved case identity. Without that override (this package's own app, a tailnet-open
    ``/context/...`` path) there is no verified identity, so the request is refused with 401
    naming the path to use: header identity (X-Propria-Subject, X-authentik-uid,
    X-Propria-Matter-Id) is never accepted here.
    Byline: Claude Code · Opus 5.5 · 2026-11-16 (task gates).
    """
    raise HTTPException(
        401,
        "This route needs a verified identity, not identity headers: call it through the "
        "Platform API at /api/intake/packages/... with a Keycloak bearer token (agents) or "
        "the Workbench session (Matt)",
    )


def owner_caller(request: Request) -> Identity:
    """Resolve Matt's own verified session, refusing every other caller.

    For the older routes that create or commit without a review (unit registration, the native
    ChatGPT run). Inputs: the request. Output: Identity(subject, approved matter). Effects: none.
    The Platform API overrides it with the verified Workbench identity plus Container Studio's
    owner check (a Keycloak service account or a device is never Matt); without that override it
    refuses like ``verified_caller``. Byline: Claude Code · Opus 5.5 · 2026-11-16.
    """
    raise HTTPException(
        401,
        "Only Matt's own Workbench session may call this route; agents propose through "
        "Container Studio or start package processing, whose output waits for Matt's commit",
    )


def caller_with_matter(request: Request) -> Identity:
    """Resolve subject and matter, refusing a request that names no matter.

    Inputs: the request. Output: Identity with a non-empty matter. Effects: none. Use as a
    FastAPI dependency on every route that reads or writes matter-scoped rows.
    """
    identity = caller(request)
    identity.need_matter()
    return identity
