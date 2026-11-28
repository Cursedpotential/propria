# Workbench rebuild and repair plan

**Decision supported by this investigation:** rebuild the user-facing workspace around collections and complete extracted packages, while retaining the working parsers, readers, identity writers, metadata corrections, Temporal activities and Surreal transfer machinery. The existing interaction model fragments a single job across screens and fails to communicate what has actually been saved. Reinstalling the infrastructure would not resolve those defects.

**Current state:** live read-only audit complete to its stated scope; contact failure boundary verified; 31 historical complaint families reconciled with source pointers; implementation plan prepared. No product code, canonical case records, identity mappings, evidence decisions, extraction runs or deployment were changed. The live defects remain open.

Read with the [live browser audit](Probata-live-browser-audit-2026-10-14.md), [25-image original gallery](evidence-gallery.html), [contact diagnosis](contact-pipeline-diagnosis-2026-10-15.md), and [historical complaint ledger](historical-complaint-ledger-2026-08-31--2026-10-15.md). The original audit ZIP remains its original dated snapshot.

## Why the workflow needs rebuilding

The failures reinforce one another:

1. **State is misleading.** A completed import can open an HTTP 409 result; analysis returns HTTP 404; a successful contacts dry run reports simulated “created” counts while no identities are saved. Historical extraction failures were also reported as looking successful.
2. **The thing being reviewed keeps changing.** A source file becomes an activity, a conversation, an extraction panel or a package without an obvious continuous identity and selection. The owner asked to review the entire package, including non-conversation artifacts.
3. **Known information is not made usable.** Contact names survived parsing but remained in an unfinished dry-run handoff. The review screen asks for them again. Missing aggregate fields become zero instead of unknown.
4. **The screen serves machinery before the task.** Original previews and messages lose space to technical controls and panels. Mobile inherits unusably narrow desktop panes. Ordinary files expose unrelated phone/AI controls.
5. **Existing work is disconnected or unaccepted.** Source components exist for bulk processing, correction, package review, entities and Surreal transfer, but their presence is not proof that the live combined journey works.

The September/October history already asked for metadata derived before correction, batch intake, source-specific viewers, whole-package review, visible graph edges, resumable processing, plain English, and real buttons calling existing tools. This plan treats those as requirements with acceptance gates, not optional enhancements.

## The working experience

The owner should be able to say: **“Show me what came in. Let me inspect it, correct it alone or in groups, see what was extracted and why, then send the selected material for analysis.”**

The main workspace keeps four things together:

- **Collection:** current folder, source package or saved search; exact scope and count; selection that survives opening an item and returning.
- **Content:** a large, resizable original/result viewer chosen for the source type. Opening an item shows its usable content first.
- **Properties and corrections:** extracted values with provenance; meaningful labels for gaps, conflicts and ownership; individual or bulk corrections with a visible affected set.
- **Findings:** records, chunks, entities, events, relationships and timeline as views of the same selected package, each linked to supporting source material.

Keep the navigation small. Sources locates and selects material; Read/Review opens the selected collection and its results; Activity is progress, held work, failures and receipts; Case supplies relevant case context. Cross-links carry source/package/version and selection. Search is an operation within the declared collection/corpus. Imported conversations and Extractions become appropriate content views, not disconnected places that lose the selection.

On a phone, use one full-width view at a time: collection → content → properties/findings → back to the same position. Preserve a small selection/action summary. Do not squeeze the desktop's simultaneous panes into a phone.

## Journey map and acceptance

| Owner step | Main screen behavior | What must be proved |
|---|---|---|
| 1. Open indexed file/folder | Browse/search full declared scope; show parent path, kind, size, source/package membership and existing results. Select a file, folder or exact result set. | Same-name results distinguishable; search reaches unloaded records; collection/selection persist. |
| 2. Verify relevance | Open original immediately in a suitable viewer; compare source and derived output when present. | Text/media/attachments readable; unknown/missing content clearly marked; source link resolves to exact version. |
| 3. Inspect integrity/provenance | Existing digest, receipt and source history in properties, with honest absent/unverified states. | Do not claim hash verification from a filename or a displayed badge. Preserve the newer context/evidence distinction; no invented universal custody gate. |
| 4. Select parser/extractor and process | Detected source type, suitable default, choices only where useful; exact batch preview; clear queued/running/partial/failed states. | Real existing activities invoked; no lost successes on retry; receipts distinguish simulated, saved and published work. |
| 5. Review the entire result | Read appropriate records and all produced artifact families; supporting spans, counts and source correspondence visible. | No silent repeat generations or missing artifacts; results accessible from completed activity; source and result counts reconciled. |
| 6. Fill gaps/context | Correct fields, add context, reassociate records and repair missing findings; bulk where applicable. | Before/after preview, expected revision, durable correction receipt, reopen and independent readback. |
| Next: analyze selected material | Preview exact included source records/findings; send through existing governed transfer; open resulting entities/edges/analysis. | Stored input manifest matches transferred/read-back counts; provenance/source links remain; analysis publication and evidence promotion are separate. |

