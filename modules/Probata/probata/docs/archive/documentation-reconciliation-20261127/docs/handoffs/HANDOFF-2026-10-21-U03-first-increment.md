# U03 first increment: portable AI master verification

Byline: Codex, 2026-10-21. First bounded component implemented and tested locally;
U03 as a whole remains incomplete. No integration, deployment or acceptance claim.

## Reserved files before edits

Only this worktree owns the following new paths:

- `server/analysis/portable_master/__init__.py`
- `server/analysis/portable_master/schema.json`
- `server/analysis/portable_master/validation.py`
- `server/analysis/portable_master/reopen.py`
- `tests/test_portable_master_reopen.py`
- This handoff and `U03-VERIFICATION-2026-10-21.json` beside it.

Base: verified local and remote origin/main `7d9727a46b3ece1f3dbee31991f3942f636eb042`.
Branch: `codex/wb-ai-master-20261020`. No shared-checkout edits.

## Reconciliation

Read current COMMON-BRIEF, U03, HANDOFF-CURRENT, MODULE-FIRST-DELIVERY and
portable schema guide in the shared checkout. Those documents are absent from
origin/main; runtime schema bytes will be copied with their digest recorded.

Retained AI ingest at `278a93dfad52ab2418390c27abf84c0022aa9113` has no tracked
changes and requires normalized-generation PG metadata plus LIVE admission in
`server/analysis/ai_content.py`. That conflicts with the current raw-master route.
Do not wire the new reader through that prerequisite or copy its orchestration.
Native parser worktree is `94af3729fa2eedb8a38d56f6aa0e67391f532d2a`, with a
pre-existing tracked deletion of profferworker/worker.go. Native journals is
`7aa8bcb6e8ba93e87c15bf3540862562f3fe4a29`, with no tracked changes. All retained
worktrees remain untouched. Untracked-file completeness is not claimed.

Existing G19 reference: `modules/engine/extraction/libraryvalidation/artifacts.go`
provides exact-version B2 write/read with SHA256 and byte length. Its validation
prefix is not an AI destination. This increment implements the portable local
closure reader and independent contribution comparison; U01 must reconcile the
production retained-object adapter and receipt authority before integration.

Docstore related-updates: direct native call returned HTTP 409 authorization
routing error. Existing Propria connector succeeded read-only and showed the
portable handoff superseded by five-chat-batch/module-first handoff on October 21.
No hosted documentation write performed. Memsearch corroborated the October 19
portable-file decision. Full last-week Codex/Claude history and CNF not reread;
current scoped owner brief controls this bounded increment. The named legacy
karpathy skill was not found in the installed skills searched.

## Intended proof and limits

Cold-reopen complete portable records/assets without export or database access;
compare externally supplied independent component observations against actual
retained values; reject missing/tampered members, stale pins and false coverage.
Return a blocked quarantine plan until source inventories and dependency checks
are established by their owners. Never move, delete or authorize quarantine.

Native decoder/consolidation writers, shared B2 asset publication, incremental
generation composition, Gemini donor adaptation, Go/Temporal wiring, UI opening,
search/projection rebuild and live acceptance remain subsequent work.

## Delivered behavior and proof

`reopen(root, expected_manifest_digest)` reopens an exact portable AI generation.
It validates the existing v0.1.0 schema, all record shard digests/counts, actual
attachment bytes, reference closure, parent/revision cycles, AI classification
and review boundaries. It rejects links, path escapes, missing assets, duplicate
JSON keys, nonfinite numbers and oversized input. Limits: 16 MiB per member,
64 MiB total reads, 1,024 file reads and 10,000 records. These are explicit tool
budgets, not routing thresholds or limits on what a conversation can retain.
An oversized closure fails explicitly; a streaming reader is subsequent work.

`compare_components` compares independently supplied observations to actual
retained values and their exact source contribution links, using JSON pointers
or attachment bytes. It detects missing membership, changed native/tool fields,
changed types and lost occurrences even when a producer recomputes all file
hashes and keeps row counts unchanged. The caller must supply trustworthy native
inventory observations; this component does not establish their independence or
semantic completeness. Do not derive them from the master being verified.

