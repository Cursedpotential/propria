# U10 bulk review checkpoint

Byline: Codex · GPT-6 · 2026-10-21. Source-level increment verified; integration and deployment remain open.

## Reservation

Branch `codex/wb-bulk-review-20261020`, verified origin/main
`7d9727a46b3ece1f3dbee31991f3942f636eb042` (remote and local agree).
Own new Workbench `api/app/{types,repo,service,runtime}/bulk_review.py`,
`api/tests/test_bulk_review.py`, `web/src/components/review/bulk-review-panel.tsx`,
`web/src/lib/bulk-review-client.ts`, their scoped specimens/tests and this handoff.
One additive router composition in owned `runtime/review_overlays.py`.
U18 donor files are dependency copies, unchanged; source receipts retained.
Do not edit U04/U02 business controllers or U01 shared execution registration.

## Verified existing seams and dependency request

The named legacy `source_metadata.correct_metadata` requires a subject digest,
rejects JSON null corrections and addresses preview files. Its Hindsight sibling
requires normalized human-message IDs. They cannot be the context-first AI path.

Preserved branch `codex/backend-package-review-20261012` at `5ccd35c25` provides
`postgres/source_package_review.go`, `source_package_review.sql` and
`runtimeapi/source_package_review.go`: native source-version metadata writes to
the SAME `context.source_metadata_correction` ledger, nullable legacy coordinates,
attributed replay and expected-revision checks, with JSON null support.
U10 composes its metadata operation via the existing native HTTP route. Parent
must reconcile/integrate that source and reviewed schema through its owner;
U10 neither applies production DDL nor copies candidate-commit machinery.
That branch has unrelated dirty proffer/worker changes; those remain untouched.

Source-level review is independently implementable. Passage/result mutation
needs U04/U09 authoritative locator/generation validation and is explicitly
unavailable until that adapter is supplied; no invented normalized AI IDs.
U01 owns durable multi-command scheduling. Each U10 command is independently
retryable; no context processing, extraction, transfer or evidence action starts.

## Preflight limits

Read current shared common/U10/owner-correction/full handoff and module-first
contracts; governed `document:n76j29ilvjllkr3dc14n` read successfully. Related-update
query returned partial coverage (ADR lookup unavailable). Built-in memory,
memsearch and injected CNF/.remember were consulted. Full independent Codex-week
and Claude transcript sweeps were not completed. Installed required thinking
skills were read; karpathy-guidelines was not found in the skill inventories.

## Delivered source-level increment

This is the bounded U10 increment, not completion of every U10 acceptance row.
The parent chat is `01a13a49-2627-7e40-809e-7d71d43177b6`; this unit is
`01a15e4c-f1f7-7dc0-af20-175022e08c22`. Continue the existing branch/worktree.
Initial implementation was preserved at `76a234401b49b94a1178108845adcc81fb113af9`.

- Save and reopen immutable query membership in the existing correction ledger.
  Supported query inputs are explicit source versions, registered format,
  filename substring and saved-mark filter, plus explicit exclusions. The server
  reads a complete bounded snapshot, rejects over 100 matches, and never silently
  substitutes the loaded browser page. Retry of a committed selection reopens its
  original members before evaluating a changed catalog.
- Independently leave, set or clear Hindsight, Known original, Evidence candidate
  and Send to Surreal. Each field keeps its own revision, stable command ID,
  authenticated actor and native receipt. Evidence candidate is only a shortlist
  annotation. Send to Surreal is only a mark. Neither dispatches processing.
- Typed scalar metadata and optional-note edits use the same native writer.
  Zero, false, explicit null and Clear remain distinguishable. Structured values
  are rejected here because the native writer merges objects; specialized typed
  editors must define their own replacement semantics.
- `BulkReviewPanel` composes U18's actual Origin UI accordion/radio controls,
  TanStack Query and existing buttons. It pages and filters saved membership,
  opens exact source pins, keeps per-command partial/unknown outcomes, and retains
  frozen retry identities in sessionStorage before dispatch. A storage failure
  stops dispatch. Unknown commands reconcile before another edit is permitted.
- Dev writes fail before persistence/dispatch; the operating-mode dependency
  retains the existing single-case contract. No AI bodies enter PostgreSQL.

All source pins are registered version + exact source reference + source scope
and `$` locator. Evidence eligibility currently recognizes verified provenance
with the engine's SMS Backup & Restore, call backup and Facebook Messenger format
names. AI formats are ineligible. Other formats wait for the source-owner origin
adapter; a label supplied by the client is never eligibility evidence.

## Host integration contract

Router composition is additive in `api/app/runtime/review_overlays.py`; no edit to
`main.py`, auth middleware or a shared processing registry. Relative to
`/api/proffer/bulk-review`, the endpoints are:

- `POST /selections`: stable selection ID, anchor version, supported query and exclusions.
- `GET /selections/{anchor}/{selection_id}`: exact persisted manifest.
- `GET /sources/{version}`: independent current fields/revisions and eligibility.
- `POST /commands`: one typed revision-checked command with per-item outcome.

U02/U04 can call `saveReviewSelection`/`reopenReviewSelection` from
`web/src/lib/bulk-review-client.ts`, then render `BulkReviewPanel` with the returned
manifest, explicit mode and `onOpenSource(pin)`. Its default adapter uses the BFF
routes; Storybook deliberately supplies a synthetic adapter. The component keys
state by operating mode, selection ID and revision. Host selection creation and
navigation remain owned by U02/U04. Do not present the specimen as integrated.