```mermaid
flowchart LR
 A[Indexed collection or search] --> B[Select one or a group]
 B --> C[Read original and inspect properties]
 C --> D[Process selected material]
 D --> E[Review complete result]
 E --> F[Correct gaps and associations]
 F --> E
 E --> G[Preview selection for analysis]
 G --> H[Send through existing Surreal workflow]
 H --> I[Read findings, entities and edges]
 I --> C
 D --> J[Activity: progress, holds, failures, receipts]
 J --> E
```

## Preserve and connect the existing implementation

This map describes inspected source, not a verified deployed release. Frontend worktree `extracted-package-web-20261012` was inspected at `f3f92aeff`; complementary backend `backend-package-review-20261012` at `5ccd35c25`. Reconcile ownership and current revisions before integration.

| Existing capability | Concrete source | Reuse and missing work |
|---|---|---|
| File/folder batch processing | Frontend `sources-screen.tsx:388`, `process-selection.ts:9` | Retain accepted receipts and skip acknowledged items on retry. Add stable cross-page selection and truthful batch totals/exceptions. |
| Conversation extract/send | `selectable-conversations.tsx:13`, `use-conversation-actions.ts:16`; API `types/conversation_actions.py:23` | Reuse extractor picker, actions and receipts. Existing limit is 200 threads/16 extractors; local selection covers supplied loaded items. Add an explicit persisted selection contract for whole result sets. |
| Source metadata corrections | `file-metadata-screen.tsx:95`; API `types/source_metadata.py:197` | Preserve recorded metadata, sidecars and attributed correction overlays. Compose bulk operations around the single-file writer; retain per-item revisions/digests and partial outcomes. |
| Native package review | `context-package-workspace.tsx:21`, `package-items-grid.tsx:18`, `package-item-editor.tsx:117`; backend `runtime/context_packages.py:81` | Reuse sections, original viewer, source locators, revision guards and retry. Replace single-item-only selection and generic JSON supplement editing with typed/bulk controls. Header metadata is currently read-only in this inspected surface. |
| Entity/event corrections | `entity-extraction-client.ts:214`, `entity-card.tsx:187`, `entities-panel.tsx:49` | Retain rename/type/alias/association/merge/split mechanisms, supporting spans and validation digest. Integrate with selected package; invalidate validation after an edit. |
| Relationships and clocks | `search-relationships.tsx:9`, `package-relations.tsx:14` | Preserve real returned edges and list alternative. Filesystem snapshots/50-edge reads and loaded package sections are not complete analysis graphs. Expose scope and paging. |
| Contact ingestion | Canonical engine `contacts/workflow.go`, `activities/contacts_import.go`, `postgres/case_identity_contacts.go` | Preserve parser, grouping, held-cluster handling, identity attribution and rollback/commit boundary. Make the dry-run/held/materialized distinction visible and complete the authorized application path with readback. |

Frontend component paths above are under `E:/AI_Workspace/Projects/Propria/_worktrees/extracted-package-web-20261012/modules/Probata/probata/modules/workbench/web/src/components/` unless a client/hook is named; those are under `src/lib/` or `src/hooks/`. API paths are under that worktree's `modules/workbench/api/app/`; native backend pointers use `backend-package-review-20261012`. Canonical engine paths are under `E:/AI_Workspace/Projects/Propria/modules/Probata/probata/modules/engine/`.

Native package review and legacy normalized extraction have deliberately different correction/commit contracts. Adapt both into one experience. Native acceptance is documented as held in the inspected backend; a commit there means canonical analysis approval, not evidence promotion. Do not collapse those actions to one generic Accept button.

## Identity and metadata in plain English

An identity form must say which question it answers:

