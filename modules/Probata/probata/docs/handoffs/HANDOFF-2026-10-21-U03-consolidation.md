# U03 native consolidation continuation

Byline: Codex, 2026-10-21. Implemented and synthetically verified. Continues
2e83c9346. Production integration, deployment, indexing and live acceptance remain open.

Reserved new files: `server/analysis/portable_master/native.py`, `compose.py`,
`files.py`, `tests/test_portable_master_consolidation.py`, this handoff and its
`U03-CONSOLIDATION-VERIFICATION-2026-10-21.json` receipt. Existing U03 reader
files may receive focused compatibility fixes. No other unit's files are owned.

Current root owner instructions supersede historical hash-first wording. No
source hash, evidence, admission, PG normalized-generation or LIVE gate is used
by this adapter. Post-write integrity checks are derivative checks only.

Read U01, U04 and U09 handoffs from their current worktrees before implementation.
U04 consumes portable 0.1.0 units and master_id/generation/unit_id/branch_id.
U09 needs an exact source-version/native-locator mapping and must not translate
its index digest into a master generation. U01's current handoff has not yet
supplied an approved G19 AI writer/destination. Local synthetic publication will
therefore remain an explicit adapter test, not a production writer integration.

The old native-parser worktree path is no longer available at this inspection;
its retained commit is readable. Its named head is normalized-receipt work,
not a lossless master decoder. Current vendored ChatGptOfficialParser and
ChatGptShareParser are the bounded reuse sources; use their direct content/
message methods, never parse_file's source-hashing or normalized wrappers.

D011 repository AminaEmenena/data-extractor was inspected through GitHub API at
0049b212c8a3241eafe6f5ab8ed2c11f71b6f600. License metadata is null; root tree has
no license or README (README API 404). No code copied. Gemini adaptation remains
pending; do not assume permission to copy unlicensed Go source.

## Delivered behavior and donor boundary

`native.decode` supports ChatGPT official JSON and share Markdown. JSON retains
every mapping node (including empty/system/disconnected nodes and unknown fields)
and all conversation metadata outside the mapping. Markdown retains all source
characters, including gaps, headers and tails. Existing vendored chatminer methods
provide display parsing; their skipped/stripped content and random display IDs do
not determine retained native values. These are semantic JSON values, not a
replacement for the exact original JSON byte stream; original sources remain retained.
No HTML, Claude or Gemini native master profile is implemented in this increment.

`compose` merges only an established provider/account/conversation identity.
Unknown identities remain source-scoped. Equal values at the same scoped native
node combine their source references; differing values remain separate variants.
Repeated text at different native nodes stays separate. Missing IDs do not invite
fuzzy or positional alignment. Markdown spans remain source-specific even when a
reliable conversation link permits inclusion in the same master.

The full native value lives at `extensions["propria.native"]`. Projected parents
are assigned only for one unambiguous candidate; candidate lists and conflicting
variants remain available. Cyclic native data is retained while cyclic display
edges are omitted. Display order places parents before descendants and retains
encounter order for unrelated components. It is not a discovered timestamp.

Attachments enter through explicit resolver bindings with `source_ref`,
`node_locator`, `name`, `media_type`, optional `role`, and `data` bytes or an
unavailable `reason`. Equal bytes share an object while occurrences retain native
names/media types; same-name different bytes stay distinct. Unavailable attachments
remain visible as issues without hiding available text. Later supplied bytes create
a new generation; old unresolved generations remain intact. Attachment discovery
and independent archive-wide asset inventory are still separate work.

`files.publish` is an isolated local-file adapter. It retains record shards and
asset objects, links unchanged bytes into immutable generations, and publishes the
manifest last. Interrupted writes are retryable; conflicting publication cannot
overwrite an existing generation. Pending hardlinks remain retained for owner
cleanup. This is not the approved G19/B2 writer or a current-generation pointer/CAS
service. Callers must retain the exact returned generation reference.

`files.load_context` returns available `manifest`, `units`, `inventory`, `coverage`
and `readIssues` for U04. Missing/corrupt attachments or record shards report issues
while available context remains readable. Strict pinned `reopen` is a separate
integrity operation. `restore_draft` needs complete composition records before
preparing another generation; that restriction is not context admission.

