"""Resolve the caller identity (subject and matter) from request headers, in one place.

Inputs: X-Propria-Subject (or X-authentik-uid) and X-Propria-Matter-Id. Outputs: an Identity.
Effects: none. These headers are identity, not authentication; the private tailnet and the
Workbench sign-in are the boundary. Every Intake route that needs a caller depends on `caller`.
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


def caller_with_matter(request: Request) -> Identity:
    """Resolve subject and matter, refusing a request that names no matter.

    Inputs: the request. Output: Identity with a non-empty matter. Effects: none. Use as a
    FastAPI dependency on every route that reads or writes matter-scoped rows.
    """
    identity = caller(request)
    identity.need_matter()
    return identity
