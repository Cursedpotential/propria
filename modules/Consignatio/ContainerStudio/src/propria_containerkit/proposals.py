"""Proposals: what an agent asks to create or adopt, held until Matt approves or rejects it.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11; narrowing approve (``narrow_request``, ``approved_request`` on the
> row; owner 2026-11-13 02:17: "the point in the check boxes is to be able to modify and approve"): 2026-11-13;
> ``placement`` on an adoption proposal (where its files land, collisions flagged), 2026-11-13_

Owner, 2026-11-11 23:31: agents may PROPOSE creating a container or adopting a package through a route; nothing takes
effect until Matt approves it, after reviewing the containers, packages and contents. His own create or adopt in the
UI is a proposal and its approval in one step (``membership_api`` calls the store directly, with ``approved_by``
'matt', after checking his identity). Proposals live in ``cs_proposal`` in the Studio working database; their shape
(``kind``, ``target``, ``request``, ``proposed_by``, ``state``, ``approved_by``) matches the platform store's
``proposal`` table so they can move there with the store. Recording or listing a proposal writes nothing to the
``container`` and ``package`` tables; approving one runs the same code a direct create or adopt runs.
"""

from __future__ import annotations

import json

from .membership import MembershipError, fingerprint
from .workspace import digest_id, utcnow

KINDS = ("create_container", "adopt_packages", "edit_membership", "reassign_package")
STATES = ("pending", "approved", "rejected", "failed")
TABLE = "cs_proposal"


def narrow_request(kind: str, request: dict, selection: dict | None) -> dict | None:
    """Narrow a proposal's stored request to what Matt kept; never widen it.

    Inputs: the proposal ``kind``, its stored ``request`` and Matt's ``selection`` from the approve body:
    ``packages`` (the pinned package IDs to keep; None keeps all) and ``member_decisions`` (exclude only, each naming
    an association or entry the stored request includes). Output: the narrowed request, or None when the selection
    changes nothing (approve as proposed). The kept packages keep their pinned fingerprints, so the adoption's own
    drift checks still apply; a changed request gets its own request key so it never collides with the original's.
    Raises MembershipError 422 for anything the stored request does not contain, for an include, for a narrowing of
    a kind other than ``adopt_packages``, and for an empty subset (reject the proposal instead). Pure.
    """
    selection = selection or {}
    keep = selection.get("packages")
    decisions = list(selection.get("member_decisions") or [])
    if keep is None and not decisions:
        return None
    if kind != "adopt_packages":
        raise MembershipError("invalid_narrowing", "Only a package adoption can be approved in part", 422)
    pins = list(request.get("packages") or [])
    narrowed = dict(request)
    if keep is not None:
        pinned = {pin.get("proposal_id") for pin in pins}
        unknown = sorted(set(keep) - pinned)
        if unknown:
            raise MembershipError("not_in_proposal", f"Not part of this proposal: {', '.join(unknown)}", 422,
                                  packages=unknown)
        if not keep:
            raise MembershipError("nothing_to_approve", "No package is left to approve; reject the proposal instead",
                                  422)
        narrowed["packages"] = [pin for pin in pins if pin.get("proposal_id") in set(keep)]
    if decisions:
        current = [dict(d) for d in request.get("member_decisions") or []]
        for decision in decisions:
            if decision.get("decision") != "exclude":
                raise MembershipError("invalid_narrowing", "An approval can only exclude, never include", 422)
            ref = ("association_id", decision.get("association_id")) if decision.get("association_id") \
                else ("entry_id", decision.get("entry_id"))
            match = [d for d in current if ref[1] and d.get(ref[0]) == ref[1] and d.get("decision") == "include"]
            if not match:
                raise MembershipError("not_in_proposal", f"The proposal does not include {ref[0]} {ref[1]}", 422)
            for d in match:
                d["decision"] = "exclude"
        narrowed["member_decisions"] = current
    if narrowed == request:
        return None
    narrowed["request_key"] = f"{request.get('request_key')}~{fingerprint(narrowed)[:16]}"
    return narrowed