`quarantine_plan` always returns blocked in this increment. It names the missing
whole-container, cross-conversation, shared-reference, annotation and production
receipt checks. A passed supplied-observation comparison cannot make a ZIP
eligible, even if its filename suggests a single chat. No move/delete operation
exists here. Manifest verification flags are never accepted as independent proof.

25 synthetic tests passed in 1.648 seconds on Python 3.13, invoked through
`uv run --no-project --no-managed-python --offline python tests/test_portable_master_reopen.py`
with module-root PYTHONPATH and bytecode disabled. One test opens four turns and
one shared asset in a fresh isolated Python process with an empty working
directory. There are no original exports or databases in that test. Two equal
text turns retain separate IDs/positions; native branch/tool fields and a
complementary browser turn survive; two attachment occurrences share one file.
This is a constructed portable contract fixture, NOT native JSON/Markdown
decoding/consolidation proof. No HTML or Gemini decoder was exercised.

Initial run: fixture text blocks omitted required media_type and failed schema
validation. Fixed the synthetic fixture, not the schema. Subsequent review found
and fixed a missing-pin bypass and nonfinite JSON numeric handling. Final lint
passes for all new Python files. Receipt: `U03-VERIFICATION-2026-10-21.json`.

Final synthetic files remain under this worktree at
`modules/Probata/probata/.local/u03-verification/9455fae48f314e53b3d18c7da0ea1d7c/`.
Earlier test-run directories remain there too. None are staged or deleted.

## Source provenance and donor disposition

The runtime schema is an exact copy of the current shared planning schema:
SHA256 `c908c3dc0f7e83a054144da7ec0074c6b416ab09c4e41f59c3635b2e51962f72`.
`validation.py` adapts structural/time/reference checks from the owner-provided
`schema/validate_template.py`, donor SHA256
`1b78f2a6605593e81b681f656dffcf7ba31fd9594e1a1d07db77ed1ff836c565`.
The planning files stay untouched. No alternate portable schema was invented.
Runtime jsonschema is already pinned in requirements.txt at 4.26.0; packaging
and the target worker environment still need integration verification.

| Assigned donor | Disposition for this increment |
|---|---|
| Existing native AI parsers / chatminer (D121) | Preserved; current official wrapper maps to NormalizedRecords, so not reused as an independent native completeness inventory. Native inventory adapter remains required. |
| AIChatStore | Inspected in retained ai_content; serves search projection, not master byte authority. No change. |
| G19 artifact transport | Exact-version B2 readback pattern inspected; production destination/adapter is a U01 integration dependency. No B2 calls. |
| Portable schema v0.1.0 | Reused byte-for-byte; internal validator adapted with provenance above. |
| AminaEmenena/data-extractor (D011) | Not adopted in this increment. Revision/license and Gemini native-gap evaluation remain pending before copying any code. |
| html2text (D117), BeautifulSoup (D119), lxml (D120) | Existing tools preserved; not needed by a portable-file reader. No equivalent converter written or installed. |

## Exact remaining work and dependency requests

1. **U01**: pin the AI retained-source identity and G19-compatible reader/writer
   contract, approved destination and receipt authority. Required adapter result:
   materialized closure plus exact independently trusted manifest digest. Do not
   pass this reader's in-memory record/asset payloads through Temporal history.
2. **U03 next increment**: independent native inventory of every conversation,
   branch, tool payload, unknown native field and member; reuse/fix current native
   decoders after inspecting retained parser code. Include D011 license/revision
   and Gemini-gap evaluation. Unknown identity remains separate.
3. **U03 composition/storage**: reliably scoped identity, complementary native
   JSON/Markdown/HTML union, branch/conflict retention, incremental generations,
   unchanged-shard reuse, shared verified attachment publication and source links.
   Keep opaque/unparsed members explicit and retirement-blocking.
4. **U03/U01 orchestration**: reference-only Go/Temporal units and durable
   authoritative verification receipts; independent whole-ZIP and external
   dependency verification; a real eligibility plan without an automatic action.
5. **Reader/search owners**: consume exact retained generation references; prove
   one actual reader opening and requested projection rebuild from the closure.
   Current check is a local contract fixture, not neighboring-module acceptance.

A02/A04/A05/A27/A45–A55 and full U03 remain open. The tests supply bounded evidence
for a cold-reader and comparison component only. No paid extraction, live case
writes, deployment, indexing, merge, push, quarantine or host lifecycle action.
