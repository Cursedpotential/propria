# Completion execution order

Byline: Codex / GPT-6 / 2026-10-18. This is a reviewable plan; implementation is not started by writing it. The owner's retained-worktree choice remains in force.

## 1. Establish the integration baseline

The primary checkout is `main` at `73d9904df845fe4a6c53049e38a8b98a6aa1f1e7`, eight commits ahead and 178 behind fetched origin/main. It also contains shared edits and locally delivered handoffs. Start completion with a reviewed allowlist of the eight local-only commits, the equivalent main fixes, and the owned shared changes. The audit found exact main equivalents for some of that history; preserve later owner corrections from the actual current handoffs.

Do not bulk merge old branches or replace this dirty checkout. Select the existing appropriate integration checkout from the register, establish its owner and current HEAD, then make only the scoped integration changes authorized for that lane. Branch-only work is inventoried; creating more worktrees is not a default planning step.

Before a source batch, compare both local and remote tips. Twelve branch pairs differ, including PR17's local checkout four commits behind its remote. Explicit PR bases in the branch register determine stacking: PR20/18 depend on selector work; PR17 depends on operator integration; current backend/runtime PRs must be reconciled with the selected workspace release.

**Exit:** one pinned integration baseline per batch, named writer/owner route, exact delta/requirement list, preserved source and rollback references. Resolving Git divergence does not itself approve deployment.

## 2. Close duplication without reimplementing it

For the fifteen clean checkouts whose committed work is in main, there is no committed patch to rebuild. Check existing lane acceptance/retained receipts and record remaining product gaps, if any. Keep registration as directed; future verified retirement is a separate cleanup action.

For the 77 checkouts with integrated commits and pending local status, review only the remaining delta. Start with the 186 pending file versions already matching main, then the fourteen matching successors. Matching versions need no port; preserve their provenance/receipts. Missing files, index-less review state and untracked transports do not become implementation work automatically.

For the eighteen checkouts with committed work covered by later branches, use their recorded successor. Five still have local changes. The three placement branches and Family-domain branch have targeted patch-equivalence evidence; runner/selector and other ancestry relationships are pinned separately.

**Exit per checkout:** every committed patch and every pending file has a disposition: integrated exact version, needed unique change with requirement, retained receipt/reference, intentional inspection state, or explicit unresolved question. A partial file match cannot close the whole checkout.

## 3. Finish the current product lanes in bounded batches

The lane inventory and all associated worktree IDs are in [COMPLETION-QUEUE.csv](COMPLETION-QUEUE.csv). Suggested order follows current owner priorities and existing dependencies:

| Order | Lane and existing lead route | Concrete next batch | Completion evidence |
|---|---|---|---|
| P1 | MCP / `Audit Propria MCP integrations` | Consolidate PR20 corrections and PR18 sync menu on their real base. Keep Family independently selectable with resources/prompts/private assets and preserve machine tokens. | Pinned union revision; actual native tool/resource/prompt parity; fresh browser OAuth and real read execution; client limitations recorded. Existing reported deployment checks are reusable evidence only for their exact pins. |
| P1 | Docstore / its existing server owner | Connect repository change delivery and updater startup to the existing module CocoIndex application, using its existing tracking state. Review root duplicate scripts only as historical copies. | Exact local source/hash, hosted source copy, governed revision and searchable result; conflict/retry/reopen receipts; one indexing writer. No competing fresh-state updater. |
| P1 | AI-native + Workbench / existing processing and UX owners | Implement only missing October18 R0/R1 behavior from current repair and PR17 sources. Preserve full AI native exports/assets/works, Go/Semantica/LangExtract choices, broad Neo4j projections, quick Hindsight marks and cross-source Surreal selection. Include basic bulk review in the first useful slice. | VPS open/read/search/extract/review journey with exact source support, per-Activity and per-graph-lane receipts and durable reopen/readback. Neo4j inspection works before optional focused Surreal inclusion. AI remains context outside PG human-message bodies. |
| P1 in parallel with AI R1 | Core timeline / existing Timesketch fork and timeline owner | Use the existing generation/projector/importer and fork curation seams to create timelines from context event candidates. Preserve collection membership, point/interval/unknown/relative time basis and source-linked individual/bulk corrections. | Authorized VPS timeline create/open/source-open/edit/reopen journey; canonical generation, membership, projector and fork per-member readbacks. Timeline creation does not wait for Surreal curation or full as-lived analysis. |
| P1/P2 | Workbench bulk R2 | Port missing correction/retry/viewer behavior from old backend/package/UI checkouts into the current workspace. Preserve shared selection, typed leave/set/clear operations and per-item partial results. | Selection survives paging, exact preview revisions, authorized save, partial failures, retry and reopen; applicable complaint rows linked to browser and storage evidence. |
| P2 | Source placement / existing G01-G07 owner | Use R5 integration, not independent catalog/engine/Sources rewrites. Add only current approved home/package/recovery requirements. | Actual disposable-schema persistence/concurrency proof; bounded authorized object readback; exact parent/member and native/legacy links; recovery without duplicate move/write. |
| P2 | Case Vault/catalog + legal binding / current remediation owners | Reconcile G20-G23 and ongoing G24 reader assumptions against actual catalog identities/columns/relationships. Retain legacy links and known source homes. | Exact final-member/source-version/object receipts, reader configuration and real query/readback; no source relocation inferred from taxonomy or corrected defaults. |
| P2 | Super Index / current Super Index owner | Compare old automatic-cycle deltas with main and current runtime, preserving existing classifier decisions and cache/budget behavior. | Source commit, worker/image/schedule pins, bounded index/search result coverage and intended user journey. Paid eval remains subject to its unresolved resume/fresh, key/model/workspace/spend preflight. |
| P2 | Contacts/device + legal/mobile | Apply current identity distinctions and shared versioned record contracts; salvage missing editor/catalog/strategy behavior. | Exact affected-set preview, authorized link writes, mobile/workdesk/MCP same-record readback, preserved original/working strategy and adopted drafts. Historical real-import holds remain with their owner. |
| P2 | Portal + one-case controls | Repair demonstrated current route/status and replay/admission gaps after the selected backend is pinned. | Actual portal/browser route, one case with independent controls, focused server checks and exact replay/receipt recovery. |
| P3 | Later custody analysis | Compare as-lived/approved-bridge/source-resolver deltas with current use case, preserving clocks and later realization separately. | Governed selected graph/write/readback and source-pinned analysis journey, distinct from intake/review. Existing owner holds remain. |
| P3 | Evidence promotion/package | Retain drafts until the later explicit selection/approval phase. | Eligible originals and exact version/custody/package proof; explicit owner admission and separate acceptance. This does not gate current context intake. |