class ProposalStore:
    """Record, list, approve and reject proposals in ``cs_proposal`` on the workspace connection."""

    def __init__(self, workspace):
        self.ws = workspace

    def propose(self, kind: str, target: str, request: dict, *, proposed_by: str) -> dict:
        """Record one proposal; the same proposer, kind, target and request key give the same proposal back.

        Inputs: ``kind`` (one of KINDS), ``target`` (container or package ID; empty for create_container), the
        request body the direct route takes (with its ``request_key``) and the proposer's identity. Output: the
        proposal row (``state`` 'pending'). Effects: one ``cs_proposal`` row; nothing else changes. A request key
        reused for a different body is refused (409).
        """
        if kind not in KINDS:
            raise MembershipError(
                "invalid_proposal", f"Proposal kind must be one of {', '.join(KINDS)}", 422
            )
        key = request.get("request_key")
        if not isinstance(key, str) or not key.strip() or not proposed_by.strip():
            raise MembershipError(
                "invalid_proposal", "A request key and the proposer's identity are required", 422
            )
        pid = "prop_" + digest_id("proposal", kind, target, key, proposed_by)
        digest = fingerprint({"kind": kind, "target": target, "request": request})
        old = self.ws._read(TABLE, pid)
        if old:
            if old.get("fingerprint") != digest:
                raise MembershipError(
                    "idempotency_key_reused", "Request key already names a different proposal"
                )
            return self.ws._strip(old) | {"idempotent": True}
        row = {
            "unit_id": pid,
            "proposal_id": pid,
            "kind": kind,
            "target": target,
            "request_json": json.dumps(request, sort_keys=True, ensure_ascii=False),
            "fingerprint": digest,
            "proposed_by": proposed_by,
            "proposed_at": utcnow(),
            "state": "pending",
        }
        self.ws._query("CREATE $r CONTENT $doc;", {"r": self.ws._rid(TABLE, pid), "doc": row})
        return row | {"idempotent": False}

    def get(self, proposal_id: str) -> dict | None:
        """One proposal with its request decoded, or None. Read-only.

        An ``adopt_packages`` proposal also carries ``placement``: where each file of each package would land in the
        container (``MembershipStore.adoption_placement``, the same path rule adoption uses) and any collisions, so
        Matt sees the layout before he approves (owner, 2026-11-13 08:22: "No subfolders"). If it cannot be computed,
        ``placement_error`` says why and the proposal is still returned.
        """
        row = self.ws._read(TABLE, proposal_id)
        if not row:
            return None
        row = self.ws._strip(row)
        out = row | _decoded(row)
        if out.get("kind") == "adopt_packages":
            from .membership import MembershipStore
            try:
                out["placement"] = MembershipStore(self.ws).adoption_placement(out.get("target") or "",
                                                                               out.get("request") or {})
            except Exception as exc:  # the proposal stays readable; the reason is shown instead of the layout
                out["placement"] = []
                out["placement_error"] = f"{type(exc).__name__}: {exc}"
        return out

    def list(self, *, state: str | None = None, after: str = "", limit: int = 100) -> dict:
        """A page of proposals ordered by ID, optionally of one state. Read-only."""
        if state is not None and state not in STATES:
            raise MembershipError("invalid_state", f"State must be one of {', '.join(STATES)}", 422)
        if not 1 <= limit <= 500:
            raise MembershipError("invalid_page_size", "Page size must be 1-500", 422)
        tests, variables = ["unit_id > $after"], {"after": after, "limit": limit + 1}
        if state:
            tests.append("state = $state")
            variables["state"] = state
        rows = (
            self.ws._query(
                f"SELECT * FROM {TABLE} WHERE "
                + " AND ".join(tests)
                + " ORDER BY unit_id LIMIT $limit;",
                variables,
            )
            or []
        )
        items = [self.ws._strip(r) | _decoded(r) for r in rows[:limit]]
        return {
            "proposals": items,
            "next_cursor": items[-1]["proposal_id"] if len(rows) > limit else None,
        }

    def decide(
        self,
        proposal_id: str,
        *,
        state: str,
        decided_by: str,
        result: dict | None = None,
        error: dict | None = None,
        approved_request: dict | None = None,
    ) -> dict:
        """Record Matt's decision on a proposal: approved (with the result), rejected, or failed (with the error).

        Only a pending or failed proposal can be decided; an approved or rejected one is final (409). Effects: the
        ``cs_proposal`` row only. ``approved_by`` is 'matt' for an approval, as the platform store requires.
        ``approved_request`` is what Matt approved when he narrowed the proposal; the original stays in
        ``request_json``, so the row shows both.
        """
        row = self.get(proposal_id)
        if row is None:
            raise MembershipError("proposal_not_found", "Unknown proposal", 404)
        if row["state"] not in ("pending", "failed"):
            raise MembershipError("proposal_decided", f"This proposal is already {row['state']}")
        update = {
            "state": state,
            "decided_by": decided_by,
            "decided_at": utcnow(),
            "approved_by": "matt" if state == "approved" else None,
            "result": result,
            "error": error,
        }
        if approved_request is not None:
            update["approved_request_json"] = json.dumps(approved_request, sort_keys=True, ensure_ascii=False)
        stored = {k: v for k, v in row.items() if k not in ("request", "approved_request")} | update
        self.ws._query(
            "UPSERT $r CONTENT $doc;", {"r": self.ws._rid(TABLE, proposal_id), "doc": stored}
        )
        return stored | _decoded(stored)


def _decoded(row: dict) -> dict:
    """The stored request, and what Matt approved when he narrowed it, as objects."""
    out = {"request": json.loads(row.get("request_json") or "{}")}
    if row.get("approved_request_json"):
        out["approved_request"] = json.loads(row["approved_request_json"])
    return out