| Field/action | Plain-English meaning | Required scope |
|---|---|---|
| Source/account owner | Whose account or device produced this export? | Source version/package; may differ from its provider or custodian. |
| Address-book owner | Whose contact list supplied this name? | Contact source, date/version and original entry. |
| Person associated with number/account | Who is this identifier believed to belong to? | Matching basis, conflicts, validity period and affected records. Shared/reassigned numbers are possible. |
| Sender/recipient | Who sent/received this communication? | Message direction and source context; source ownership does not answer it by itself. |
| Name from source | What label was actually in the export? | Preserve original spelling and competing labels; do not silently replace them. |
| Case relationship | How does the person relate to this matter? | Distinct from ownership, message direction and identity confidence. |
| Confirm association | Have I reviewed this proposed link? | Exact proposal and affected set. No implied evidence promotion. |
| Merge people | Are these two existing person records the same person? | Explicit merge preview with references/impact; separate from a display-name edit. |

For Contact A, the desired card would say: “This contact export lists a name for this number. The candidate was parsed but not saved to the people registry. The checked records contain 2,157 message-participant and 34 call-party occurrences without a person. Review the source and proposed association.” It must not claim the contact card proves identity or that an import simulation saved anything.

Bulk editing uses three unambiguous controls: **leave unchanged**, **set to value**, **clear where allowed**. Mixed values stay visible. The preview reports applicable, conflicting, unavailable and stale records. An item-level failure does not erase prior successes or claim the whole batch succeeded. Save returns attributable per-item receipts and a collection summary; reopen reads persisted state.

## Graphs and extraction validation

The default finding view should answer five questions without requiring database knowledge:

1. What did the extractor find?
2. Where, exactly, did it find it? Open the original page/message/time range and highlight support.
3. Why was this associated with this person/event/document?
4. What is missing or uncertain?
5. What can I correct, and what will that correction affect?

Provide graph and list views of the same actual edges. Selecting an edge produces a sentence such as “This message mentions this person,” its supporting source locator, time basis, extraction version and review state. Show only meaningful edge types, with filters and counts for unloaded results. A decorative graph or a filesystem graph cannot substitute for the selected analysis graph.

Reuse the existing validation checks for current generation, valid names/types, aliases, live targets, duplicates, source messages, available support, time and entity/event links. Label the result “Structural checks passed” where that is all it establishes. Whether a finding accurately represents the source remains visible to human review; a green check cannot certify semantic correctness by itself.

Editing a finding invalidates the prior validation digest. Revalidation and any authorized publication refer to the exact corrected revision. Missing events, mistaken associations and context additions retain original extraction output plus correction provenance.

## Exact selection for analysis

The inspected existing transfer accepts `thread_ids` plus one `include_extractions` boolean. It is useful for whole conversations but does not express selected documents, entities or events across packages. Extend the adapter to an exact reviewed selection manifest and reuse the current governed transfer workflow.

The manifest identifies source/package/version, selected item/finding IDs, expected revisions and explicit exclusions. Large payloads stay behind references, following the existing activity contract. Before sending, display included counts and unsupported members. Afterward, display saved/transferred/failed counts and the graph/result readback. Make “all loaded rows,” “all matching results” and an explicit selection visibly different. A cap must be stated; it must not silently truncate the user's selection.

The PostgreSQL custody/governance authority and existing Surreal analysis role remain intact. Raw context and search retain the current routing rules; no universal new database hop, duplicate graph writer, or blanket evidence gate is introduced.

## Reuse the supplied UI projects

The owner directive is recorded in [the September 14 block-library reference](E:/AI_Workspace/Projects/Propria/docs/reference/shadcn-block-libraries-2026-09-14.md:7): use existing blocks for chrome, keep Glide/TanStack and project tokens. [The September 22 supplied-project list](E:/AI_Workspace/Projects/Propria/docs/reference/maybe-useful-apps-2026-09-22.md:1) and the October 12 package handoff provide concrete donors.