Incremental replay yields no change and reuses existing objects. Richer imports
increment the generation, retain old generations and return `changed_unit_ids` for
downstream invalidation. The same source-version ID cannot silently change its
receipt, component values or component membership. A changed export requires a new
caller-supplied source-version identity. No projection or index is updated here.

## Exact reader/search mapping contract

The published manifest's `extensions["propria.locators"]` contains rows with:

```json
{
  "contract": "ai-master-locator/v1",
  "source_version_id": "exact caller source.id",
  "native_locator": "exact native component locator",
  "master_id": "derived master identity",
  "generation": 1,
  "unit_id": "derived native-value variant identity",
  "branch_id": "derived path-head identity or null",
  "native_node_id": "native node key or null",
  "conversation_id": "native conversation identity or null",
  "native_value_pointer": "/extensions/propria.native",
  "precision": "native_component"
}
```

JSON node locators use escaped JSON-pointer tokens, optionally prefixed by the
conversation array index. `/@metadata` denotes the explicit metadata projection
(the conversation object minus `mapping`), not a literal original JSON property.
Markdown `chars:start:end` uses half-open Unicode code-point offsets, not JavaScript
UTF-16 offsets. Mapping precision is the native component, not a claimed exact
phrase offset. A derived `branch_id` identifies the path ending at a native node;
it is not a provider-issued branch ID. U04 can traverse projected ancestors and
must retain variant/conflict visibility.

U09 must retain source-version plus native locator when building new projections
to use this mapping. Its existing indexed turn ranges and conversation/index
digests alone cannot establish an exact master generation or unit. Do not guess a
mapping from those fields. No search migration or UI acceptance is claimed.

## Verification and limits

Final isolated OVH devbox run: **46 tests passed in 3.134 seconds**, exit 0,
Python 3.12.3 and jsonschema 4.26.0. This combines the previous 25 pinned-reader
tests and 21 consolidation tests. All 36 transferred source/test/donor files
matched the final source hash manifest. Ruff passed for the portable-master
package and new test suite before that final run. See the adjacent JSON receipt.

Tests cover independent original JSON inventory, exact Markdown reconstruction,
complementary exports, conflicts, repeated text, account isolation, parent ordering,
native cycles, shared asset hardlinks, same-name different bytes, unavailable and
later recovered assets, corrupt asset context visibility, traversal rejection,
cold-restored incremental replay, immutable source-version checks, producer
omissions, exact mapping persistence and interrupted publication retry. Prior
reader tests include a fresh process with no source exports or database available.

These are synthetic component/integration tests, not real-source acceptance or a
browser journey. Independent `verify_export` checks one supplied export or selected
conversation. It does not prove complete ZIP membership, all conversations,
annotations or external assets. Authenticated inventory authority and whole-package
closure remain open; quarantine stays blocked.

Final retained server artifacts:
`100.91.190.107`, container `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`,
`/home/kasm-user/wb-u03-consolidation-20261021/final-receipt.json` and
`final-tests.log`. Local copies and synthetic fixtures remain under
`.local/u03-vps-20261021/` in this worktree. No case corpus was transferred.
An earlier passing 44-test run had a shell-wrapper exit failure caused by quoting;
the final Python runner corrected the wrapper and returned exit 0. Both are retained.

## Remaining integration ownership

- U01: approve the retained G19 AI destination/writer contract, materialize exact
  source references and register bounded Go/Temporal Activities. Bodies and asset
  bytes stay worker-local; Activity boundaries carry retained references.
- U03: extend donor-backed native profiles, attachment discovery and independent
  complete-container inventory without weakening original/package preservation.
- U04: connect its reader to a production loader, preserve issue/conflict states,
  and demonstrate pinned navigation in the live user journey.
- U09: retain native locators in context projections and resolve actual matches
  to the exact saved master/generation/unit; no ordinal-based inferred mapping.

Chonkie topic splitting remains with its existing owner. No new UI framework,
PostgreSQL AI-body route, evidence workflow, source-hashing gate, production write,
deployment, push/merge or live-case mutation occurred in this increment.
