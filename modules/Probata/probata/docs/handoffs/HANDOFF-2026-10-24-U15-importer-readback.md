# U15 Timesketch importer persisted-readback correction

**25 October continuation:** the bounded opt-in donor delivery repair and
generation pagination are now separately committed and source-tested. See
[the current continuation handoff](HANDOFF-2026-10-25-U15-upsert-pagination.md)
for exact pins and limits. The original findings below remain dated history;
live integration and full U15 acceptance are still open.

Byline: Codex / U15, 24 October 2026. Parent integration/release owner:
`01a13a49-2627-7e40-809e-7d71d43177b6` (Audit Probata Workbench UX).

## Delivered and verification boundary

Implemented and committed locally: `ab79b1b1d2be96fc9d8b53a00e1db9cc510f4789`.
Branch: `codex/wb-timesketch-20261024`.
Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-timesketch-20261024`.
Base: `57965da2bd6da460b42f011add7a1bd315f9e530`, independently matched to
`git ls-remote origin refs/heads/main` before creating this isolated worktree.
No existing U15 worktree/chat was found in the initial inventory; the parent
subsequently registered this chat as U15, with U01/U10/U16/U15 allocated.

Twenty focused unittest tests passed in the authorized ovh-files devbox,
Python 3.12.3. Seven LF archive/test-source files match raw staged Git blobs.
Receipts are in `u15-importer-20261024/verification.json`,
`source-manifest-02.json`, `hashes-02.txt` and `test-02.log`.

This is a correctness foundation, not a usable end-to-end timeline release.
PG and OpenSearch boundaries in these tests are synthetic. Three unchanged
donor methods execute with a recording client, not a real OpenSearch server.
No PG schema/role, live Timesketch application, browser, extraction workflow,
canonical data, production dataset/index, provider inference or deployment
was exercised. No push or merge occurred. U15/A38/A39/A40 are incomplete.

## Confirmed defect and correction

The base importer recorded success and hashed its outgoing dictionary before
the final flush. It never called `get_event`. The alternative assumption that
`import_event` itself guaranteed persistence/readback was contradicted by the
pinned donor: it queues writes, may auto-flush, and returns a processed count.
Neither that count nor an outgoing-payload hash proves stored content.

The correction does the following:

1. Prepares all existing generation-member mappings before delivery, retaining
   deterministic document IDs, source system/record/version, temporal precision,
   intervals, uncertainty, entity references and authority state.
2. Includes the actual generation ID in `pca_projection_generation`, previously
   left null by the row-to-member adapter.
3. Enqueues through donor `import_event`, explicitly calls
   `flush_queued_events`, and rejects raised or reported flush failures.
4. Detects new failures in the pinned donor's retained `_error_container`.
   This is necessary because automatic flushes discard their return values and
   can empty the queue before the explicit flush. Supply a dedicated datastore
   instance per delivery batch; do not share its mutable queue across callers.
5. Calls donor `get_event` for every otherwise successful member, requiring
   `found is True`, matching `_id`/`_index` and an object `_source`.
6. Compares canonical JSON payloads exactly. The only omitted field is
   `timesketch_label`, excluded by the donor's read API. Timeline membership,
   when requested, must appear in the stored source. Missing/extra/altered
   fields and boolean/numeric changes fail; NaN/Infinity fail serialization.
   A deepcopy protects intended content from datastore input mutation.
7. Appends `succeeded` only after that comparison. Failures remain retryable;
   a batch flush failure conservatively fails all queued members, even when
   some writes may have landed. PG receipt errors propagate to the caller.

Importer version is `personal-case-timesketch-importer-v2`. The PG member hash
and observed OpenSearch hash have different domains and are retained separately.
They must not be compared for equality. The observed hash comes only from a
validated read envelope, including mismatch observations, never the outgoing
dictionary. The observation excludes labels because the donor API excludes them.
This does not attest annotation labels or other fields the API cannot return.

## Interfaces for U01 integration

The existing schema-facing generation reader is extended compatibly:

```python
fetch_sealed_generation(*, collection_slug="primary", generation_id=None)
    -> (generation_id, raw_member_rows)
project_and_import(*, collection_slug="primary", generation_id=None)
    -> list[ImportOutcome]
