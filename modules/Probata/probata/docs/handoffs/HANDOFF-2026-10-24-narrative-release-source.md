# Narrative source assembly

This source increment extends live `97040bc3a5577dfb96b8fa7f080cab50eeba40c0`
with paste/upload document context, the complete retained reader, and search
scoped to that exact authorized document. Existing Imported SMS Results,
conversation paging, native-package and legacy Read branches remain present.
Selected B2 Process integration is deferred; paste/upload is the new entry.
Source readiness, synthetic verification, managed deployment, actual model/index
readiness, and owner live acceptance remain separate states.

## Source prerequisites

- U04 reader/entry: `eb70bf75b2b4fbdb6d13569ca4d81647541677ad`, then
  `73ff277c2dde76f99d52c16cfdd23b0b272061af`.
- U01 orchestration: `f993bafa76564bb9da09442ca1f71d1fcce61025`,
  `07033482a045f17efd16166e5674ca8fd13e92d7`, bridge
  `851d47c914bd81fd8a48bf8955e8c9880bcc3a3a`; metadata correction
  `e870c3c37ca84203fd69fd03313a277d0d8b345b`.
- U09 producer: `fba5c51a8026a5a07387ba70331751dc208d2cca` PLUS mandatory
  journal correction `8726a08d47efad6a6d3fcb72310d15b99b5edd5b`.
- U09 scoped search: `b623b5f830ff193a9e7646af0dd28d06a9808e78`.

New Go document workflow/resume, typed runtime, registration Activity/repository
and digest utility are copied from those pins. Existing WorkflowInput,
ContextSummary, workflow branch and worker registrations receive document-only
splices. The Python worker adds only the eight document Activities. Existing AI
registrations remain the live baseline. Two missing exact U09 dependency modules,
`ai_context.py` and `ai_context_segments.py`, provide named shared helpers through
stdlib-only imports; their unused dynamic AI paths are not registered or invoked.
Existing ai_content/chunker semantics are preserved. The upload adapter accepts
the actual sealed Go handler response without ETag, verifies its bounded bytes
against the upload locator digest, and rejects conflicting supplied ETags. An
actual Go handler-to-Python resolver regression covers these contracts. The producer uses real
Chonkie sentence splitting; no neural-text replacement is introduced.

Workbench Sources and Read use small route/host splices. The BFF preserves the
existing AI/human models and adds the document union, explicit Dev denial,
actor-bound full-text GET and terminal-run resume. Existing apiFetch is exported
for both typed document clients. Mobile search preserves its current imported
search branch and adds only the document branch. Search checks the authorized
workflow/version/body before the source/version/kind/extractor prefiltered index
query and validates each returned Unicode passage against the complete body.

## Managed release prerequisites (release owner applies)

No SQL migration, new schema, provider, credential, or case identity is introduced.
Do not enable document starts on an image lacking the matching document workers.
Keep the existing Temporal namespace and task queues: Go proffer-v1 and Python
evidence-pipeline. Deploy the assembled Go worker/starter and Python worker
compatibly with versioned existing histories and DocumentContextResumeWorkflow.

Set the same explicit DOCUMENT_CONTEXT_ROOT in Python worker and Go starter:
`/data/proffer/derive-scratch/ai-content/context`. Preserve the existing worker RW
host mount `/data/probata/volumes/proffer/derive-scratch/ai-content` to
`/data/proffer/derive-scratch/ai-content`; the starter requires a narrow RO mount
of that context subtree at the same absolute path for actor-owned body reads.
The existing starter is r1084s1lsm80fsv4ol9ocij0; worker is
f6kiic6d1upammgioqqz2q3h. These are handoff identifiers, not permission to repoint.

Explicitly configure CONTEXT_SEARCH_DOCUMENT_COLLECTION consistently in Python
worker and Workbench API, and point worker CONTEXT_SEARCH_WEAVIATE_URL and BFF
IMPORTED_WEAVIATE_URL at the same managed index target. Keep the existing named
vector schema/model binding; absent target configuration must fail truthfully.
UPLOAD_ORIGIN_URL must resolve the existing sealed upload handler with its
existing authentication. Verify configured segment/embedding models and key-file
mounts before actual processing. This assembly performs no paid model calls.

## Verification and rollback

Focused source checks cover document Go workflow/runtime/resume, the recorded
Go-to-Python eight-stage synthetic bridge with real Chonkie, producer/wrapper
contracts, actor-bound BFF and passage search tests, actual production SPA
paste/file/stable retry/reload, full Unicode reader, scoped search, keyboard
selection, paging and original return at 390/1440, plus Imported Results regression.
Raw check logs and browser images belong in ignored release verification, never
Git. Final proof must use explicit Linux LF archive bytes and raw Git blob SHA256
comparison, then VPS extraction readback; default Windows archive is insufficient.

If actual target or live Temporal gates fail, keep document processing unavailable
and preserve the prior image/config pin. For rollback after processing begins,
stop new document starts/resumes first, preserve compatible workers until versioned
histories settle, then revert managed images/config. Retain immutable originals,
bodies, stage receipts/journals, generations and indexed objects. Never restore a
shared database, erase originals or rerun unknown provider outcomes.

Byline: Codex integration assembly, 2026-10-24; pinned source plus parent scope.
