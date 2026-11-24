# Review — Shared identity migration to SurrealDB and Brain alias integration

Byline: ChatGPT · GPT-6 Astra Pro · 2026-11-24 (America/Detroit)

## Reading this report

- Requested review commit: `e9a945477929df56c61c98fe6581f76b70b28c19`.
- Reviewed main and documentation-save base: `2f21f0b8b271180c1e682d6f5bb11fb043410668`; the main head was checked again when saving.
- Scope: source review, recorded receipts and assignment reconciliation. No live database inspection, migration, code implementation, test execution, deployment or A2A dispatch was performed.
- Synthetic cases below are specifications, not passing test results.
- Companion: [Codex resume handoff and implementation plan](../handoffs/HANDOFF-2026-11-24-shared-identity-surreal.md).

## Recommendation

**Migrate the shared identity registry from PostgreSQL to SurrealDB's `reference/case`, and make the Brain one consumer alongside the rest of the app.** Preserve the existing identity API, matching logic, provenance and manual review.

The alias representation proposed in the target commit—an observed `name`, a registry-derived `canonical` name and a shared `externalId`—is useful. It is not sufficient on its own: the current Brain code can collapse different external IDs through a shared name, attach a new external ID to an existing same-name entity, and determine those consequences only after candidate approval. These are specific integration gaps that can be fixed without replacing the matcher. [Original handoff][handoff] · [Candidate merge][candidate-merge] · [Entity upsert][upsert] · [Reviewed commit][candidate-commit]

There is already a Surreal identity destination to build on. The November 23 receipt reports application of the Reference schema, but it does not report migration of the identity records. The remaining work is a lossless migration, implementation of the shared data access layer, and a coordinated switch of its consumers. [Schema application receipt][apply-receipt]

## 1. Migration belongs in the shared identity layer

### Existing destination

The existing schema defines seven tables in `reference/case`: `person`, `identifier`, `identifies`, `device`, `holder_of`, `parse_key`, and `reference_revision`. A companion schema defines identity copies in `analysis/main` using the same record IDs and revisions. Reference owns identity; Analysis holds versioned copies. Brain entity records and its external-reference ledger should likewise represent resolved identities without becoming another editable canonical registry. [Reference schema][reference-schema] · [Analysis identity schema][analysis-schema]

The November 23 receipt says the schema was applied without changing application records. It also records that the Analysis reader and writer were denied access to `reference/case`. Wiring consumers to shared Reference remains a separate task; existing Analysis credentials cannot simply be reused. This is evidence from the recorded receipt, not a fresh live-database inspection. [Schema application receipt][apply-receipt]

### Lossless mapping required before import

The destination's present fields do not represent all PostgreSQL identity information. Compare the source models and registry SQL with the Reference DDL. [Case identity models][identity-models] · [PostgreSQL registry schema][registry-sql] · [Reference schema][reference-schema]

| Information to preserve | Current gap | Minimal completion |
| --- | --- | --- |
| Stable entity UUIDs and same-name people | `person` describes its record key as a full-name key | Preserve the existing UUID as canonical identity. Keep an explicit crosswalk for existing name-keyed Surreal/Geo records. Display names never determine uniqueness. |
| Canonical/display/short names and case attributes | `person` has a much smaller field set | Retain existing names, roles, verification state and relevant case attributes. |
| Alias UUID, raw spelling and normalized value | `identifier` is organized around a normalized value | Preserve every alias assertion and original row ID. Several spellings may share a normalized identifier but have different histories/statuses. |
| Name/nickname/legal/maiden/misspelling/phonetic/initials/other kinds | The current identifier vocabulary contains phone/email/account/handle and related kinds | Extend the existing vocabulary and retain the finer source kind. Do not disguise a name as an account. |
| Confirmed/candidate/retired statuses | `identifies.state` supports confirmed/from_contacts/proposed | Map candidate to proposed explicitly. Preserve retired associations and history. Never uplift a status during import. |
| Period, basis, confidence and complete source references | Typed dates and one optional record reference cannot express all source information | Keep original free-text periods and complete provenance. Populate typed bounds only when evidence establishes them. |
| Merged identity redirects | `retired` does not identify the survivor | Preserve predecessor-to-survivor mapping and the establishing decision. |
| Change/triage history | A revision payload exists, but a current-row import would discard history | Preserve original change IDs, before/after, actors, timestamps, reasons and idempotency keys. |
| Concurrent editing | The event rejects decreasing revisions but permits equal-revision overwrites | Compare expected revision, increment it and append history with the edit. The current event alone does not provide this. |

