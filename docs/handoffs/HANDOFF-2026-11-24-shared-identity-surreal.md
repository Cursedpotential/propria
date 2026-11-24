# HANDOFF — Shared identity migration to SurrealDB and Brain integration

Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-24 (America/Detroit)

**Resume in Codex. This was prepared in ChatGPT, not in a Codex desktop session.**

**Status:** documentation saved at the owner's request. Implementation, live migration, testing, deployment and external-agent dispatch have not occurred in this work. The four-agent division below is proposed capacity planning, not an assignment or an instruction already sent.

## Start here

1. Read the [full source review and synthetic acceptance matrix](../reviews/REVIEW-2026-11-24-shared-identity-surreal.md). It is the authoritative findings document for this handoff.
2. Reconcile current main, relevant remote branches, workstation uncommitted work and the real agent roster before taking ownership. Preserve existing work and attribution.
3. Follow the owner's latest session instructions. This handoff does not expand the authorization of the original read-only review or create a new approval gate.

## DEAD

Follow [docs/DEAD-PIVOTED.md](../DEAD-PIVOTED.md). Do not revive Superindex/as-live walks, Agno, AgentOS, Neo4j, platform Weaviate or Xplorer. The identity migration does not require any of them. PostgreSQL remains relevant to process journaling; the owner's identity-specific correction is not a request to migrate every PostgreSQL use.

## PIVOTED

- Canonical identity ownership moves from the PostgreSQL registry to shared Surreal Reference (`reference/case`).
- Brain is one consumer. Case editing, participants, contacts, extraction, entity APIs, legal/context readers, Analysis and other identity consumers must use the same authority.
- Analysis identity rows and Brain entities are derived/versioned representations. They are not independent editable canonical registries.
- Reuse the existing Case identity API and `caseidentity.Store` boundary; complete the existing Reference schema and migration path.

## RULINGS

The owner's relevant messages in this ChatGPT conversation, reproduced verbatim:

> The identity table needs to be migrated

> Not the brain per se . 
> 
> But surreal. Not pg
> .. the briak can import it but there other areas of the app that need that data

> For usage reasons we're splitting it up among two Claude agents and two codecs agents do you have access to my desktop to communicate over the agent to agent bridge

> Save your report and your plans somewhere accessible

> This is a chat GPT fucking conversation out of codex conversation I'm going to pick it back up in codex when I get home

The original review instruction required retaining matching logic, one canonical identity registry, provenance and manual approval, supplying synthetic acceptance cases, checking later commits/assignments, and making no external changes. The later save request authorizes this documentation persistence; it does not itself execute migration, assign agents or deploy anything.

## UNCOMMITTED

No application-source edits were made by this ChatGPT review. This documentation operation saves only the report and handoff on `docs/identity-surreal-handoff-20261124`.

The workstation checkout and its uncommitted changes were not inspected. Do not interpret that absence of visibility as a clean worktree. At resume, inspect worktree state and ownership before editing; preserve other chats' work and stage explicit paths only.

## BLOCKED ON OWNER

Nothing blocks saving this handoff. The scope of subsequent implementation is governed by the owner's instructions in the resumed Codex session and any already-established authorization. Do not repeatedly ask for permission already granted.

Desktop access was unavailable during the later ChatGPT check: Desktop Commander reported Cursed-WS offline. This prevented live bridge/roster verification; it does not prove the A2A service itself is stopped. No A2A messages or assignment mutations were sent.

## Objective and completion boundary

Deliver a shared Surreal-backed canonical identity service with a lossless migration and app-wide cutover. Connect Brain to it without replacing the native matcher, creating another registry or bypassing manual review.

Completion requires all of the following, supported by receipts under the existing repository conventions:

