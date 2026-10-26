# U03 reversible split and forward undo — 2026-10-23

Byline: Codex · GPT-6 · U03 AI conversation masters.
Chat: 01a157d3-1775-7821-bfdd-ccfd7f0001bd.
Coordinator: 01a13a49-2627-7e40-809e-7d71d43177b6.
Worktree: E:/AI_Workspace/Projects/Propria/_worktrees/wb-ai-master-20261020.
Branch: codex/wb-ai-master-20261020.
Implementation commit: b3e29996d961b8f4939d1fd3e0e4f8b200afd56b.
Base: 69eaad0e72034c33cdab1cf551ee3b772aef6cb3.

## Delivered and verified

Pure composition increment implemented in server/analysis/portable_master/recompose.py.
It extends the existing compose, strict v1/v2 resolver, factored contributions and immutable file publication contracts. No new ingestion authority or storage service was introduced.

split_master takes an exact draft head pin, caller operation ID/time and named groups of inventory IDs. Every source occurrence must appear exactly once. Groups may divide one source by exact native locators or separate complete export contributions. The first named group advances the original master generation; sibling master identities derive deterministically from the base pin, operation ID and group name. Full input/output head pins and generation-qualified unit and attachment-occurrence transitions are returned.

Each child is rebuilt from strict source-specific values. Excluded primary native payloads, attachment names, associations, title and derived metadata are not copied. Repeated equal messages retain distinct positions and native locators. Only retained native parent and conflict relationships are projected; native relationship payloads remain exact. Other derived analysis needs recomputation. Split composition identity is deliberately unresolved so a later whole-conversation reimport cannot silently reunite an owner's correction.

Attachment occurrences now optionally carry parent_ref in the portable schema. New compose output supplies the exact parent and rejects changes to the same occurrence's metadata/parent. Historical occurrences without parent_ref remain readable; correction preparation resolves them only where exactly one linked source parent exists. An ambiguous historical attachment needs a retained provenance revision. Attachment and exact parent must stay in the same partition. Shared bytes reuse one asset identity; unresolved assets remain explicit.

undo_split verifies the original and every unchanged split head against a recomputed split receipt. It restores the original arrangement as a newer generation, preserving the original record/asset content and conflict metadata. The split generations remain retained and reopenable. Changed descendants are rejected instead of being discarded. This increment supports immediate forward undo of the exact split, not an automatic merge through subsequent independent edits.

## Integration contract and limits

The result is prepared_only. It does not persist or switch durable heads. U01 owns atomic multi-head publication, durable compare-and-swap, operation-key reuse/recovery, retained references and the Activity wrapper. Replaying identical preparation inputs is deterministic; this is not a durable idempotency claim. Alternate plans from the same original head conflict at immutable publication, as tested. Production publication must stage and verify all outputs before an atomic head switch and preserve sibling generations when undoing.

U04 owns reader/history controls and loading these versions. U09 owns invalidation/recomputation of affected search and segmentation projections. U10 owns explicit mark migration; transition records never automatically widen a mark from one source occurrence to all shared bytes or fused messages. Unit invalidation references and attachment transitions remain generation-qualified.

The schema's optional parent_ref is backward compatible for old closures in the updated reader. Consumers carrying an older closed schema need the schema update when reading new occurrences. Nonempty external annotation/relation record sets are rejected for this bounded correction operation until their explicit migration contract is supplied; ordinary context access is unaffected.

No original-source hashing, custody gate, evidence promotion, PostgreSQL AI-body path, canonical write or held Context_Files activity was added. No push, merge, deployment or live UI acceptance occurred.

## Verification receipt

Committed receipt: docs/handoffs/U03-RECOMPOSITION-VERIFICATION-2026-10-23.json.
Final VPS result: 102 tests, zero failures, zero errors; Ruff exit 0.
This includes the previous 87 tests plus 15 correction tests.
All 49 transferred source hashes matched on the VPS and were independently compared with the final local files.
Python 3.12.3; jsonschema 4.26.0, Ruff 0.14.0, BeautifulSoup 4.15.0, pypdf 6.15.0.
Host: 100.91.190.107.
Container: devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857.
Final isolated directory: /home/kasm-user/wb-u03-recompose-20261023-v5.
tests.log, lint.log, receipt.json, source-hashes.json and run_checks.py remain there.
Local preparation archives remain under the module's .local/u03-recompose-20261023, uncommitted.
No synthetic or original files were deleted.

Coverage includes combine → split → pinned reopen → forward undo; cold restored drafts; repeat correction cycles; exact within-source locator partitions; repeated messages; native conflicts and parent links; excluded-source leakage; shared and missing attachments; ambiguous historical attachment parent; changed same-source parent; missing/duplicate/unknown partition members; missing inventory; strict v2 failure; stale heads; forged receipts; changed descendants; partial publication/retry; and immutable alternate-plan conflict.

## Prior gates retained

The 2026-10-21 closeout remains authoritative for other U03 limitations, including ChatMiner license provenance, larger paged decoding/transport, broader PDF/OCR validation and production consumer integration. This increment closes its pure split/undo implementation gap only. Parent review, integrated application testing, governed release and owner acceptance remain separate.

Related Docstore updates were queried for U03 before this handoff. Current related records included document:vosyroq7g05dsitk8p6x and document:3igcrj342a6n8a3e0n1e; no newer U03 replacement appeared in the returned bounded results. This document supplements those records rather than superseding their other gates. Governed write/readback and indexing status are recorded separately.
