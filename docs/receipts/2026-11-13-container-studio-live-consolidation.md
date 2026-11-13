# Container Studio whole-file consolidation verification

Codex · GPT-6 · 2026-11-13

Owner direction: preserve the detectors based on real files; discovery fingerprints and proposes whole-file packages. Conversation parsing, JSON-pointer membership, and line-range splitting do not belong in this phase. Created containers may consolidate their adopted originals into the clean B2 vault before processing or closing.

## Implementation

- Source resolution uses the registered `casevault.index.files` index across the B2 corpus, pins the resolved object version, and checks size. Historical mount locators remain provenance, not storage authority.
- Existing placement copy/verify/publish activities now use the internal platform callback. Originals remain in B2; the operation does not stage corpus files on server disk.
- The container filesystem combines native SurrealFS metadata with version-pinned B2 originals and vault receipts. Authenticated WebDAV exposes that same container tree.
- Real-file signatures remain: all 13 original top-level fingerprint helper functions are AST-identical to commit `7125c2cf3`; `_records` and `_export_entries` conversation enumerators are absent. The actual B2 ZIP was recognized as `chatgpt_native_zip` with full parser APIs blocked, producing one whole-file member.
- Membership correction retains historical revisions and updates the current package to whole-file membership. New adoption rejects internal record members; placement rejects any remaining legacy internal associations.
- Commit `34dceb8ccd1bf093e1717c90a4ae9e8a4c15fab6` fixes package member counts, hides obsolete scan-only panels on working containers, waits for membership validation before review, and continues status polling until workflow completion. This includes the prior detector correction commits.

## Actual source and placement

Container: `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1` (`chatgpt`). Package: `pkg_b0acbecdf0d6dcf6ec5f3edd`.

Source: `b2:salem-data/archive/vault/v1/chats/chatgpt/_TO_SORT/export_2025-12-20_hash.zip`.

Destination: `b2:salem-data/vault/propria-containers/ctr_b13dad3e16caf1f2af7e7d6d6632b8f1/export_2025-12-20_hash.zip`.

Destination version: `4_z114e88e7f165bde198f00913_f10217cd965dfbe6f_d20261113_m211246_c004_v0402005_t0019_u01794604366729`.

Placement plan: `placement_f87349fa83a6cbd1b63dd05fb29cb557`; membership revision 4; one object, one association, 495,086 bytes. Status `published`; Temporal workflow `completed`. Historical revision 3 had five associations; revision 4 contains only the ZIP.

SHA-256: `ce7622e4b60bcb149f67a136623d7cd6346e881aea03fd05999cfcb9db48f2fc`.

The authenticated container filesystem GET returned HTTP 200, 495,086 bytes, and that exact hash. Authenticated WebDAV PROPFIND returned 207 and included the package directory; WebDAV GET of its `originals/export_2025-12-20_hash.zip` returned HTTP 200, 495,086 bytes, and the same hash. These checks read whole original bytes without extracting conversations.

## Validation

52 detector, auto-discovery, document, and membership tests passed, including historical membership preservation, one-member correction, and repeat correction with consistent counts. TypeScript `tsc --noEmit` passed.

Final Coolify deployment `e6lqtx6c040xamsvmwllro0x` finished with source commit `34dceb8ccd1bf093e1717c90a4ae9e8a4c15fab6`. The running platform container is `platform-api-rz41wqhpjfh1rj796ixvjhfs-20261113T215159`.

At 16:57 EST, the revision-checked count refresh committed membership revision 5 (`d5043ca46751793740a3bcc47fdd2521`), package revision 3, receipt `c095f08aeb71b76614e9d78ce2e596de`. It returned one package, one included object, one included association, no findings, `source_files_modified:false`, B2 home `written`, and SurrealFS `written` with two metadata files and no removals.

After that refresh, both the user-facing container filesystem GET and authenticated WebDAV GET again returned 495,086 bytes with the SHA-256 above. WebDAV PROPFIND returned 207. The destination object version remained unchanged. WebDAV was tested through the deployed service using its existing OpenList credential, not through an OpenList browser UI.

The actual authenticated Workbench UI was opened after deployment: the chatgpt container showed `Packages (1)` and one ZIP row with `Files 1`, `Records 0`, and representation `file`. Clicking `Browse container files` displayed the whole original ZIP at 495,086 bytes alongside native SurrealFS metadata and B2 receipts. No internal conversations appeared as package rows or file members.

## Boundaries

No source deletion, full-corpus migration, re-embedding, processing, or evidence promotion occurred. This receipt proves one actual adopted ZIP's consolidation and readback, not migration of every corpus item. The logical original and raw vault paths may expose the same single B2 object at two filesystem paths; they are not additional package members or physical copies.