These are narrow completions of the existing Reference model, not a reason to create a parallel registry. Source free-text periods must not become invented exact instants or timeless confirmed relationships. Preserve original imported actors and timestamps rather than attributing historical edits to the current owner.

Platform-local identifiers also require scope. A handle or account ID may be unique only within its platform/source account. The documented `[kind, normalized_value]` key does not gain that scope merely because `platform` is a field. Preserve the relevant case, platform and account context.

The generic registry may contain more than people: the registered Python entity API supports multiple entity types. Inventory the export and map all supported types explicitly; a person-only import cannot silently omit or coerce other records. [Entity API][entity-routes] · [API registration][api-main]

### Reuse the shared service boundary

`caseidentity.Store` already exposes reads, identifier/person edits, lookup, merge and triage. The starter currently constructs its PostgreSQL implementation in a composition file. Replace that implementation while retaining the Case UI and API contracts. `ScopeReader` is a separate contract whose semantics also need preserving. [Store interface][store-interface] · [Starter composition][identity-composition]

`caseidentity.NormIdentifier` already mirrors the SQL normalizer. Reuse the rule in the shared identity service and verify parity during migration. Consumers should call the common service instead of maintaining independent normalizers; PostgreSQL must cease being a runtime normalization dependency after cutover. [Normalization][normalization]

| Consumer family | Dependency to address |
| --- | --- |
| Case UI and identity editing | Starter constructs PostgreSQL `CaseIdentityStore`; Workbench already forwards identity operations, actor and idempotency information through the API. |
| Contacts import | Worker constructs PG identity store and contacts registry; approved identity changes must use the migrated audited writer. |
| Participant/source-owner resolution | `owner_identity.go` performs registry lookup; retain confirmed-only uniqueness and source-role context. |
| Extraction and review | `entity_extraction_store.go` directly reads/writes registry entities and aliases; proposals and approved writes must use shared Reference. |
| Generic entity API and label readers | `entity_routes.py` queries/inserts PG registry rows; imported-entity and context-label readers need conversion. |
| Legal/context readers, Analysis, Geo and Brain | Preserve stable references and scope semantics; use the shared reader or explicitly versioned projections. |

Sources: [Workbench service][workbench-identity] · [Contacts composition][contacts-composition] · [Participant resolver][owner-identity] · [Extraction store][extraction-store] · [Entity API][entity-routes] · [Imported-entity reader][imported-entities] · [Legal-context reader][legal-context]

This is a bounded source inventory, not a claim that every historic script is active. Additional known call-site families to reconcile on resume include `first_party_context_store.go`, `investigation_request_store.go`, `context_collection_composition.go`, `server/context_chunks/source.py`, and the Case Bible identity-registry FDW view. `context_native_read_composition.go` has unfinished/build-tagged code and is not proof of an active runtime caller. Do not carry forward the obsolete behavior that creates placeholder people from unknown phone numbers: an unknown number remains an identifier without a person link.

## 2. Registry lookup, external IDs and participant hints

| Mechanism | What it establishes | Appropriate use | Limitation |
| --- | --- | --- | --- |
| Registry-first lookup | Whether an identifier has a confirmed, applicable association with a canonical identity | Resolve observed identifiers against shared Reference before name-based grouping | Common names can be ambiguous; candidate/retired associations are not authoritative matches |
| External ID | A stable key for reusing a Brain projection | Carry a verified canonical registry identity through staging/commit | A supplied string does not prove membership, source attribution or approval |
| Authoritative participant hint | Who occupies a source role, such as speaker or addressee | Resolve I/you and participant references within the right source turn | Not a global alias dictionary; not one speaker for a multi-speaker document |

The external-candidate service accepts `name`, `canonical` and `externalId`. Grounding checks the observed name, not the truth of canonical/ID values. A source can say Avery while Reference supplies Avery Stone; identity must be independently verified. Do not submit the entire registry alias dictionary as source-derived mentions. [External service][external-candidates] · [Grounding][grounding]

