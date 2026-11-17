# Container Studio API

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates, proposals and Matt's approval; legacy Accept removed)_

Everything is **source-preserving and provider-neutral**. Embedded and hosted modes serve the **same API**.

## Detectors suggest; Matt selects (owner, 2026-11-11 22:52-23:31)

- Detection runs only when Matt starts it: a scan of a root he picks or a search for a pattern he gives
  (`POST /api/scans`, `/api/reassemble`, `/api/reassemble/ai-chat`, `/api/takeout/sets/propose`,
  `/api/sms/sets/propose`, `/api/sms/sets/census`). Starting the app and every GET detect nothing.
- What a detection finds is a **candidate**, written only to the candidate tables (`cs_*`) and read as
  `candidate_container` / `candidate_package`. A candidate is never called a container.
- **HARD RULES (Matt, 2026-11-16 02:05; `docs/OWNER-RULES.md`):** 1) never split a file: one file is never cut into
  several packages or turned into many files; 2) dependent files stay with their file. A candidate package is "one
  conversation thread or one directory or one zip ... one set of interconnected dependent files" (Matt, 02:06); the
  candidate container is the larger set. Matt reshapes candidates at approval (takes files out, splits, merges,
  packages at a higher folder level). The approval refuses a reshape that splits a file (`file_split`) or rips a
  dependent structure apart (`dependent_files_split`, `membership.dependency_groups`). Dependencies are read from
  names: `attachments/` binds every file beside it (there is no `.derived/`, Matt 2026-11-17); a folder named as a file's stem binds to that
  file (`page.html` + `page_files/`), except an archive's extracted copy (`mydata~1.zip` + `mydata~1/`), which is a
  second representation linked `SAME_EXPORT_FORM`; media folders bind only to the message files beside them.
  _(Claude Code · Opus 5.5 · 2026-11-16, S5b.)_
- The `container` and `package` tables hold only containers Matt created and packages Matt adopted. The database
  refuses anything else: a container needs `record_kind = 'working'` and `approved_by = 'matt'`; a package needs a
  created container as both `container` and `owner`, an `accepted_revision_id` and `approved_by = 'matt'`.
- Nothing takes effect until Matt approves it. His own create or adopt is a proposal and its approval in one step and
  needs his identity (`CS_OWNER_SUBJECTS`; while unset, his Tailscale and Keycloak subjects and, until the Keycloak
  cutover ends, an Authentik user or the tailnet-owner bypass; `keycloak-sa:`, `authentik-sa:` and
  `tailscale-device:` subjects never count). Anyone else (an
  agent) proposes under `/api/proposals/...`, and the command runs only on `POST /api/proposals/{id}/approve`.

## Routes

- `POST /api/scans`, `/api/reassemble`, ... — Matt's detection; answers `candidate_containers`, `candidate_packages`,
  `candidate_container_ids`.
- `GET /api/candidates/candidate_containers[/{id}]`, `GET /api/candidates/candidate_packages[/{id}]` — what detectors
  suggested, from the candidate tables (also at `/v1/studio/candidates/...` on the Platform API).
- `GET /api/documents/containers[/{id}]`, `GET /api/documents/packages[/{id}[/turns]]` — only the containers Matt
  created and the packages he adopted (also at `/v1/studio/documents/...`). No candidate mode.
- `POST /api/containers` — Matt creates a container. `POST /api/containers/{id}/accept-packages` — Matt adopts
  candidate packages into it (each is copied into `package` with `owner` = his container).
  `POST /api/containers/{id}/membership`, `POST /api/packages/{id}/reassign` — Matt's membership edits.
- `POST /api/proposals/containers`, `/api/proposals/containers/{id}/accept-packages`,
  `/api/proposals/containers/{id}/membership`, `/api/proposals/packages/{id}/reassign` — record a proposal (202).
  `GET /api/proposals[/{id}]` lists them; `POST /api/proposals/{id}/approve` and `/reject` need Matt's identity.
- `GET /api/packages?container_id=...`, `GET /api/packages/{package_id}` and `/manifest` — candidate package rows for
  triage. `POST /api/triage` — Matt's Keep/Exclude/Review/Priority/Pending on candidate packages.
- `GET /api/roster`, `GET /api/findings`, `GET /api/settings`, `GET /api/scan-roots`.
- `GET /api/sms/sets` reads only what a census already read; `POST /api/sms/sets/census` starts the directory walk and the header reading (owner number, message count, backup date from each backup's own root element). `GET /api/takeout/sets` walks the root's folder for `takeout-*` names once per process (`?refresh=true` walks again). File lists come from the mount, never a catalog; elsewhere-lookups use `/v1/search` (names, at most 100 rows, reported `truncated`).

The legacy Accept is removed (owner approved retiring it, 2026-11-11): `GET /api/units/{id}/bundle`,
`POST /api/platform/stage/{id}`, `GET /api/platform/outbox[/{id}]`, `POST /api/platform/accept/{id}`, the Platform
API's `POST /v1/units/import` and the `container-studio platform publish` command. A container comes into being only
through `POST /api/containers` (or an approved proposal).

The API is suitable for an internal Propria reader through the trusted platform network and gateway. Start on
`127.0.0.1` for standalone; when exposing a remote instance, enforce the platform's access policy at the reverse
proxy. Do not expose the unauthenticated API to the public internet.