verify_event(*, doc_id, intended) -> (observed_hash, optional_mismatch_code)
```

Pass an exact `generation_id` for retries. It must be sealed and belong to the
selected collection; missing/foreign pins fail before delivery. Omitting the
pin preserves the legacy latest-generation behavior and is unsuitable for a
workflow retry that must preserve its original input. `verify_event` is an
independent read-only seam suitable for readback/reconciliation after delivery.
`member_to_opensearch_event` remains the pure mapping; generation building
remains `server.timeline.generation.build_generation`.

`project_and_import` remains a legacy convenience coordinator. It is not newly
registered as one combined Activity. U01 owns shared workflow registration and
reference-only request/result contracts. The next integration must supply
bounded/paged generation delivery and retain separate generation-build,
delivery and readback Activities. The current generation fetch still loads the
whole generation, so it is not claimed as an unbounded-production-safe Activity.
Do not pass event bodies through Temporal history merely to invoke this code.

Receipts remain append-only, including retries. A lost PG commit acknowledgement
may leave an already-committed receipt; the tested retry appends an observation
without claiming exactly-once receipt insertion. Production receipt transaction,
attempt linkage and role/schema behavior remain unverified. The original
`0035_timeline_projection.sql` reference is now in the retired migration tree;
that file must not be reapplied as a new production migration.

## Pinned donor findings requiring the next bounded repair

The retained donor is google/timesketch tag `20260630`, commit
`10dd077c6fe3b5e74fd9e28cd3ac1ef6c7c85849`, Apache-2.0 per the retained
`UPSTREAM.md`, `LICENSE` and copyright notices. This increment reuses
`timesketch/lib/datastores/opensearch.py` methods `import_event`,
`flush_queued_events`, `get_event`; it does not copy a replacement datastore.
Their exact tested donor blob SHA-256 is
`ba4bcd1228b45ca153e9af5f6ecbb9f45663e16369bcd834fc7b9cf3dd7f3a00`.
The analyzer-default-off modification is untouched. Calendar/chart reference
donors in the U15 brief were not adopted or installed by this importer repair.

Two additional actual donor behaviors contradict a claim of complete delivery:

- An `event_id` selects an OpenSearch `update` action with `{doc: event}` and
  no `doc_as_upsert`. A missing deterministic document cannot be created this
  way. The new importer truthfully fails this case; it does not fix first insert.
- With that update shape, donor `timeline_id` is placed beside `doc`, not
  inside it. The new verification requires the intended membership in `_source`
  and cannot certify that malformed envelope as a successful timeline import.

These findings were relayed to the parent before widening work. The current
ownership increment changes only the application importer and focused tests.
The next bounded repair should adapt the retained donor explicitly, with
backward-compatible optional create/upsert semantics and correct timeline
membership, then verify exact bulk requests and a real disposable sink. Do not
silently bypass the donor with another client or change its ordinary update
semantics globally. Preserve prior versions and existing annotations on retry.

## Midpoint conflict workflow dependencies

The complete shared U15 brief and A39/A40 owner approval govern further work.
The importer correction does not satisfy source-account grouping, link/split,
reversible interpretation or source-return UI. No invented selection registry
or evidence-approval route was introduced.

- U01's exact collection-authority map (`c4cde426`, handoff dated 24 October)
  finds no verified actor + registered logical collection/revision -> exact
  retained-result authorization/membership resolver. It also identifies the
  retained I/O identity-profile incompatibility and producer/consumer profile
  mismatch. Those interfaces must be resolved before midpoint composition.
- The closest current candidate sibling remains
  `generation.py::_fetch_candidate_context_members`, which reads included
  `candidate_context` memberships. Its `ec.created_at AS source_available_from`
  is explicitly a STUB. `_display_at_utc` fallback is not source occurrence or
  verified availability. Both remain untouched and must not manufacture dates
  for unknown/relative candidates in the new workflow.
- U12 `retained-window/v2`, implementation `33429900e`, fixture `8f7722de`,
  final handoff `85d05dd7b`, preserves source spans and qualifiers. Its graph
  fixture is an adapter result, not a registered logical collection authority.
  U16 `retained-graph/v2` `bf80cbf71` leaves events unsupported pending a temporal
  mapping. Neither supplies a complete event/account/conflict model by itself.
- U10 native edit/list/reopen `c6a7396a` does not establish typed collection or
  event-account selection. Keep selection/correction persistence with U10 and
  shared execution with U01; parent resolves the registry/writer assignment.

Retain independent accounts, source versions, exact passages, relative phrases,
planned versus happened, unknown precision and AI-retelling dependence. No
similarity-based event merge, inferred date, corroboration vote or new identity
was added. AI remains context; no evidence/custody gate is added.

## Reproduce and next verification scope

Run inside the fork root:

```text
python3 -m unittest personal_case_authority.test_importer -v
```

Verified host path:
`ovh-files / devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857:/home/kasm-user/u15-importer-20261024/run-02`.
It contains the exact LF archive and log. Local `source-01.tar`/`source-02.tar`
and initial manifests remain preserved scratch artifacts and are not committed.
The 20-test log is the passing result. The surrounding shell command returned
1 solely because the final `command -v ruff` found no Ruff executable; no Ruff
validation is claimed. `git diff --check` passed.

Tests cover flush-before-read ordering; raised/reported/automatic flush failure;
missing, unreadable, wrong-identity and altered payloads; mutation isolation;
partial enqueue failure; lost OpenSearch and PG acknowledgements; pinned retry;
unchanged older source versions; uncertainty; missing timeline membership; and
the pinned donor's actual update envelope. Tests are synthetic and fast, with
no service mutation or paid inference.

Read-only `docker ps` on ovh-files found no running Timesketch/OpenSearch service.
That is not an inventory of every host or stopped container. No live disposable
index was selected or created. Before any such check, parent needs the exact
isolated service/index scope and resource cost. Prefer an existing authorized
test instance; do not write a production index or provision replacement
infrastructure from this handoff. App/browser acceptance remains parent-owned.

## Documentation and protected work

Governed `docstore_related_updates(term="Timesketch")` returned HTTP 403 from
the configured hosted adapter. Capability discovery worked, but capability
metadata is not content readback. This handoff is local; no new Docstore stored
body, revision, index or acceptance is claimed. Parent retains centralized
publication ownership. Existing independently confirmed shared documents are
not invalidated by this governance failure.

Preflight used the current shared packet, root/scoped instructions, repository
memory routers, bounded memory-registry/memsearch results, injected CNF/Remember,
and parent chat owner updates. An exhaustive last-week Claude/Codex history
scan was not performed; old memory findings were checked against actual source.
No conflicting historical instruction was used to override the current brief.

Shared dispatch, U01/U10/U12/U16 worktrees, auth/providers/Coolify, private case
material, held Context_Files and evidence tooling were not edited. No files or
worktrees were removed. Preserve this worktree and synthetic test artifacts.
Parent may integrate the correction after review, but a deployable complete
timeline still requires the donor delivery repair and contracts above.