The existing upsert ladder is worth retaining:

> Caller hint → extractor `known` reference → exact canonical name or alias → configured name variants/keys → optional same-as judgment → creation.

Registry integration should supply stronger evidence at the beginning while preserving the remaining steps for unresolved mentions. A native name match remains a proposal until its identity consequences are approved. [Entity upsert][upsert]

### Finding 1 — Candidate merging can collapse different external IDs

`candidate-merge.ts` unions each candidate's folded name with its canonical name and external ID. Two different people named Jordan Lane enter the same group even with different external IDs. The resulting group keeps the first available external ID. The DTO's intended ID distinction is therefore not sufficient to establish actual behavior. [Candidate merge, lines 130–191][candidate-merge]

Required correction: distinct verified canonical IDs remain separate groups. An unkeyed mention cannot transitively join two keyed groups through a shared name. Preserve original per-run/per-chunk entity indexing so every fact and relation still points to the correct group.

### Finding 2 — New external IDs can adopt a different same-name identity

In `entity-upsert.service.ts`, a tenant-global hint whose key is absent may adopt the result of `resolveExistingByName`. That does not establish that the target lacks a different canonical identity. Fixing same-batch grouping alone therefore does not prevent cross-document collisions. [Hint/adoption path][upsert-adoption]

Required correction: inspect the external-reference ledger before adoption. An entity bound to canonical identity A cannot acquire canonical identity B merely through a name match. Adoption of an unbound local entity is a visible proposed operation.

The ledger is important: adoption can write `entity_external_ref` without updating every corresponding JSON `externalRefs` value. Checking only the entity's JSON is insufficient. Existing keyed reuse/retry and merged-survivor lookup remain useful. [Ledger implementation][upsert-ledger]

### Finding 3 — External IDs bypass participant consistency checks

The commit writer uses an external-ID hint whenever `externalId` is present, otherwise participant then relative hints. It uses the document vertical as that ID's namespace. This can create different keys for one registry UUID across document verticals while bypassing contradictory participant evidence. [Commit writer][commit-writer]

Required correction: use one configured canonical registry authority with the proper case/tenant scope, independently of document classification. Keep document vertical as source metadata. Reconcile registry, trusted participant and existing `known` anchors before choosing a target; disagreements remain held.

Participant context must apply to the specific utterance. The existing helper derives speaker/addressee from metadata, and ordinary callers cannot freely override reserved participant fields. Use the trusted internal participant path, not arbitrary public `speakerRef` fields. Pronouns remain contextual references, never global aliases. [Participants][participants] · [Document metadata][document-meta]

### Finding 4 — Approval precedes final matching consequences

The hold returns before candidate merging and graph writing. Reviewed commit first writes approval records and then runs `writeRows`, which performs resolution and fact processing. This safeguards writes but does not yet present the exact resulting identity assignment before approval. Auto-included subject entities must also be visible to the reviewer. [Hold and reviewed commit][candidate-commit]

Review correction identity currently relies on name/type and source span rather than canonical registry ID/revision. This is a target-binding gap, not evidence that reindex automatically approves work: replayed corrections remain subject to the hold. [Review correction identity][review-corrections]

Required extension: compute a proposal using the same native matching logic, display exact targets/consequences, and approve that proposal. Apply may not silently rerun matching and choose another person.

## 3. Minimal complete integration

### A. Finish migration and switch the writer once

Create a consistent export of identities, all alias statuses/raw spellings, redirects, changes and triage history. Produce a deterministic mapping manifest. Reconcile counts separately for entities/persons, raw alias assertions, normalized identifiers, person–identifier associations, and historical events. Normalization can reduce identifier count without permitting loss of assertions.

Import deterministically, quiesce old identity writes for final reconciliation, and switch the common writer plus affected consumers to Surreal. PostgreSQL may remain a frozen source for the bounded cutover transition; it must not remain a second editable authority or a silent runtime fallback. Durable recovery exports must follow the repository's B2/archive rules; this is not a recommendation to create extra on-VPS backup copies. No export or cutover is authorized merely by this saved review. [Migration notes][phase4-readme]

