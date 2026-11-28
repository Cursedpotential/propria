# U15 deterministic delivery and bounded generation paging

Continuation: [page byte preflight and existing ordering map](HANDOFF-2026-10-25-U15-page-byte-budget.md)
records source commit `23a2b5bfecfd8b99d4566eb7c678b8712ec360b8`, 42 passing
focused tests and the added 4 MiB delivery ceiling. Row-only observations below
describe the earlier pagination increment; its other integration limits remain.

Byline: Codex / U15, 25 October 2026. Parent integration/release owner:
`01a13a49-2627-7e40-809e-7d71d43177b6` (Audit Probata Workbench UX).

## Current source and status

Resumed the same `codex/wb-timesketch-20261024` branch and worktree:
`E:/AI_Workspace/Projects/Propria/_worktrees/wb-timesketch-20261024`.
The interrupted turn's dirty importer/test files were the expected pagination
work. They were retained and completed, not replaced or recreated.

| Increment | Exact source commit | Focused verification |
| --- | --- | --- |
| Persisted-readback truthfulness | `ab79b1b1d2be96fc9d8b53a00e1db9cc510f4789` | 20 synthetic tests; prior receipt preserved |
| Optional deterministic donor upsert | `bfb798070d85362dd8fbc2cfe32cccf68dc65b96` | 27 tests; source-03 hashes rechecked against this commit after resume |
| Bounded pinned-generation paging | `a55c9a9a2b451737a3c964c15e52c35873a10602` | 34 tests; source-04 hashes checked against raw Git blobs |

Each source-03/source-04 bundle has seven files whose LF archive bytes, VPS test
bytes and exact raw Git blob SHA-256 values match. The records are
`u15-importer-20261024/verification-03.json` and `verification-04.json`, with
`source-manifest-03.json`, `source-manifest-04.json`, `hashes-03.txt`,
`hashes-04.txt`, `test-03.log`, and `test-04.log`.

This handoff supersedes the **unrepaired deterministic first-create and misplaced
timeline membership** findings in `HANDOFF-2026-10-24-U15-importer-readback.md`
for the new opt-in path only. It also supplies a bounded alternative to that
handoff's full-generation fetch limitation. The old handoff remains dated
history. Default upstream callers retain their original request behavior.

Implemented and source-tested; not pushed, merged, deployed, indexed or
owner-accepted. No live PostgreSQL/OpenSearch/application/browser proof is
claimed. U15 and A38/A39/A40 remain incomplete.

## Donor delivery contract

Owned path:
`modules/Probata/probata/modules/forks/timesketch/timesketch/lib/datastores/opensearch.py`.

```python
OpenSearchDataStore.import_event(
    index_name, event=None, event_id=None, flush_interval=None, timeline_id=None,
    *, create_if_missing=False,
) -> int
```

Default behavior is unchanged. The opt-in path requires a nonempty string
deterministic ID and nonempty non-script event. A supplied timeline ID must be
a positive integer. Invalid opt-in inputs fail before queue mutation.

It reuses the existing donor bulk API, creating this shape:

```json
{"update": {"_index": "configured-index", "_id": "existing-deterministic-id"}}
{"doc": {"message": "projection", "__ts_timeline_id": 12}, "upsert": {"message": "projection", "__ts_timeline_id": 12, "timesketch_label": []}}
```

`doc` merges projection fields into an existing document; `upsert` creates a
missing document under the same deterministic ID. Timeline membership is inside
both stored payloads, never alongside `doc`. Labels are present in `upsert` only
and omitted from `doc`, so a retry or successor projection does not clear existing
Timesketch annotations. The opt-in uses a deepcopy and does not mutate the caller's
input. The personal-case importer explicitly passes `create_if_missing=True`.

The processed count remains only a count. Existing explicit flush, automatic
flush-error detection, actual `get_event`, exact ID/index/source comparison and
append-only receipt behavior remain in force. PG intent and OS observation
hashes retain distinct domains. Failed or unreadable outcomes never become a
success merely because an event was enqueued.

Source basis: retained google/timesketch tag `20260630`, commit
`10dd077c6fe3b5e74fd9e28cd3ac1ef6c7c85849`, Apache-2.0; retained dependency
`opensearch-py==2.8.0`. Official semantics checked during implementation:

- [OpenSearch Update Document API](https://docs.opensearch.org/latest/api-reference/document-apis/update-document/),
  request fields `doc`, `upsert`, `doc_as_upsert` and default missing-document behavior.
- [Official Python client bulk guide](https://github.com/opensearch-project/opensearch-py/blob/main/guides/bulk.md),
  alternating action/document bodies and partial-error response handling.

`UPSTREAM.md` records the bounded fork modification for future re-pins. No
replacement datastore, additional framework or analyzer enablement was added.
Other UI/calendar donors were not adopted by this task.

## Bounded page and retry contract for U01

Owned path:
`modules/Probata/probata/modules/forks/timesketch/personal_case_authority/importer.py`.

```python
fetch_generation_page(
    *, generation_id: str, collection_slug="primary", after=None, limit=100,
) -> GenerationPage(generation_id, rows, next_after)

project_and_import_page(
    *, generation_id: str, collection_slug="primary", after=None, limit=100,
) -> ImportPageOutcome(generation_id, outcomes, succeeded, next_after, retry_after)
```

The reader verifies the exact generation is sealed and belongs to the existing
timeline collection. It validates an optional cursor as a member of that same
generation. SQL uses `stable_member_id > after`, `ORDER BY stable_member_id`,
and `LIMIT limit + 1` for one lookahead row. The returned page is at most 500
members, with a default of 100. Empty/foreign generation pins, unknown cursors,
boolean/non-integer limits and limits outside 1..500 fail before delivery.
Paging never resolves or switches to the latest generation.

The convenience page coordinator invokes the same corrected importer. On full
page success, it returns `succeeded=True` and the next source cursor, or None
at exhaustion. On any member failure, `succeeded=False`, `next_after=None`,
and `retry_after` is the original input cursor. **Check succeeded before treating
None as exhaustion.** A first-page failure has both cursors None and is still a
failure. A receipt exception propagates without any advanced result; callers
retain the input cursor and generation. Retrying repeats that pinned page.

`fetch_generation_page` is read-only. `verify_event(doc_id=..., intended=...)`
remains independently read-only. `project_and_import_page` is a convenience
coordinator, not a newly registered combined Activity. U01 owns separate
generation-build, delivery, readback/reconciliation and workflow registration.
Rows and event bodies stay inside server execution, not workflow history or
new PostgreSQL message/body records. The page contract bounds row count; it
does not claim a separate total-byte ceiling for arbitrary metadata values.

The legacy `fetch_sealed_generation`/`project_and_import` calls remain for
compatibility and still load a whole generation. New Activity integration must
use the page contract rather than treating the legacy method as bounded.
This reader is not an actor-authorized logical-collection/result resolver.
No U01 registry, U10 selection schema or midpoint IDs were fabricated.

## History, alternatives and uncertainty boundaries

Deterministic IDs come from the existing generation members. No ID or date is
minted by this repair. Distinct members/accounts stay separate documents.
Successor updates preserve existing labels and do not modify older immutable
PG generation rows or receipts. OpenSearch is the current serving projection;
this upsert does **not** archive prior payloads inside the same OpenSearch ID.

The tests verify prior PG generation fixtures remain unchanged and another
account's serving document remains unchanged during successor updates. That
does not establish deployed schema immutability. Actual DB role/schema and
canonical generation retention require the parent's isolated integration proof.

There is also no new cross-generation ordering/CAS fence in this helper. A caller
that deliberately delivers an old generation after a newer one can replace the
same serving document with its old projection. U01's durable integration must
serialize/reconcile generation delivery and reject stale work before concurrent
production use. The generation pin prevents accidental input switching; it does
not alone establish destination freshness. This is an explicit integration
limit, not a claim that all retry/concurrency conditions are solved.

Unknown dates, intervals, relative phrases and disputed account details remain
unchanged. Existing generation.py's `ec.created_at` availability STUB and display
anchor fallback are not event occurrence or verified knowledge times. No new
temporal/account mapping, similarity-based event merge, corroboration vote,
evidence promotion or context admission gate was introduced.

## Exact verification and remaining release gates

Focused command from the fork root:

```text
python3 -m unittest personal_case_authority.test_importer -v
```

Host: ovh-files, devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, Python 3.12.3.
Paths: `/home/kasm-user/u15-importer-20261024/run-03` and `run-04`.
Run-03: 27 passed. Run-04: 34 passed. `git diff --cached --check` passed.
No whole suite was run. Ruff was previously absent and is not claimed checked.

The tests execute actual donor method ASTs from the archived source against a
recording bulk/get client. The client models documented update/upsert merging;
it is not a real OpenSearch service. PG is a synthetic cursor/receipt boundary.
Tests prove the code-generated payload and behavior under that boundary, not
live database SQL, installed Python-client transport, index mappings or browser UI.

Coverage includes default legacy index/update/script preservation; deterministic
first creation; replay/update without duplicate IDs; correct membership; labels;
separate accounts and canonical-history fixtures; lost write acknowledgement
followed by actual donor get/readback; unavailable read; partial bulk failure;
stable page coverage; newer-generation arrival during a pinned walk; failed-page
retry; empty/exact page boundaries; invalid bounds/cursors; and receipt failure.

The parent has not supplied an exact authorized isolated OpenSearch/Timesketch
target. The earlier ovh-files running-container inventory was only one host's
snapshot, not proof that no managed target exists elsewhere. No new service,
production index, disposable index, DDL or browser session was started here.
Real sink verification, shared Activity integration, deployed SHA/browser/source
return, logical collection authority, temporal/account conflict review and owner
acceptance remain open under the parent/U01/U10 ownership split.

Governed `docstore_related_updates(term="Timesketch")` was retried on 25 October
and again returned HTTP 403. No direct database bypass was used. This handoff
and its receipts are local; the parent retains centralized source publication.
New Docstore storage/index/readback is unconfirmed. Earlier verified documents
remain separate from this new governance failure.

No push, merge, deployment, case data write, inference call, cleanup, permanent
deletion, host lifecycle action or change to held Context_Files occurred.
Shared dispatch files and peer worktrees remain untouched. Source-01 through
source-04 archives and earlier receipts remain preserved; archives are scratch
artifacts and not published source. This handoff leaves exact next gates for
parent review rather than marking U15 complete.