## Retained verification and its limits

Receipts are adjacent in `u10-bulk-review/`. All heavy checks ran on ovh-files in
the existing devbox under `/home/kasm-user/wb-u10-20261021`.

- Focused API suite: 21 passed, including route actor binding, forged actor
  rejection, Dev denial, filtered selection, typed edits, stale revision and replay.
  These are recording-boundary tests, not the persistence proof.
- Ruff: all six new Python source/test targets passed. Frontend lint: zero errors
  and 25 pre-existing warnings. TypeScript/Vite and Storybook built successfully.
  Existing frontend smoke suite: 211 passed, four opt-in tests skipped.
- Actual native persistence: BFF service -> synthetic subprocess transport ->
  pinned Go `SourceMetadataStore.PersistPackageReview` -> isolated PostgreSQL
  database `wb_u10_20261021_d6aa0b912e`. Snapshot 23, exclude one, save 22; reopen
  after catalog mutation kept the original 22. Independent AI refusal, human
  candidate, committed-response-loss replay, stale conflict, scalar distinctions
  and saved-mark filtering passed. Ten append-only correction rows were read back.
  Exact replay correction: `01a15e81-3001-7658-9229-42dc1cd9ebff`.
  Production HTTP authorization, runtime route deployment and migration are not
  proven by the subprocess adapter. The synthetic fixture adds only its required
  catalog columns inside its new database. No Live schema/data was changed.
- Browser: synthetic 23-source specimen at 390px and 1440px; actual keyboard
  selection/save/retry/page/open interactions passed. One AI refusal leaves 68
  valid commands; a lost response reconciles from 67 saved/one unknown to 68 saved.
  No overflow; axe WCAG2 A/AA had zero violations and zero incomplete results at
  both widths. Screenshots are synthetic, not case data.
- Retained failures: initial PostgreSQL proof exposed an ambiguous nullable SQL
  parameter, corrected with an explicit `::text` cast. Initial browser story was
  outside the configured discovery glob, moved to `src/surfaces/`. Initial lint
  errors were corrected. A supplemental existing `test_review_overlays.py` run
  with `--noconftest` reported 30 passed/one failed: its route test lacked the
  shared conftest's authoritative-case override and returned 503. Loading that
  full conftest required unavailable LanceDB dependencies. This is an incomplete
  legacy regression gate, not claimed passing; product policy was not bypassed.

The final source manifest contains raw local/VPS SHA-256 and LF-normalized hashes:
34 files match after line-ending normalization, 22 match byte for byte. The other
12 differ only by checkout CRLF versus archive LF. The successful DB proof
preceded test-harness-only changes for nonblocking subprocess invocation and
per-run private DSN filenames; its product service/repository bytes are unchanged.
No test database, browser profile, old failure or another owner's work was deleted.

## Donor accounting

All 22 dependency copies match the U18 worktree byte for byte. Its MIT notices,
original source snapshots, upstream paths and hashes remain alongside the code.
Origin UI is pinned to `7e7381e23c0f0d0da11b222eb5ec210fbd045a0c`; ReUI to
`067aa0dc7f8bbfec1cd76fc5ad31f842be5f569a`. U10 actually imports
`ReviewBulkMarkChoices` and its Origin accordion/radio composition. Copying the
remaining U18 dependencies does not claim U10 uses every copied component.

- D103 Glide Data Grid: retained application target; no replacement grid or new
  dependency. This bounded source-list editor does not yet integrate the host grid.
- D104 TanStack: existing Query is used for state loading/refetch; existing Router
  and Table choices stay with host integration.
- D112 Sanity: retained form/admin reference, not copied or installed in this
  increment. A bounded compatible editor extraction remains unassessed.
- D113 Directus: retained form/admin reference. Its Vue application cannot be
  transplanted as a React runtime component; no store/runtime replacement added.
  This does not rule out later extraction of compatible non-UI logic.

## Remaining work and ownership

1. Parent/native writer owner must integrate and validate the retained native
   route/schema dependency at `5ccd35c25f36565b9d4694fcc5a8a7054db8f9ad`, preserving
   its other owners' unrelated work. It is absent from this origin/main baseline.
2. U04/U09 must supply authoritative passage/result locator and generation checks.
   This increment explicitly rejects those scopes; it invents no normalized AI IDs.
3. U10 continuation: metadata/note editor UI and source-owner eligibility adapter;
   larger selection strategy if required. Scalar metadata/note API is implemented.
4. U02/U04: host grid, selection save/reopen UX and exact reader navigation.
   U01 retains durable command scheduling; this browser's bounded submission loop
   is not a durable Temporal workflow. U11 identity and U17 transfer remain separate.
5. Parent integration/release lane owns end-to-end authenticated transport,
   deployment and real product acceptance. No merge, push, production migration,
   deployment, source indexing or owner acceptance is claimed here.

Before this handoff update, related Docstore U10 records were queried and the full
current parent addenda `document:6fo15jr5wg1c7ei8tpcg` and
`document:18121xy4p2nq3pr8clgf` read. Their cross-format consolidation correction
is preserved; source marks are not per-message publication or export retirement.
This is an additive scoped handoff, not supersession of the parent's governing record.