### B. Add one shared lookup with explicit outcomes

| Outcome | Treatment |
| --- | --- |
| One confirmed and applicable identity | Attach stable canonical ID and registry revision to the proposal |
| Candidate-only association | Keep as review evidence |
| Multiple applicable identities | Hold as ambiguous |
| Retired association or merged predecessor | Respect retirement or follow the explicit survivor mapping |
| No association | Continue native matching |
| Unavailable registry or stale revision | Preserve that condition; do not call it a miss |

The participant resolver already separates confirmed unique matches from ambiguity. The extraction reader includes non-retired aliases, including candidates; its results cannot be treated as the same authority. [Participant resolver][owner-identity] · [Extraction reader][extraction-store]

### C. Enrich observed candidates before merging

Use shared lookup at the common candidate-resolution boundary, before name-based grouping, for both native and external extraction paths. Keep source name/span, canonical identity, registry label, alias evidence and registry revision separate. Check trusted participant/known consistency.

Unresolved mentions retain native suggestions for an existing or new identity. Do not force a native pack into external-execution mode merely to obtain an external-ID field. Pack execution mode is a separate contract. [External candidate service][external-candidates]

### D. Make the two bounded collision corrections

Partition candidate groups by verified authoritative identity and reject same-name adoption into a differently bound identity. Preserve native keyed reuse, retry handling, survivor lookup and the remaining matching ladder. These are corrections inside existing mechanisms, not a second matcher or a parallel registry.

### E. Extend the existing review with exact operations

Display the source passage, proposed canonical target, supporting/competing evidence, affected facts/relations and operation. Distinguish reuse, attachment of an unbound Brain entity, new canonical identity, and alias change. Show keep-both/replace/append/add where applicable. Keeping both claims must not create duplicate canonical people.

Bind approval to canonical identity, registry revision, source version, proposal revision, exact operation and authenticated reviewer. Recheck on apply; changed relevant state refreshes the proposal rather than transferring approval to a different target.

A new canonical person or alias goes through the shared audited writer under its approved operation; Brain then updates its projection. The existing commit path is already multi-operation rather than a single transaction. Retain idempotent decisions/apply receipts and recover partial progress instead of assuming one atomic cross-consumer transaction. [Reviewed commit][candidate-commit] · [Review controller][review-controller]

### F. Extend existing provenance

Candidate storage already retains extraction ID/pack/model/execution details; commit processing retains source metadata and candidate-to-result references. Add identity evidence there rather than creating another audit system. [Candidate store][candidate-store] · [Commit writer][commit-writer]

| Evidence | Purpose |
| --- | --- |
| Canonical identity and scoped authority | Identity independent of display label |
| Alias assertion ID, source kind/status and registry revision | Exact registry support |
| Raw mention and source span | What the source actually said |
| Participant role and turn locator | Contextual resolution |
| Resolution method and alternatives/conflicts | Verified lookup versus matcher proposal |
| Review decision, actor, time and operation | What was approved |
| Candidate-to-commitRef mapping | Exact committed entity/fact/edge for downstream publication |

Source version and registry revision are separate. Do not infer exact committed rows from a document-wide committed flag or an empty replay response; preserve the approved candidate-to-commitRef join. Analysis identity records are copies of shared Reference, not a separate writable registry.

## 4. Synthetic acceptance specifications

These specifications have not been executed. Names and identifiers below are invented test data, not redacted corpus data. Use the existing authorized remote test/service route when execution is separately in scope; specifications or unit checks do not prove live integration.

### Migration and shared access

| ID | Setup | Required result |
| --- | --- | --- |
| M1 | Two people, multiple alias kinds/statuses, edits and triage | All source rows have traceable destinations; UUIDs, statuses, provenance and history reconcile |
| M2 | Distinct UUIDs both named Jordan Lane | Two identities survive and are returned distinctly by all consumers |
| M3 | Three phone spellings normalize to one number with separate assertion IDs/bases | Normalized reuse preserves all raw assertions and histories |
| M4 | Historic free-text phone period plus a later person's association | Original period retained; no invented dates or unjustified timeless match |
| M5 | Candidate alias, retired alias, merged predecessor | No promotion; survivor lookup follows only the recorded redirect |
| M6 | Same snapshot imported twice | Zero extra canonical identities, associations or historical events |
| M7 | Case UI, contacts, participant lookup, generic API, Analysis and Brain use the migrated data | Same canonical IDs; no active dependence on editable PG identity tables |
| M8 | Two edits expect revision 7; retry one request ID | First valid edit advances; stale edit rejected; retry creates no duplicate history |
| M9 | Supported non-person source entity and reader attempting canonical edit | Explicit valid type mapping; reader cannot acquire canonical write authority |

