# Frontend and backend contract

The split applies to the existing monorepo. It defines responsibilities, not new deployments or parallel-agent dispatch.

## Existing API contract

The live Platform API `/v1/studio/openapi.json` returns HTTP 200 and enumerates:

| Operation | Contract and meaning |
|---|---|
| GET `/v1/studio/candidates/candidate_containers` | Candidate page; never a working-container list. |
| GET `/v1/studio/candidates/candidate_packages` | Candidate package page and review metadata; candidacy does not imply membership. |
| GET `/v1/studio/documents/containers` | Created-container page `{containers, next_cursor}`. |
| GET `/v1/studio/documents/containers/{container_id}` | Created container with adopted packages. |
| GET `/v1/studio/documents/packages` | Adopted-package page `{packages, next_cursor}`. |
| GET `/v1/studio/documents/packages/{package_id}` | Adopted package identity/stats/bounded member view. |
| POST kit `/api/scans` | Explicit owner-started discovery; returns candidate counts/IDs, never automatically creates/adopts. Browser mount: `/api/studio/api/scans`. |
| POST kit `/api/containers` | Explicit working-container creation; basis enumeration does not auto-adopt files. |
| POST package processing command | Existing `/context/packages/{package_id}/process` router; request accepts a request key, never caller-selected parser/template/member substitutions. Reconcile actual outer mount before UI wiring. |

Studio document-route errors use `{error:{code,message}}` with HTTP status. Other existing router errors can use FastAPI `detail`; frontend adapters must preserve the actual status/envelope instead of fabricating empty success. Pin exact generated OpenAPI during implementation. Internal `/v1/studio` reads follow the existing tailnet contract; browser mutations retain current sign-in/owner controls.

## Frontend work

Owner paths: current Workbench Sources/Read/Context/People/Timeline/Graph components and Studio web types. Show candidates, adopted packages and per-generation processing status explicitly. A `processable` membership flag only establishes adoption eligibility. Do not show it as completed normalization/extraction. Every result opens the original message in its full conversation and retains alternative interpretations and corrections.

Verify against the real API and existing VPS browser, with a bounded selected scope. No mock completion data, replacement donor app, local browser test or corpus processing from a render test.

## Backend work

Owner paths: Studio detectors/catalog/membership; existing Go package Activities and ContextStore; existing extraction/intermediate adapters. Tests can verify the server contract independently through a real isolated engine on the devbox. Complete the exact member resolver and native generation publication before downstream extraction.

Synchronize at four points: candidate/member DTOs; selected membership/source/generation pins; normalized-record/extraction pagination and span coordinates; publication status plus invalidation/readback. Existing SSE can notify clients to refetch authoritative records; it is not a replayable processing history.