The Workbench R1 slice must not wait for every contact, source adapter, donor evaluation or later analysis feature. Core Timesketch creation starts alongside it; broad Neo4j graph retention/inspection precedes optional focused Surreal curation. The [October18 rebuild plan](../workbench-rebuild-20261018/REBUILD-PLAN.md), [10:55–11:00 correction](../workbench-rebuild-20261018/GRAPH-ROUTING-AND-HINDSIGHT.md), and acceptance/complaint registers supply the feature-level detail rather than a new competing feature backlog. The older evidence manifest remains a dated snapshot; refreshed source hashes record the correction without overwriting that history.

## 4. Complete each retained worktree through the same short procedure

1. Read its row, current owner handoff and exact commit/file evidence. Locate the current working sibling. Confirm whether the old requirement survives; if it changed, record the specific newer source and remaining reusable behavior.
2. Record only the missing behavior and smallest current delta. An old branch's whole diff against main includes historical divergence and is not a patch allowlist.
3. Implement in the existing authorized lane. Preserve concurrent work, originals and native locators; use explicit paths. New tools/routes/Activities carry required docstrings, and affected work surfaces receive the behavior.
4. Run meaningful focused checks on the approved VPS/runtime. Validate conflicts, partial failure/retry/idempotency and source-binding boundaries relevant to that change. Do not run paid evaluations or corpus jobs merely because they exist in the checkout.
5. Review/integrate the exact source pin and its PR dependency set. Follow the existing deployment lane when that implementation is authorized; record deployed revision separately from source tests.
6. Exercise the real representative user journey and read persisted state back. Record source, tests, deployment, indexing and user acceptance independently. A healthy service or successful component test does not close the feature.
7. Update the local register and governed note with a source/version/locator and result. Keep the worktree registered until it qualifies for the owner's verified-merged cleanup policy.

## 5. Ownership and stopping conditions

This chat owns only this completion package and its audit artifacts. Existing product owners retain their source, live services and private data. No messages or new agent assignments were sent by this plan. New work should be routed through the existing owner before a writer begins; an old worktree name alone does not establish ownership.

Context_Files remains stopped. The paid Jev lane remains held on its specific unresolved choices. Later evidence admission and source relocation are not implied by completing code or checking a supersession box. Ambiguous replacement findings stay unresolved with an exact next check; they do not justify deletion or a new parallel implementation.

## Maintenance

Refresh refs/status before executing each batch. The registers are derived audit artifacts with exact input paths. Their generators are retained privately in the cleanup receipt folder; do not hand-edit generated evidence columns. Add current semantic decisions to this assessment/plan with the supporting source and regenerate planning disposition fields as necessary. Source registries/tool catalogs remain generated from their owning docstrings as required by AGENTS.md.
