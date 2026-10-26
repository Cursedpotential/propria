# U16 retained graph projection and inspection checkpoint

Byline: Codex, U16 worker, 24 October 2026. Parent `01a13a49-2627-7e40-809e-7d71d43177b6` remains the sole integration/release owner.

## Status and ownership

Implemented and tested: a bounded retained-result Neo4j adapter and an accessible
candidate inspector. Actual persistence/readback passed in the explicitly authorized
isolated database. The inspector passed real VPS browser checks with a synthetic
host callback. These are separate checks, not a connected deployed application.

U16 is **not module-complete**. Production mapping, registered collection/result
authorization, Go/Temporal registration, HTTP mounting, actual typed original-reader
binding, saved selections and reversible working interpretations remain dependencies.
No merge, push, deployment, paid inference, real case processing, PostgreSQL write,
Surreal write, existing graph-database write or permanent deletion occurred.

Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-neo4j-explorer-20261024`.
Branch: `codex/wb-neo4j-explorer-20261024`. Base independently matched live remote
`origin/main` at `57965da2bd6da460b42f011add7a1bd315f9e530` before worktree creation.
The existing worktree inventory contained no U16 checkout; no other checkout was changed.

Reserved and changed only:

- `server/analysis/retained_graph.py`.
- `tests/test_retained_graph.py`, `tests/probe_retained_graph_live.py` and two exact U12 synthetic fixtures under `tests/fixtures/`.
- `modules/workbench/web/src/components/entities/retained-graph-inspector.tsx`.
- `modules/workbench/web/smoke/retained-graph-harness.tsx` and `retained-graph.browser.test.mjs`.
- This task handoff and `u16-receipts-20261024/`.

All paths above are relative to `modules/Probata/probata/` in this worktree. Shared
Go flow/registry, U01/U04/U09/U10 source, parent release branch and shared dispatch
documents were not edited. Scratch archives remain in `.u16-verification/` and are
not staged. No additional agents or build chats were spawned.

## Confirmed source contracts

Read the current parent packet, 24 October corrections, early graph brief, graph/
hindsight and conflict contracts, plus U12's complete retained-statements handoff.
The actual U12 result has three entity candidates, two statements and three
relationships. Its literal endpoints are unresolved source mentions, not entity IDs.
Its predicate catalog is source-defined vocabulary, not deployable graph DDL.

The fixture copies are exact bytes from U12 commit
`8f7722de386bfe0ae8c936edb690850823472894`:

- Result SHA-256: `4da86e437d11f052cbb7ff45ad9474a41c2d3533957e254f0f4873d3c5772141`.
- Source SHA-256: `9449dc17533caf4d4937518b81d66ac7a7f880cee8812e79cdcd7cb102b9cf68`.

`retained_extraction.py` is the reference-only immutable transport sibling;
`semantica_wiring.py` is the older approval-gated PG sibling and is not reused as
a context gate. Its `evidence` default is not a Kimi-to-lane mapping. No concrete
application SAT projector/mapping was established by this inspection.

## Implemented behavior

`prepare()` checks exact bounded result bytes and requires explicit scope,
collection, result reference/version/digest and generation. Mapping is a separate
explicit `LaneMapping` carrying database, lane, extractor/version and mapping
revision. Missing mapping produces visible `unmapped` outcomes for all supported
candidates, without guessing a lane. Events remain `unsupported` pending the
temporal adapter; malformed/unsupported candidates remain accounted for.

Candidate keys include the entire immutable pin, mapping and result JSON locator.
An array position alone is never an identity. Corrections/new generations and
separate lanes retain different keys, while exact retry reuses the same keys.
Original candidate objects, source spans, native locator objects, relative phrases,
qualifiers, unknown times, coverage and vocabulary survive unchanged.

`RetainedGraph` uses the **actual vendored Semantica `Neo4jDriver`** and its managed
transaction wrappers. Generic CREATE helpers are not used. A pre-provisioned unique
`ContextProjection.id` constraint is required before writing. The adapter performs
no DDL. One bounded transaction MERGEs the immutable projection, candidate records
and reified literal endpoints. `HAS_CANDIDATE` and `HAS_LITERAL_ENDPOINT` are adapter
structure, not newly asserted domain predicates. No `Person` resolution or bare
`parent_of` fact is inferred. The candidate's approved predicate stays on its
reified payload with its qualifiers and support.

Retry reads the existing projection first. Conflicting immutable payloads fail
without overwrite. Lost commit acknowledgment triggers independent readback; if
readback also fails, the receipt says `unknown`, with no blind second write.
Verification compares exact projection, candidate IDs/locators/families/status,
candidate payloads and endpoint identities/roles/payloads/resolution.

`page()` supplies bounded keyset paging (1–100 rows), family filtering, total/
loaded/remaining counts and retained attribution/pins. It rejects a wrong scope,
collection, lane or result version, and compares returned rows/counts against the
immutable projection. `inspect()` returns one exact candidate plus only its two
literal endpoints where applicable. It never selects or materializes that set.
These are in-process read adapters, not mounted HTTP routes or an authorization
service. The host must first authorize the actor and registered collection/result.

The inspector reuses Workbench React and existing Badge/Button primitives and the
entity-card presentation pattern. It shows separate accounts, quotes, unresolved
qualifiers, exact source occurrences and truthful bounded counts. It forwards the
complete row and source support to the reader host; it does not fabricate a URL,
workflow ID, master pin or durable selection. Source opening is visibly unavailable
when that host callback is absent. No new navigation destination was advertised.

## Actual VPS verification

Host: ovh-files `100.91.190.107`; existing devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`;
test directory `/home/kasm-user/wb-u16-graph-20261024`.
Existing DozerDB container:
`neo4j-ksbq02zynhdt63b8b9ba5cpv-084829005597`, image `graphstack/dozerdb:5.26.27.0`.