| Donor | What to reuse | Verified adoption / concrete next action |
|---|---|---|
| Existing SBV forensic fork | Message/call/media viewers, source-aware conversation display | Source attribution and render calls exist. Retain and integrate these into the shared package viewer; verify full source/media behavior. |
| RAGFlow-inspired layout | Resizable collection/detail/source arrangement | Existing notice says layout pattern adopted, no RAGFlow source copied. Use the present composition as the workspace basis. |
| Glide + TanStack | Dense grids, queries, navigation | Actually used. Extend selection and persistence; do not replace them to solve a layout problem. |
| [FB Messages Archive Explorer](https://github.com/serogee/FB-Messages-Archive-Explorer) | Messenger date headers, reactions, media, readable bubbles, source-result navigation | Owner supplied it; October 12 handoff still deferred it. The current primary README confirms these viewer functions and MIT licensing. Pin a donor revision and adapt the viewing portions to existing source APIs; omit archive-deletion behavior. Deliver a real Messenger journey. |
| [shadcn sidebar/components](https://ui.shadcn.com/docs/components/base/sidebar) and saved COSS/ReUI/block references | Sidebar, drawers, forms, tabs, loading/error states | Existing official components provide shell building blocks. Choose compatible primitives from the already retained references, adapt to project tokens and keyboard/mobile behavior; record source/license for copied blocks. Do not copy old component counts/prices from the saved article as current facts. |
| [turbopuffer-gui](https://github.com/MrPeker/turbopuffer-gui) | Vector record inspection/navigation patterns | Current primary repo describes a Turbopuffer desktop client. It is an owner-supplied inspection reference, not justification to replace Surreal/Weaviate or add another vector backend. Integration in Workbench remains unproven. |
| [Weavit UI](https://xenoraai.github.io/weavit-ui/) | Weaviate inspection patterns or a separate advanced operator surface | Current primary site describes the Weaviate client. Keep advanced vector administration out of ordinary source review; record a fit decision and useful adopted behavior. |
| Existing timeline dependencies | Real pan/zoom/group/time navigation when required | `react-calendar-timeline` and `vis-timeline` declarations do not prove a delivered timeline. The inspected current package view uses clock cards. Integrate a suitable existing engine for the required interaction and verify it with actual events. |
| Sanity/Directus inquiries | Possible form/admin-shell ideas | Recovered ChatGPT discussion shows interest, not a final stack-replacement decision. Assess only the missing UI capability; preserve current application contracts. |

Public primary pages in this table were checked on 15 October. This is a bounded suitability/provenance check, not a completed donor-code integration or security review. Other supplied parser/extractor references remain in the ledger and are evaluated only where a demonstrated capability gap requires them. Do not restart another parser rewrite merely because the shell is being rebuilt.

## Grouped implementation sequence

| Group | Work and ownership boundary | Dependencies | Done only when |
|---|---|---|---|
| **G0 — P1: release and truthful state** | Integration owner pins live frontend/API/worker revisions, reconciles existing package-review branches/owners, fixes completed-result 409 and analysis 404 routing, defines dry-run/saved/partial/failed states, traces repeated display records to source/version/generation. | First; read-only diagnosis can proceed independently. | The existing failed paths have reproducible before/after browser evidence, actual receipts and count reconciliation. No receipt fabricated; no duplicate removed by body text. |
| **G1 — P1: source ownership and contacts** | Identity/routing owner verifies the old device-holder filing dependency; prepares exact affected set, current contact candidate/held-cluster plan and explicit materialization step; exposes candidates and accurate counts. | G0 for state; verify dependency before applying mappings. | Contact A source → parsed candidate → authorized saved registry association → appropriate linked records → reader/graph provenance is read back. Conflicts and validity periods preserved; future routing and historical repair reported separately. |
| **G2 — P1: collection, search and bulk scope** | Workspace/API owner implements stable source/package identity, server-backed search, grouping, cross-page selection manifest, parent paths and scope retention. | G0 identity/state contract. | Select one, selected rows, folder, and all matching results; inspect/return/page/reload without changing the selected set. Unsupported/capped items visible. |
| **G3 — P1: complete review workspace** | Frontend/viewer owner integrates existing native/legacy package adapters, SBV/media/original viewers, source-specific sections, relevant properties, findings/edges and phone layout. | G2; G1 for correct identity context. | Representative contact, SMS, Messenger, document, image/OCR/sidecar and AI-chat packages show all actual artifacts with source navigation and readable desktop/mobile views. Missing support is explicit. |
| **G4 — P1: individual and bulk corrections** | Correction owner composes typed forms and bulk plans around existing governed writers, expected revisions, attributable overlays and receipts. | G2,G3; identity operations reuse G1. | Mixed fields, stale revisions and partial failure handled; save/reopen/readback proves selected changes; originals preserved; no unrelated item changed. |
| **G5 — P1: processing, retry and resume** | Workflow/action owner connects visible controls to existing independent activities with validation, model choice where applicable, checkpoints and bounded scheduling. | G0,G2; review availability from G3. | Interrupted controlled batch resumes without repeating committed work; extraction failure visible; retry only selected stages; large-file path remains responsive. |
| **G6 — P1: selected analysis and graph review** | Analysis adapter owner extends exact selection where needed and reuses governed Surreal transfer/readback; exposes entities/edges/findings in same workspace. | G1–G5 for reviewed identity/content and revision scope. | Previewed manifest equals actual stored input; read-back counts/errors visible; entity/edge opens exact support; return to source preserves selection; no implied evidence promotion. |
| **G7 — P1/P2: acceptance, reuse and guidance** | Integration/acceptance owner maintains HIST/F/C ledger, donor provenance, current workflow contract, focused tests and live VPS browser evidence. | Continuous; final closure depends on each group. | Every claimed fix has exact deployed revision, actual journey and relevant persistence proof. Open coverage gaps and unsupported types remain visible. |

These are responsibility boundaries for later execution, not instructions to launch competing writers now. First reconcile active ownership; prefer existing worktrees/components over duplicate builds. UI integration, backend adaptation and data repair should have explicit owners and compatible contracts.

## Quick fixes versus deeper problems

| Small, focused repairs | Deeper changes that cannot be closed by relabeling |
|---|---|
| Replace fabricated zero breakdowns with accurate or explicitly unavailable counts. | Complete held contact materialization and correct source-owner routing with governed affected-set repair. |
| Put original/result content first; collapse technical detail; hide controls irrelevant to selected source type. | Shared source/package identity, persistent selection and exact bulk action semantics. |
| Show parent paths, current search scope, loaded versus total counts and precise action labels. | Server-backed search and paging across the declared corpus. |
| Explain simulation, saved results, partial failure and retry actions in English. | Backend state/receipt alignment, source-version/generation reconciliation and duplicate-safe resume. |
| Phone view switches to a single content pane; preserve keyboard focus and return position. | Whole-package typed corrections with revision conflicts, durable readback and selected analysis manifests. |
| Keep reading available when an analysis panel fails; show a focused analysis error. | Repair live analysis route/capability mismatch and prove actual downstream graph outcomes. |

No P0 incident was demonstrated by the read-only sample. This is not a security assessment or proof of absent P0 defects. Existing F01–F07 are P1; F08–F13 are P2; contact C01–C03 are P1. Historical priorities indicate task impact, not independently verified current regressions for every row.

## Acceptance pack for execution

Use controlled, clearly separated content for writes. Do not assume the Dev toggle creates an isolated case. The current audit permits reads and documentation only; the following are execution acceptance scenarios to run in an authorized test scope or after explicit authorization for the particular case change.

1. **Contact A:** the existing source/hash/parser/read-side trace is the baseline. Validate the saved mapping path with a controlled counterpart first; any real-case application requires approved scope and independent registry/participant readback. Unconfirmed source labels remain unconfirmed until reviewed.
2. **Mixed package:** one SMS export with media, one Messenger export, one document, one image/OCR/sidecar package, and one AI conversation. Review all produced types; distinguish original, derived and corrected content.
3. **Bulk metadata:** select across two pages; preview mixed fields; induce a stale revision and one invalid member; apply permitted items; reopen; retry only failures. The exact unaffected set stays unchanged.
4. **Batch processing:** fail a bounded stage midway; preserve successes, show failed inputs and resume without duplicate materialization. Validate a representative large-source path separately from tiny fixtures.
5. **Analysis selection:** choose a subset of records/findings; inspect manifest; dispatch using the existing transfer; compare stored/read-back counts and source locators; view entities and relationships; verify no evidence promotion occurred by implication.
6. **Navigation/accessibility/mobile:** keyboard-only select/open/back/edit/cancel, visible focus, labeled controls, accessible grid/list alternative, 390px single-pane flow, paging/filters preserved after Back and reload. Record a formal accessibility audit separately if it has not been performed.
7. **Error and state:** missing result receipt, unavailable analysis endpoint, absent attachment, partial extraction, held contact cluster and empty search have specific states and useful next actions. Normal reading remains usable.

Run required product checks from the applicable Workbench guidance when code changes occur: lint, build, smoke and Storybook build; browser-driven checks only on VPS/CI, never the owner's desktop. Those checks do not replace exact release verification and live acceptance. No such code-change test suite was run for this read-only audit.

## Completion discipline

The history search is broad but bounded: 123 active and 7 archived local Codex logs, 3,901 recent Claude files, accessible ChatGPT active/archive lists, and targeted primary reads. Older active ChatGPT entries, opaque replies and unreviewed candidate matches remain gaps. Existing recall had Docstore search failure and memsearch timeout; successful Docstore handoff storage is a separate check.

Do not close the project with “all fixed” while these live gates remain unverified. A future closure report should name each HIST/F/C row, changed component, deployed revision, observed behavior, persistence evidence and limitation. That is how repeated complaints stop being restated as newly discovered requirements.