- Stable canonical IDs and every source alias assertion/history retained.
- One active canonical writer in Reference and all relevant consumers converted.
- Confirmed, proposed, retired, ambiguous, absent, stale and unavailable lookup states treated correctly.
- Same-name different-ID collisions prevented both within a batch and across documents.
- Trusted per-turn participant hints reconciled with registry and `known` anchors.
- Exact proposed identity/fact effects displayed and bound to approval before application.
- Source, registry, reviewer and committed-result provenance available downstream.
- Repeated import, review retry and reindex preserve identity and history without duplicate application.

## Evidence baseline

The full report holds findings and source links. Its review target is `e9a945477929df56c61c98fe6581f76b70b28c19`; main was checked again at save as `2f21f0b8b271180c1e682d6f5bb11fb043410668`.

Important boundaries from that report:

- The November 23 receipt records Reference schema application, not completed registry data migration. Do not call it seeded/cut over without new evidence.
- Current Reference fields need a lossless mapping for UUIDs, raw alias assertions, name alias kinds, statuses, periods, redirects and history.
- Two concrete Brain collisions exist: name-based candidate union across different IDs and name-only adoption of an existing differently bound entity.
- Current review hold prevents graph writes before approval, but native resolution still determines final effects after candidate approval.
- The original handoff's judge-off/append-only configuration is dated evidence, not a current runtime readback.

## Existing work to reconcile

Read [the coordination handoff](HANDOFF-2026-11-24-review-chat-coordination.md) and refresh its statuses before dispatch.

| Recorded work | Resume treatment |
| --- | --- |
| First Codex: shared config/embedding, cleanup, later Analysis work | Preserve current ownership. Reuse the shared configuration work; do not create competing endpoint/namespace/model literals. |
| Second Codex `[Propria-0c24]`: packs/messages and later extraction TEST task | Check acknowledgement and current scope. Do not replace message/pack ownership with this proposed identity work automatically. |
| Backend/App-planning Claude and UI Claude recorded paused | Check later instructions and actual status. This document is not a resume message to them. |
| `codex/shared-config-20261124` reviewed at `fbe0793c313403a99282f102dee0e69578d66703` | Compare current branch before using its config interfaces. |
| `codex/analysis-coverage-20261123` reviewed at `c663b4f36bb711010ffd8abf727e7ef15cd652be` | Reconcile branch divergence and consume exact native commit outcomes/provenance. |

No dedicated migration/cutover owner was found in the records inspected for the report. Recheck before claiming that scope. The four labels below are capacity slots, not verified current chat identities.

## Proposed two-Claude / two-Codex division

Preserve existing assignments first. Once the actual four chats and their current models/tasks are known, map available capacity onto these scopes. Record the concrete chat identifier and model in any real dispatch brief; do not invent them or silently change providers.

| Proposed lane | Exclusive responsibility | Primary file ownership | Deliverable |
| --- | --- | --- | --- |
| Claude 1 — Reference schema and data migration | Lossless canonical model, deterministic export/import mapping, reconciliation and cutover specification/tooling | Existing Reference DDL/forward-migration area and migration/reconciliation tooling; no Brain source | Complete stable-ID mapping, schema delta, replay-safe importer and migration evidence |
| Codex 1 — Shared service and app-wide consumers | Surreal `caseidentity.Store` implementation, resolver and conversion of direct PG identity consumers | `engine/caseidentity`, new implementation under existing storage conventions, composition/API/contacts/participant/extraction/context call sites; shared config only by agreement with its current owner | One audited canonical writer and common reader, preserving UI/API contracts |
| Claude 2 — Brain identity resolution | Common enrichment, ID-aware candidate grouping, safe external-ref adoption, canonical namespace and participant consistency | Brain candidate DTO/types/store, `candidate-merge.ts`, `commit-writer.service.ts`, `entity-upsert.service.ts`, relevant ingest/participant helpers | Native matcher retained, authoritative IDs never collapsed by names, identity evidence preserved |
| Codex 2 — Review and application | Exact-outcome proposal/review/apply, stale decision handling, retries, downstream commit-ref binding | Brain candidate review/commit/corrections/controller/DTO/schema files; existing review UI adapter only after checking UI owner | Existing hold extended to approve and apply the exact operation with an audit trail |