Initial SHOW DATABASES returned `evidence`, `memory`, `neo4j`, `sat-temporal`,
`system`. The parent explicitly clarified isolated-test provisioning authority.
DozerDB rejected the WAIT syntax, then rejected underscores in the assigned name.
Parent explicitly approved database `wb-graph-early-20261024`, preserving logical
scope `wb_graph_early_20261024`. Supported `CREATE DATABASE` succeeded; subsequent
SHOW DATABASES reported it online. `CALL db.info()` independently returned the
exact database before the test-only uniqueness constraint or candidate writes.
No existing DB, role, credential, mapping or service configuration changed.

The test runtime uses a directory-local `neo4j==5.26.0` installation under `pydeps/`;
the existing runtime was not globally modified. The real vendored wrapper imported
and executed successfully. [DozerDB's documented simple CREATE syntax](https://dozerdb.org/)
resolved the administration syntax difference; it is not a reason to alter production.

Passed:

- **13 focused Python tests**, including exact fixture bytes, full candidate accounting,
  preserved negation/modality/relative time/repeated support, independent pins,
  unsupported/unmapped cases, bounds, immutable conflict and unknown-outcome behavior.
- **Actual Neo4j writes and independent reads** of eight candidates plus six literal
  endpoints; four concurrent retries; bounded paging and exact one-assertion inspection.
- **20 Unicode source spans reopened** against exact U12 fixture source bodies after
  graph readback. This is fixture source projection reopening, not a U03 native-reader probe.
- Real commit followed by a simulated lost acknowledgment reconciled successfully.
  Stale pins and conflicting payloads were rejected. Earlier generation remained intact.
  Synthetic lane IDs stayed distinct; an unrelated synthetic collection stayed out.
- Task-scope counts before and after in `evidence`, `memory`, `neo4j` and `sat-temporal`
  were all zero. Warning logs about the absent test label/property in those databases
  are retained. No test node was written outside the isolated database.
- Workbench production build; lint **0 errors / 25 existing warnings**; Storybook build.
- Actual component browser checks at **390px and 1440px**, keyboard expansion/open,
  exact callback source/version/codepoint pins, paging between separate accounts and
  unavailable-source state. Screenshots were inspected. This harness uses synthetic
  callback support and is not the production typed reader or a DB-backed browser journey.
- **15 tested source/dependency files matched by SHA-256** against this worktree.

Broader browser-free smoke: **293 passed, 1 failed, 9 skipped**. The unchanged
`smoke/decoded-reader.contract.test.mjs:29` fails because its VM stub cannot resolve
`@/components/packages/ai-context-package-workspace`. It is outside U16 ownership;
the file is unchanged from base. This is not recorded as an all-green suite.
Nine skips include the opt-in browser tests; U16's own browser test separately passed.

Initial browser failures are preserved: a browser profile under Vite's watched
root caused reloads; the harness then needed custom-app routing, navigation readiness,
browser focus and Enter character input. The final test uses a profile outside the
watched root and real CDP keyboard input. No Windows browser ran.

Receipts: `u16-receipts-20261024/` contains final unit/live logs, original live log,
all browser attempts, build/lint/smoke/Storybook logs, two screenshots and source
manifest. Synthetic databases, rows, browser profiles and scratch artifacts remain
preserved; no cleanup/drop/delete was performed.

## Precise integration dependencies

1. **U01 / parent**: authorize a registered logical collection and open the exact
   retained result inside a bounded Activity. Supply `ResultPin` from authoritative
   metadata, not browser claims; verify digest/bytes at that derived-result boundary.
   Supply the verified explicit `LaneMapping`, configured connection and existing
   source/reader references. Invoke prepare/project with bodies only in worker memory.
   Persist only the returned reference/count receipt through the existing workflow
   contract; do not put result bodies in Temporal history or PG. Shared registration,
   starter composition and production constraint migration remain U01/parent owned.
   A `None` mapping is a reportable unmapped result, not permission to choose `evidence`.
2. **Parent HTTP host**: mount existing authenticated read routing around page/inspect;
   resolve actor-owned selection to the server-side pin/mapping before reads. Do not
   expose arbitrary database, scope or Cypher input. Pass exact returned metadata and
   source support into the inspector. No route/auth bypass was supplied here.
3. **U04 / U09**: bind `onOpenSource(row, support)` to the actual typed original reader.
   Support includes original source-version/native locators, retained master/generation,
   unit, content pointer and Unicode-codepoint span. Do not substitute source-projection
   spans for native byte offsets or manufacture workflow IDs. Missing bindings remain visible.
4. **U10**: extend existing saved-selection subjects to exact projection/lane/generation,
   immutable result/candidate locator/ID and source pins. A source-only SourcePin cannot
   represent one assertion. The inspector intentionally supplies no pretend persisted checkbox.
5. **U15**: provide the existing writer contract for unresolved alternatives, link/split,
   corrections and reversible working interpretations, with revision/readback and stale
   projection handling. No competing adjudication store was created.
6. **U17**: use exact inspect output and its disclosed literal endpoint/source closure.
   No Surreal transfer exists here; synthetic sentinel absence is only a Neo4j read-scope
   test, not Surreal acceptance. Do not widen one assertion to a conversation or neighbors.

The parent received these dependencies and the actual persistence checkpoint directly.
The production Kimi/Semantica/SAT mapping remains unverified. Mixed human/AI source
integration, original-source full journey, real corrected-source successor invalidation,
saved working interpretation, selection persistence and as-lived filtering are unproven.
No A39/A40 completion or production acceptance is claimed.

## Donor and provenance disposition

Adopted existing vendored Semantica Neo4j session/transaction code and Workbench UI
primitives. The source module header and package metadata declare MIT. The vendored
package exposes `0.2.7` in `__init__.py` but `0.3.0-alpha` in pyproject; exact source
hashes are the pin, not an inferred upstream release. No standalone LICENSE file was
found in that vendored subtree, and this task does not certify upstream import/licensing
closure. The parent must preserve existing notices and resolve any publication requirement.

Reference-only D002 RAGHub, D003 code-graph-rag and D005 Kuzu were not installed or
copied. D026–D029, D034, D036–D037 and D041–D043/D049–D051 chart candidates were not
adopted: this bounded increment needs accessible exact-account inspection, which
the existing list primitives provide. No renderer gap justified adding another library.
This disposition does not remove them from the wider U16 donor register.

Governance preflight: local memory/current packet and shared memsearch were consulted;
the current Docstore related-update query returned HTTP 403. This handoff is local,
not confirmed stored/indexed in Docstore. Parent central publication remains pending.
The workspace's old named Karpathy/graph-thinking/systems-thinking/Socratic skill paths
were not found in bounded installed-skill searches; no substitute policy was invented.
Hyperfocus formatting guidance was loaded. Broad historical provider coverage was not
re-certified; current parent packet and exact code/runtime checks governed this increment.

Release only through the parent after the host bindings are implemented and verified.
Rollback disables the newly composed adapter/inspector invocation while retaining
all immutable results and existing generations; no deletion is necessary.
