# Original work-product contract continuity audit

Research `/root/products_contract_audit`, explicit model `gpt-6.2-sol`; preserved by Codex on 2026-11-22. Inspected `ca91619ec`, `16e2679c3`, then integrated `a675f306d`. Source-only; no source edits, application execution, database writes or deployment by the agent.

The original handoff's `Graph_Semantics.md`, `Implementation_Checklist.md`, `contracts/analysis_contracts.py`, foundation models, corrected graph 05 and Phase 4 files govern. This audit identifies code changes needed to preserve those meanings; it does not redefine the deliverables around the current publisher.

## Current typed coverage

| Required record/artifact | Actual S5 behavior and gap |
|---|---|
| Assertion | `asserts`, `reports`, `quotes` become `claim`, all with `statement_kind=assertion`; quote/proposition/stance/hedge/knowledge basis/attribution/keep reference retained; factual-status default unassessed. Explicit P3 ai_context/needs_testimony also map to claim |
| Event candidate | `event_occurred` becomes candidate event; explicit same-batch `event_link` can connect a kept claim and pin its revision; `describes` is an account link, not proof the event occurred |
| Recollection | Brain pack has recollects/recalls_uncertainly and P3 permits recollection, but S5 skips it unless retyped to a supported kind; remembered time, statement time, memory basis/prompt/subsequent exposure do not become a typed recollection |
| Observation, thought, question, evidence lead | No S5 mapping. Draft claim supports observation but writer always chooses assertion. Brain episode predicates, including cooperation and repair, do not become the planned behavior records |
| Conversation Analysis Packet | One post-P3 packet only for a conversation with mapped keeps. Pins outputs/spans/plan/S5 snapshot; link and prior-review refs empty; coverage is batch-wide; no packet for an empty/all-rejected/all-unsupported result |
| Other five artifacts | No producer for Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Gap Ticket or Change Impact Record. Existing event-reconciliation schema/read does not supply a producer. S5 rejects conflict actions |
| Behavior layer | No behavior observations, versioned annotations, association candidates or pattern hypotheses from this path |

Source: `server/temporal/package_analysis_projection.py` selected_type, packet construction, claim/event projection and main publication; `server/review/models.py` candidate kinds; `modules/forks/inite-brain/packs/ai-chat.pack.json`; Phase 4 `2026-11-22-04-analysis-knowledge-and-timeline.surql`.

The reusable sibling is `server/analysis/intermediate/brain_adapter.py::build_candidate_batch`: it validates a typed bundle and returns native DTOs carrying exact span, role, revision and snapshot references without making a model/service call. It serves the intermediate_context external pack. Active S3c submits through ai_chat; S5 does not consume that bridge. Older ctx_* / intermediate_revision publications are not proof of this new path.

## Identity, source and review

The applied P3 journal binds owner/decision/workflow/batch revision/package/occurrence/version/generation and P2 plan revision/digest. S5 reopens the pinned generation, verifies the records digest, resolves each native ordinal uniquely, checks Studio's provider version and Holdings' initial SHA-1. Anchors preserve export hash, conversation/turn, source occurrence/version/generation/key, ordinal and native source words. Provider version participates in matching but does not populate the existing review anchor's B2-version field.

S3c's role-labelled submitted text maps Unicode code points back to native turns. S5 rechecks Brain document locator and scope hash, compares an unchanged quote against the submitted text, and removes inserted role labels/separators from native anchors. A multi-turn claim quote joins slices with newlines; the individual source anchors remain exact quotation authority. Workbench opens the pinned turn; it does not pass or highlight span offsets.

Field-level review, keep rows and exact item revisions are written transactionally with compare-and-write revision protection. Prior corrections are reused only after finding the same Analysis ID. That ID includes a Brain match-key discriminator dependent on document/candidate/offsets; rechunking or re-extraction can bypass lookup. Packet prior-review refs remain empty. Per-item author_ref uses the P3 decision ID as person:matt_salem's revision; no matching person revision resolution was found. These are open continuity issues, not permission to infer identity or discard earlier review.

## Time and processing

S5 keeps said_at distinct from occurrence and recorded time. An offset-aware owner correction can supply statement time. Supported source-grounded date proposals populate stated/resolved bounds; relative/seasonal words can remain stated while occurrence stays unknown. Discovery remains unset; occurrence/applicability reference bindings are absent. The snapshot uses P2 plan time, generation/catalog revision and Brain run IDs, but lacks prompt/code versions and a scoped raw-output revision reference. There is no packet or as-of-revision read in the current Timeline path.

The claims query's dated branch uses the selected clock; the undated branch hardcodes occurred_start even when the UI selects said_at. This deterministic backend query defect remains for the backend lane. The root's new result links explicitly use occurrence time in both dated/undated destinations, so they do not depend on that defect.

## Safe frontend continuation and reviewed meaning

ClaimRow already receives attribution_note. Ordinary P3 keep/reject does not create a confirmed said_by person edge, so show the stored source attribution separately from the missing linked speaker. No person identity is minted. Preserve source quote/proposition, kind label, knowledge basis, stage, relevance, uncertainty and review state separately. Use “not recorded” for a missing factual-status field; unassessed must be an actual response value. Do not put the “No quote” placeholder in quotation marks.

Independent follow-up confirmed the root's package-level dated/undated links clear date/review filters, use occurrence axis and separate aggregate decision counts. Stored exact_text is displayed verbatim beside a link accurately labelled as a source turn; full source pins survive. The root corrected the two fallback-copy findings above.

## Prerequisites and unresolved semantics

Live processing needs the real retained/Studio match, Brain-enabled run/pack/hold and quote scope, Matt's P3 decision, S5 registrations/scoped writer and Analysis tables, then a deployed read of the same claim/event/source. Phase 4's earlier empty-schema observation is dated and was not rechecked by this agent.

The publisher sets reviewed for a tick while typed-design notes retain source_checked as an unapproved default and Q26b as open. Do not resolve that semantics by a frontend label. P3 can offer Keep on generated/ungrounded/unsupported candidates without exposing kind/span corrections; S5 can reject generated items lacking explicit ai_context or skip unsupported kinds. The five producers, behavior mappings, rejected-candidate disposition and horizon/snapshot reads remain implementation/reconciliation work. No generated diagnosis, evidence relationship or factual verification is authorized by a tick.

Root sent these concrete gaps to Claude's backend/deployment lane while implementing the independent frontend increment. The schema/copy approval boundary remains separate from implementation source.