### Shared-file boundaries

- Claude 1 proposes the Reference/data contract; Codex 1 owns its service/type implementation. Avoid simultaneous edits to shared interface files.
- Claude 2 owns `candidate-store.service.ts` and `commit-writer.service.ts`. Codex 2 consumes the agreed proposal/apply interface and does not independently rewrite those files.
- Codex 2 owns review-specific schema and DTO changes; Claude 1 owns shared Reference schema changes. Keep those migrations distinct.
- All lanes consume the existing shared config definition. The current config owner retains ownership of its files until a concrete handoff.
- Any UI work must be reconciled with the existing Workbench UI owner before editing.

Cross-review uses the same four agents: Claude 1 reviews Brain identity/authority semantics; Claude 2 reviews lossless migration mapping; Codex 1 reviews review/apply integration; Codex 2 reviews consumer/cutover completeness. Do not create extra agents or duplicate implementation just to perform the review.

## Small shared contract to agree first

Use existing structures wherever possible. This is a semantic contract, not a demand for a new service or new public endpoint:

- Input: observed identifier/name, source and span/turn, entity kind, existing case/tenant/account scope, applicable time, and trusted participant/known anchors.
- Lookup result: unique-confirmed, candidate-only, ambiguous, retired/redirected, absent, stale or unavailable; do not collapse errors into absence.
- Identity evidence: stable canonical ID, Reference record locator, alias assertion ID, raw/original kind/status, registry revision, source provenance and temporal applicability.
- Proposal: native match result, proposed Brain target, exact operation, alternatives/conflicts and affected facts/relations.
- Approval binding: canonical target, registry/source/proposal revisions, action, authenticated reviewer and idempotency key.
- Apply result: exact operation receipt, per-candidate commit references, partial/retry status and new revisions.

Canonical authority/scope must be independent of document vertical. Names remain source/display values, not identity keys. Unknown numbers remain identifiers without invented people.

## Implementation sequence

### 0. Resume and reconcile

Read root/module `AGENTS.md`, imported rules, current handoffs and Engram. Inspect current source, remote branches and relevant uncommitted work. Confirm the existing identity service, Reference schema and Brain common commit path still match the report. If later work already fixes a finding, reuse it.

Use the existing A2A bridge's advertised/documented protocol when reachable. The recorded URL was `http://127.0.0.1:8971`; two Codex chats previously shared a bridge agent name, so verify per-chat routing before sending anything. Do not guess a recipient from process name alone. Follow current owner authorization for communications.

### 1. Inventory and map

Inventory all source entity types, aliases, statuses, merged redirects, revision/audit/triage records and consumers. Preserve legacy UUIDs and explicit crosswalks for existing name-keyed Surreal/Geo records. Count raw alias assertions separately from normalized identifiers and history events.

Complete the existing Reference model with the narrow fields/constraints needed for a lossless import. Use the repository's forward-migration convention; do not rewrite an already-applied DDL file to imply a change has already run.

### 2. Build the shared data path

Implement the Surreal Store/resolver behind the existing identity API. Reuse the existing normalizer and actor/idempotency contracts. Enforce expected-revision updates and audited canonical writes. Route direct PG identity readers/writers through this shared authority.

Configure Reference access through the single shared config. Existing Analysis reader/writer roles were denied Reference in the historical receipt; use the appropriate service role rather than widening unrelated consumers indiscriminately.

### 3. Integrate Brain identity and review

Enrich candidates before name-based merge for native and external paths. Correct ID-aware grouping and name-only adoption. Retain unresolved native matching and participant role context.

Separate proposal from application inside the existing mechanism, not through a second matching engine. Display exact identity/fact effects and auto-included dependencies. Bind reviewer approval to targets and revisions. Apply approved new identities/aliases through the shared writer, then project into Brain with idempotent recovery.

