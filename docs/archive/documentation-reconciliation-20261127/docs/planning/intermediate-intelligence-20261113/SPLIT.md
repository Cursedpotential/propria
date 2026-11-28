# Frontend / backend split

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._

## Applies?

**Yes.** The Workbench cards (frontend) read and write through the one Platform API. Behind it are the Go engine, the Python worker, the Brain and SurrealDB (backend). Both live in the Propria monorepo and deploy through Coolify from `main`.

## Contract (draft; route names are [Claude] proposals, mounted in the existing Platform API)

All routes:

- take the container and package from the path;
- derive the actor and matter from the host identity, never from the body;
- return explicit `unknown` values and partial coverage, never an empty success.

| Route | Purpose | Request | Response |
|---|---|---|---|
| `GET /api/containers/{ctr}/packages/{pkg}/stages` | Stage progress for the Context card | — | per stage: `waiting`, `running`, `held_for_review`, `done` or `failed`, with the workflow and run IDs |
| `GET /api/containers/{ctr}/packages/{pkg}/files/{file}/metadata` | S2b proposal | — | each field from `VOCABULARY.md` §2–3 with its proposed value, source (catalog, B2, archive member, source date, detector), Matt's approved value if any, and state |
| `POST …/files/{file}/metadata/decisions` | Approve or correct | `{fields: [{name, decision: approve\|correct, value?}], expected_revision}` | new revision; 409 on a stale revision. Approval may narrow, never widen **[owner 2026-11-13]** |
| `POST …/stages/metadata_review/release` | Resume the workflow | `{expected_revision}` | signal sent; 409 if a file is unapproved |
| `GET …/chunks` | RAGFlow Chunks card | paging | chunks with turn range, episode, Brain document ID |
| `POST …/chunks/decisions` | Preview and correct split and chunk boundaries, then release **[owner 2026-11-14 11:22]** | `{boundaries: [...], release: bool, expected_revision}` | new revision; signal sent on release |
| `GET …/candidates` | Claims & Knowledge expanded view | filters: kind, extractor, episode, review state | held candidates from both extractors side by side, with offsets, qualifiers, kind label and conflicts |
| `POST …/candidates/decisions` | Tick to approve, correct or reject; relevance flag; other flags | `{items: [{target, decision, value?, relevance?, flags?}], expected_revision}` | the saved corrections (as Matt's), commit result per item |
| `GET /api/containers/{ctr}/views/{wp}` | The eight work products (`WORK-PRODUCTS.md`) | filters, a `discovered_at` horizon (the hindsight filter) | rows with kind label, stage, review state and source link |
| `GET /api/sources/{locator}` | Open the exact source | — | the existing reader routes |

Error shape: `{error: code, message, field?}`. Codes: `stale_revision`, `not_found`, `unapproved_metadata`, `brain_unavailable`.

## Backend workstream

- **Scope:** phases B0–B13 in `PHASES.backend.md`.
- **Owns:**
  - `modules/Probata/probata/modules/engine/`
  - `modules/Probata/probata/server/` (temporal, api, analysis/intermediate)
  - `modules/Probata/probata/modules/forks/inite-brain/`
  - `modules/Consignatio/ContainerStudio/` detectors and package fields
- **Built against:** the contract routes, checked by ASGI tests and live readback on the VPS. No mocks **[owner testing policy]**.

## Frontend workstream

- **Scope:** phases F0–F4 in `PHASES.frontend.md`.
- **Owns:** `modules/Probata/probata/modules/workbench/web/` (Metadata, Context, RAGFlow Chunks, Claims & Knowledge, Timeline, Graph and People cards).
- **Built against:** types generated from the backend's OpenAPI. Acceptance is the live app on a real package.

## Synchronization points

1. The metadata routes are deployed (B5) before F1.
2. The chunk and stage routes are deployed (B7) before F2.
3. The candidate routes plus the review hold are deployed (B9, B10) before F3.
4. The view routes are deployed (B11) before F4.
