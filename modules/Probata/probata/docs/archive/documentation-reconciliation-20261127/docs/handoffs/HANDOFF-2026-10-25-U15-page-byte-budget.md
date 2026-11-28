# U15 page-delivery byte preflight and existing generation ordering

Byline: Codex / U15, 25 October 2026. Parent integration/release owner:
`01a13a49-2627-7e40-809e-7d71d43177b6` (Audit Probata Workbench UX).
Module chat: `01a16f18-656e-7891-ba50-c8c682f69db3`.

## Implemented and verified scope

Source commit `23a2b5bfecfd8b99d4566eb7c678b8712ec360b8` adds a serialized
payload byte preflight to the existing pinned page-delivery coordinator. It is
local to branch `codex/wb-timesketch-20261024`, worktree
`E:/AI_Workspace/Projects/Propria/_worktrees/wb-timesketch-20261024`.
The previous upsert and pagination handoff remains applicable except that its
row-only delivery bound is now supplemented by this byte ceiling.

42 focused tests passed on the existing authorized ovh-files devbox. All seven
packaged source/license files match their raw committed Git blobs, the archive
manifest and the files actually exercised on the VPS. Implemented and
source-tested; this does not establish live PostgreSQL/OpenSearch delivery,
Timesketch UI integration, deployment, indexing or owner acceptance.

## Delivery contract

`personal_case_authority/importer.py::project_and_import_page` accepts
`max_payload_bytes`, default `4 * 1024 * 1024` (4,194,304). A caller may choose
a smaller strict positive integer; booleans, non-integers, zero, negative values
and values above 4 MiB fail before the generation read.

The coordinator prepares all events, including the generation pin, before
calling `check_page_payload_budget`. The check measures the compact JSON array
of all prepared stored-event dictionaries with `ensure_ascii=False`, sorted
keys, compact separators and `allow_nan=False`, encoded as UTF-8. It includes
array punctuation, escaped strings, multibyte Unicode, labels and the optional
`__ts_timeline_id` inserted by the donor. The existing
`server/analysis/ai_context.py::_write` (lines 128-138 at the source commit) uses
the same serialization and UTF-8 accounting convention; no cross-deployable
helper dependency was introduced.

An exact-boundary page is allowed. Overflow raises `ValueError` before the
first datastore queue, automatic/explicit flush or receipt write. No member is
truncated or skipped and no advanced cursor is returned. The caller retains
the original generation, collection, cursor, row limit and explicit byte
ceiling for retries. There is no automatic page resizing or retry-budget
mutation. Invalid JSON also fails before delivery. An empty serialized array
occupies two bytes; an explicit one-byte ceiling rejects it.

This is a delivery preflight for already retained context projections, not a
context admission gate. It does not constrain source retention, fetch memory
allocation or the donor's HTTP wire request size: the bulk update envelope may
duplicate content in `doc` and `upsert` and adds protocol metadata. The legacy
full-generation `project_and_import` keeps its existing behavior. Existing
document identity, source support, uncertainty, independent alternatives,
labels, generation pins and receipt rules are unchanged.

## Focused verification and receipts

Executed `python3 -m unittest personal_case_authority.test_importer -v` in
`/home/kasm-user/u15-importer-20261024/run-05` inside
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857` on ovh-files
(`100.91.190.107`): **42 tests passed**, including eight new tests for:

- Multibyte UTF-8, JSON escapes and array punctuation.
- Invalid ceilings rejected before any source query.
- One oversized metadata member rejecting the whole page without writes.
- Aggregate overflow when each member individually fits.
- Exact caller boundary including timeline membership and generation fields.
- Exactly 4 MiB succeeding, one more byte rejecting, legacy delivery preserved.
- Same generation/cursor/row limit/explicit ceiling retried without advance.
- Invalid JSON and empty-array boundaries before delivery.

Existing tests also cover actual pinned donor method execution with a recording
bulk client, labels, deterministic create/update, partial/lost acknowledgements,
readback mismatch, receipts, pagination and pinned retries. These use synthetic
PG/OpenSearch boundaries, not a live datastore or substituted production UI.

Evidence in `u15-importer-20261024/`: `source-manifest-05.json`, `hashes-05.txt`,
`test-05.log`, `verification-05.json`. The last records exact source commit,
all seven matching hashes and the test-log hash. `source-05.tar` stays local
alongside earlier untracked archives; nothing was deleted.

## Existing generation ordering: read-only map for parent/U01

All references below are pinned to source commit
`23a2b5bfecfd8b99d4566eb7c678b8712ec360b8`. Their raw Git SHA-256 values are
recorded separately under `read_only_source_map` in `verification-05.json`.
These are source observations, not confirmation of the deployed schema.

| Existing source | Finding |
| --- | --- |
| `sql/_stale/migrations-retired-20260907/0035_timeline_projection.sql:199-224` | `sequence bigint GENERATED ALWAYS AS IDENTITY`; comments call it a monotonically comparable outbox-style cursor. The schema is explicitly retired history. It also contains `since_generation_id` and `superseded_by`. |
| `server/timeline/generation.py:265-312` | Idempotency lookup returns existing ID/sequence; latest sealed generation is selected per collection by `sequence DESC`; a new generation stores predecessor `since_generation_id` and returns database ID/sequence. |
| `server/timeline/generation.py:366-379` | A predecessor is marked `superseded` with `superseded_by` pointing at the new generation. |
| `server/timeline/receipts.py:20-23,133-144` | Expected-manifest rows already expose generation `sequence`. |
| `personal_case_authority/importer.py::fetch_generation_page` | A pinned page requires a sealed generation belonging to the requested collection. |

If a generation is superseded before the next page read, that read fails; it
does not silently switch generations. However, a page fetched before
supersession can still race a later sink write. The current deterministic sink
upsert has no generation-order fence. The pagination fake tests model another
generation becoming available, not the live supersession lifecycle. They do
not prove stale-page rejection under real concurrent writers. Parent/U01 must
validate authoritative schema/order semantics before choosing that integration
contract. No new epoch, CAS token, document ID scheme, registry or Activity was
introduced here.

## Remaining ownership and publication

Parent remains sole integration/release owner; U01 owns collection registry,
Activity/workflow scheduling and authoritative generation coordination. U10
owns selection/correction integration. The isolated live OpenSearch/PG target
and full midpoint integration remain parent-owned outstanding work.

Governed Docstore `docstore_related_updates(term="Timesketch")` again returned
HTTP 403 on 25 October 2026. No direct database bypass was used. This local
source-traced handoff is prepared for the parent's centralized publication;
Docstore write/readback/indexing and downstream memory publication are not
claimed complete by this module. No service provision, live index, DDL,
deployment, inference, browser, cleanup or host lifecycle action was performed.