### Brain matching and review

| ID | Setup | Required result |
| --- | --- | --- |
| B1 | Source says Avery; confirmed alias maps to Avery Stone/P1 | Preserve observed name/span; proposal carries P1, alias evidence and revision |
| B2 | Avery and A. Stone in separate documents both map to P1 | One approved canonical binding; both sources retained |
| B3 | Jordan Lane/P2 and Jordan Lane/P3 in one batch | Two groups and correct fact/relation attachment |
| B4 | Add an unkeyed Jordan Lane between the keyed candidates | Ambiguity remains; it cannot bridge P2 and P3 |
| B5 | Existing same-name Brain entity is P2; later candidate carries P3 | P3 cannot adopt the P2 entity by name |
| B6 | P1 appears under two document verticals | Same scoped canonical binding; source classifications remain distinct |
| B7 | External ID is P1 but verified utterance speaker is P2 | Visible held conflict; no silent precedence |
| B8 | Two turns say I, spoken by P1 and P2 | Resolve per turn; no global I alias |
| B9 | Only candidate association exists, or lookup is a verified miss | Native proposals retained; no silent canonical creation/confirmation |
| B10 | Canonical full name submitted as observed name although only nickname occurs | Grounding preserves source words; registry labels cannot fabricate text |
| B11 | Proposal would create reference, alias, entity and facts | Before approval only staging/proposal/audit writes; exact operations/dependencies shown |
| B12 | Alias reassigned while proposal awaits approval | Apply detects stale revision and refreshes the decision |
| B13 | Registry is unavailable | Distinguish failure from absence; no confident assignment from outage |
| B14 | Retry an approved operation, then reindex | No duplicate identity/history; no correction transfer to another target; new unapproved work held |

The dated handoff reports same-as judgment disabled and all 37 ai_chat predicates append-only. That configuration cannot demonstrate all conflict/matching cases above. Later acceptance must read back and exercise the intended enabled configuration; this review did not inspect it live. [Target handoff][handoff] · [Coordination][coordination]

## 5. Subsequent commits and recorded ownership

At review and again at save, main was `2f21f0b8b271180c1e682d6f5bb11fb043410668`, two commits after the target. Their changes are documentation only: `docs/DEAD-PIVOTED.md`, `docs/agents-md-restructure/propria-hard-rules.md`, and the review-coordination handoff. The requested Brain services are unchanged on that main. [Target-to-main comparison][main-compare]

| Revision/branch | Finding |
| --- | --- |
| `90b2dfb494da0b2c991fcad220066ebfd32073f5` | Shared-configuration/dead-system documentation and rules |
| `2f21f0b8b271180c1e682d6f5bb11fb043410668` | Review-coordination addendum |
| `codex/shared-config-20261124` at `fbe0793c313403a99282f102dee0e69578d66703` | Shared config/embedding; requested identity services not changed; 11 ahead and 1 behind checked main |
| `codex/analysis-coverage-20261123` at `c663b4f36bb711010ffd8abf727e7ef15cd652be` | Typed Analysis publication/outcomes/events/provenance; no demonstrated identity data seed or Store cutover; 14 ahead and 36 behind checked main |

The Analysis TEST ledger distinguishes schema work from data population. Unpushed work and current live A2A status were not established. [Shared-config comparison][config-compare] · [Analysis comparison][analysis-compare] · [Analysis ledger][analysis-ledger]

| Recorded agent/chat | Recorded assignment/status |
| --- | --- |
| First Codex chat | Shared config/embedding, cleanup, then Analysis tables/links/output filter/manual event reconciliation |
| Second Codex, `[Propria-0c24]` | Packs and message normalization/copy; later extraction-route and real-conversation TEST task submitted but not acknowledged |
| Backend/App-planning Claude | Paused with return list |
| Workbench UI Claude | Instructed to commit, document and pause |

