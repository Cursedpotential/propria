# Local documentation copies and the Docstore handoff gap

Byline: Codex, 18 October 2026. Requested behavior: documentation and handoffs remain recorded locally in the repository while hosted Docstore makes them retrievable/searchable. This is a diagnostic and copyable handoff for the plugin/documentation owner, not a plugin implementation.

## What was verified

The October 14–15 audit, plan, reports and handoff bodies existed as local files under `E:/AI_Workspace/2026-10-14/referenced-chatgpt-conversation-this-is-an/outputs/`. That location is outside the Propria repository. A local file in a chat output directory is not a repository record.

The earlier governed handoff receipt `rebuild-docstore-receipt-2026-10-15.json` records:

- `record_id: document:bw8iix111sovdq4khppk`;
- successful hosted write and independent content readback;
- `indexing_triggered: false` and `search_indexing_verified: false`;
- `windows_repository_projection_verified: false`.

The current source at `modules/Probata/probata/plugins/docstore/control/handoff.py` defines `HandoffWrite`, `write_handoff` and `docstore_handoff_write`. The inspected path validates the body, invokes the governed database function, checks the returned record/body and exact supersession set, then returns `verified_readback: True` and `indexing_triggered: False`. It has no repository-file write, repository path input, delivery receipt or desktop readback. The live operation schema independently exposes title/body/domains/supersedes, with no repository delivery contract.

The installed `propria-docstore/0.9.1/skills/handoff/SKILL.md` instructs the agent to query related handoffs, use the governed write and read the returned ID. It does not require saving a matching local repository file. This is a documented workflow gap as well as a missing guarantee in the inspected tool path.

The [October 11 operational handoff](../../DOCSTORE-ORIGINAL-RETURN-2026-10-11.md) explicitly says universal continuous source-to-index synchronization and delivery to every agent host were not proved. Repository-source ingestion and native/governed hosted records are distinct paths. Native ADRs may have generated Markdown projections; that does not establish universal handoff delivery.

**Conclusion:** the handoff operation by itself does not guarantee the behavior requested. A separate service could deliver some records, but this audit has no current receipt establishing automatic repository copies for these handoffs. It would be inaccurate to say that everything online already has a current repository copy or current embeddings.

## What this task does locally

This task explicitly writes the final planning package to `docs/planning/workbench-rebuild-20261018/`, copies the prior sanitized audit/report/handoff artifacts into `evidence/`, and records source/target SHA-256 comparisons in `LOCAL-COPY-RECEIPT.json`. The dated originals stay untouched. The final handoff body and its hosted write/readback receipt are files in this same directory. `MANIFEST.json` inventories the delivered package; `VALIDATION.json` records its actual checks.

This manual repository delivery satisfies this package's local-copy requirement. It does not repair the plugin or establish automatic mirroring. Files on disk, Git tracking/commit, remote push, hosted body storage and search indexing are separate statuses. No automatic commit or push is performed by this task.

## Copyable request for the plugin/documentation owner

> Make documentation and governed handoffs reliably retain a repository-local record. The current inspected `docstore_handoff_write` verifies hosted storage but does not write or verify a local file, and its handoff skill does not require one. Preserve the governed authority of native ADRs/decisions; do not replace it with an uncontrolled Markdown overwrite. For repo-authored docs, retain the local owning source and its source/version/hash chain. For hosted-origin handoffs/records, deliver an attributable local Markdown/JSON representation into the correct owning repository through the supported client/delivery mechanism. Add explicit statuses and receipts for local delivery, hosted storage, embedding/index state and Git delivery rather than reporting one generic success. Do not claim indexed/searchable simply because a governed write succeeded. Reuse the existing source-plan/apply, revision, projection and delivery mechanisms after inspecting their current implementation. Do not create a second Docstore or merge its index with Intake/CCC.

The implementation contract should cover:

1. Stable record/revision identity, repository identity and allowlisted relative target path; exact stored-content fingerprint, local representation fingerprint and any declared transformation.
2. Local-first file creation when the agent has the owning repo, followed by the governed hosted write and independent get. If hosted creation precedes local delivery, retain a durable pending-delivery record and visible retry state until exact local readback succeeds.
3. Byte-preserving conflict handling: detect a concurrently modified local file, preserve both revisions and report the conflict. Never silently replace another chat's work or hard-delete history.
4. Idempotent retries: a retry must recover the same logical handoff/revision and delivery rather than produce unrelated hosted documents. The current handoff tool is explicitly not marked idempotent, so this requires a supported reconciliation mechanism, not a blind retry loop.
5. Offline/disconnected-host recovery and clear failure status. A hosted container filesystem path is not proof of delivery to the Windows repository.
6. Index source membership and exact revision readback separate from generic service health/CDC. Partial failures and search delays remain visible. Respect private/quarantine exclusions; do not embed raw case evidence into Docstore or Git.
7. No automatic commit/push without the owner's applicable authorization. Repository presence is mandatory for the requested record; Git publication is a separately reported action.

Acceptance: create a controlled handoff from each supported client; verify its local file, hosted ID/body and recorded hashes; edit through the supported revision path; simulate local-write failure and offline delivery; retry without duplication; introduce a concurrent local edit and prove both versions survive; confirm exact source/index attribution if indexing is requested. Test native decision projections separately from repo-authored docs. Return an exact per-state receipt, not “sync healthy.”

This chat has not messaged the plugin chat, changed the plugin, enabled sync or launched a full Docstore reindex. The owner can pass this document to that existing chat.