### 4. Verify meaningful cases remotely

Use M1–M9 and B1–B14 from the report, allocating each case once to its responsible lane. Run builds, tests, services and processing on the existing VPS/devbox, never the Windows control workstation. Use the existing authorized service/test route, not a second stack or mock as proof of live behavior.

Every executed case must record exact source revision, input/scoping, expected versus observed result, relevant record IDs/revisions, reviewer decision when applicable and cleanup outcome for synthetic data. Do not claim code/specification checks prove live deployment. Do not execute or purge real data merely because a synthetic specification exists.

### 5. Reconcile and cut over through the established workflow

When execution is in scope, prepare a consistent export and deterministic import. State exact source/destination/count/size under the existing data-movement rules; use the authorized server-to-server route. Durable recovery exports follow B2/archive policy, not extra on-VPS backup copies.

Quiesce old identity writes for final reconciliation and switch the canonical writer once. Convert the remaining consumers, validate IDs/history, and remove runtime PG identity fallbacks. Keep a bounded recovery strategy without maintaining two editable authorities. Let the existing release/integration owner drive deployment; this handoff does not silently take that role.

## Required receipts

| Receipt | Evidence |
| --- | --- |
| Migration mapping | Source snapshot, canonical-ID crosswalk, counts by entity/alias kind/status, raw assertions and history, unsupported rows accounted for |
| Import/replay | Deterministic source-to-destination IDs, zero duplicate creation on replay, no status uplift or invented periods |
| Consumer cutover | Each active family resolves/edits the same canonical authority; scoped roles and no silent PG fallback |
| Brain identity | Same-name/different-ID and unkeyed-bridge cases, cross-document adoption, cross-domain reuse and participant conflict |
| Review/apply | Exact approved operation, stale revision behavior, no semantic writes before approval, idempotency and commit-ref joins |
| Integration | Actual deployed revision/config and relevant readbacks, with remaining uncertainty explicitly stated |

## Do not repeat

- Do not implement this as a Brain-owned alias table or leave PG as the permanent identity authority.
- Do not create a second registry, service, matcher, approval system or parallel deployment.
- Do not merge people by full name or normalize away separate raw alias assertions/history.
- Do not treat a submitted external ID as proof, or a registry outage as a miss.
- Do not allow participant hints to apply document-wide when speaker changes by turn.
- Do not approve a name/span and then silently apply a different canonical target.
- Do not infer migration, live functionality or agent acknowledgement from an old document.
- Do not overwrite another chat's files, reset its checkout, or take over an active assignment without reconciliation.

## Opening this in Codex

Repository: `Cursedpotential/propria`.

Documentation branch: `docs/identity-surreal-handoff-20261124`.

Read these two files from that branch:

1. `docs/handoffs/HANDOFF-2026-11-24-shared-identity-surreal.md`
2. `docs/reviews/REVIEW-2026-11-24-shared-identity-surreal.md`

To read from an existing clone without switching or resetting its working branch:

```bash
git fetch origin docs/identity-surreal-handoff-20261124
git show FETCH_HEAD:docs/handoffs/HANDOFF-2026-11-24-shared-identity-surreal.md
git show FETCH_HEAD:docs/reviews/REVIEW-2026-11-24-shared-identity-surreal.md
```

Suggested resume instruction:

> Read the shared-identity Surreal handoff and full report on `docs/identity-surreal-handoff-20261124` in `Cursedpotential/propria`. This is the ChatGPT review I am resuming in Codex. Reconcile current source, uncommitted work and the two Claude/two Codex assignments, then continue under my current instructions. The canonical identity registry belongs in shared Surreal Reference, with Brain as one consumer.

## Outstanding work

All implementation and acceptance execution described above remain outstanding unless newer independently verified work supersedes a finding. Saving this file and its companion is complete documentation work, not proof that migration or integration has begun.