No explicit implementation owner for the complete PG-to-Surreal identity migration and app-wide cutover was found in the inspected records. Schema authorship is not ownership of export, lossless mapping, consumer conversion and final writer cutover. The target handoff still marks alias integration unfinished. [Assignments][coordination] · [Target handoff][handoff]

## 6. Scope and evidence limits

This report is the durable form of the ChatGPT source review, updated to preserve the owner's correction: identity migrates to shared Surreal Reference, with Brain as one consumer. It is not a deployment receipt. No live DB query, migration, test run, repo implementation change or external-agent dispatch was performed for the review. Saving this report/handoff is a later, explicitly requested documentation operation.

The companion handoff contains the proposed four-agent implementation split and resumption steps. It does not announce assignments or supersede current work. Existing owner instructions and current code/agent status must be reconciled at resume.

## Sources

[handoff]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/docs/handoffs/HANDOFF-2026-11-24-backend-brain-linktest-pause.md
[reference-schema]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-01-reference-identity.surql
[analysis-schema]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-02-analysis-core-identity-review.surql
[apply-receipt]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/docs/receipts/2026-11-23-s5-analysis-schema-apply.md
[phase4-readme]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/README.md
[identity-models]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/engine/caseidentity/types.go#L106-L147
[registry-sql]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/scripts/2026-10-01-case-identity-registry.sql
[store-interface]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/engine/caseidentity/types.go#L299-L313
[normalization]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/engine/caseidentity/types.go#L720-L748
[identity-composition]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/engine/temporal/cmd/starter/case_identity_composition.go#L12-L25
[workbench-identity]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/workbench/api/app/service/case_identity.py
[contacts-composition]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/engine/profferworker/contacts.go
[owner-identity]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/engine/postgres/owner_identity.go
[extraction-store]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/engine/postgres/entity_extraction_store.go#L791-L931
[entity-routes]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/server/api/entity_routes.py
[api-main]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/server/api/main.py#L45-L80
[imported-entities]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/workbench/api/app/repo/imported_entities_pg.py
[legal-context]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/modules/Probata/probata/modules/engine/postgres/legal_context_store.go
[external-candidates]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/external-candidates.service.ts
[grounding]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-grounding.ts#L46-L61
[candidate-merge]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-merge.ts#L130-L191
[upsert]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/ingest/entity-upsert.service.ts
[upsert-adoption]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/ingest/entity-upsert.service.ts#L287-L324
[upsert-ledger]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/ingest/entity-upsert.service.ts#L183-L240
[commit-writer]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/commit-writer.service.ts
[participants]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/ingest/participants.ts
[document-meta]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/document-meta.ts
[candidate-commit]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-commit.service.ts
[review-corrections]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/review-corrections.ts#L110-L142
[review-controller]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/review.controller.ts
[candidate-store]: https://github.com/Cursedpotential/propria/blob/e9a945477929df56c61c98fe6581f76b70b28c19/modules/Probata/probata/modules/forks/inite-brain/src/documents/candidate-store.service.ts#L550-L595
[coordination]: https://github.com/Cursedpotential/propria/blob/2f21f0b8b271180c1e682d6f5bb11fb043410668/docs/handoffs/HANDOFF-2026-11-24-review-chat-coordination.md
[main-compare]: https://github.com/Cursedpotential/propria/compare/e9a945477929df56c61c98fe6581f76b70b28c19...2f21f0b8b271180c1e682d6f5bb11fb043410668
[config-compare]: https://github.com/Cursedpotential/propria/compare/2f21f0b8b271180c1e682d6f5bb11fb043410668...fbe0793c313403a99282f102dee0e69578d66703
[analysis-compare]: https://github.com/Cursedpotential/propria/compare/2f21f0b8b271180c1e682d6f5bb11fb043410668...c663b4f36bb711010ffd8abf727e7ef15cd652be
[analysis-ledger]: https://github.com/Cursedpotential/propria/blob/c663b4f36bb711010ffd8abf727e7ef15cd652be/docs/handoffs/HANDOFF-2026-11-24-analysis-test-ledger.md#L23-L46
