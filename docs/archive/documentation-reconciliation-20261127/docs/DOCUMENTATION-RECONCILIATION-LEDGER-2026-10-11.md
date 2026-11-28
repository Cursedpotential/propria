# Documentation reconciliation change ledger — 2026-10-11

Owner: Codex documentation lead, chat `01a12ad0-2939-7590-8c32-93d123470138`.
Scope: documentation and next-agent instructions, expanded by explicit owner request to
Docstore software repair, deployment and five-document delivery. Source relocation, evidence
promotion, other application implementation and resumption of stopped work remain outside scope.

## Write ownership

| Files / records | Sole writer | State |
|---|---|---|
| `E:/AI_Workspace/AGENTS.md`, `E:/AI_Workspace/Projects/AGENTS.md`, `E:/AI_Workspace/Projects/REPOSITORY_BOUNDARIES.md` | Documentation lead | Corrected; reviewed |
| Propria `AGENTS.md`, `AGENT_MEMORY.md`, `README.md`, migration manifest | Documentation lead | Corrected; reviewed |
| Nested Probata, Consignatio, Intake and Advocatio `AGENTS.md` / `AGENT_MEMORY.md`; Probata README, PROJECT_CANON and HANDOFFS; import decision annotation | Documentation lead | Edited after read-only findings; original/final fingerprints retained |
| This ledger, reconciliation report, local receipts and preserved originals | Documentation lead | Independent review PASS; final fingerprints and checks recorded |
| Docstore reconciliation findings and source-delivery receipts for this lane | Documentation lead | Revision 2 preserved historically; current repair/delivery states are in the continuation acceptance receipt |
| G01–G07 source-placement implementation and receipts | `code- Implement Probata source placement` chat | Protected concurrent ownership |
| Remediation plan and G11/G12/G17 amendments | `Plan Propria remediation` chat | Protected concurrent ownership |
| Case Vault package, catalog repair and recovery investigation | `Create Case Vault package` chat | Protected concurrent ownership |
| Context_Files implementation | Its original chat | Owner stop remains in effect |

Read-only agents: `repo_docs`, `guidance`, `chat_handoffs`, `docstore_evidence`.
They may propose edits; none owns a write. Additional files require an explicit ledger assignment
and a fresh fingerprint check before mutation. Active chat owners were notified of reserved paths.

## Evidence and concurrency controls

- Baseline root: `E:/AI_Workspace/Projects/Propria`, branch `main`,
  HEAD `d151c2348f3b9d2fe95edd77a868ce7c0b1595a5` at initial inspection.
- Original bytes and SHA-256 fingerprints:
  `.reconciliation/documentation-20261011/baseline.json` and `original-*` copies.
- The shared checkout has unrelated modified and deleted paths. They belong to other work;
  this lane does not stage, revert, move, or restore them.
- Compare each reserved file with its saved fingerprint immediately before editing. Reconcile
  changed input with its owner. Re-read active chat status and Git state before handoff.
- Every status claim must distinguish design approval, source implementation, focused testing,
  integration, deployment, indexing, and live acceptance.

## Findings and disposition

| ID | Finding | Proposed action | State |
|---|---|---|---|
| D01 | Root and ancestor routers contradict the completed single-repository routing | Correct current routes; preserve dated topology history | Corrected locally; independent review PASS |
| D02 | README and memory router still prescribe retired `projects/` layout / child commit roots | Route through `modules/` and actual Git boundary | Corrected locally; independent review PASS |
| D03 | Migration manifest presents pre-import state as current | Preserve original snapshot and add sourced current boundary observations | Corrected locally; independent review PASS |
| D04 | Router invokes native Docstore functions rather than discovered supported operations | Document capability discovery and related-update preflight | Corrected locally; independent review PASS |
| D05 | Cross-chat plans, committed slices, stopped work and live acceptance can be conflated | Publish source-traced current workstream table and next-agent read order | Corrected locally; independent review PASS |
| D06 | Docstore API/store reachable; latest reported sync degraded with 48 enrichment failures and `cdc_verified=false` | Record health, attribution, indexing and Windows delivery separately | Initial degraded run preserved; continuation acceptance receipt records current delivery/enrichment/CDC |
| D07 | Federated reconciliation preflight returned `Propria reconciliation adapter is unavailable` | Retain exact gap; use direct chat/files and supported Docstore reads | Open tooling gap |

Byline: Codex · GPT-6 · 2026-10-11. This is an audit ledger, not a new owner policy.

## Ownership expansion and review corrections

The lead remained the sole writer for all 19 modified existing files. The exact candidate
set was collected in `reconcile_docs.py`, and every input was fingerprint-checked before
the serialized writes. This ledger initially named only the root reservation; the nested
documentation rows above make the expanded scope explicit. No subagent wrote a file, and
the active implementation/package/plan paths remained protected.

Independent review identified and corrected a malformed TODO path, residual historical
manifest strategy strings, an ambiguous analytical ADR reference, a missing remediation
link and invented per-row dates inherited from a stale top-level verification timestamp.
Preserved mixed historical fields now carry their capture date separately from the prior
manifest verification date; their own actual observation date is unknown.

## Initial Docstore delivery result — preserved history

- Governed finding `note:propria_documentation_reconciliation_20261011` revisions 1 and 2 were saved and independently read back. Revision 2 explicitly warns that indexed/current mirror sources can retain stale guidance. The API returned `source_document_modified=false` and `indexing_triggered=false`. Local request/response files are under `docs/receipts/documentation-reconciliation-20261011/`.
- Portable supported-client dry run failed authentication: `CF_MCP_CLIENT_TOKEN is missing in this host process. Configure remote authentication, then reconnect.`
- The attached connector produced a complete seven-root, hash-bound 1,170-file plan, preserving 1,165 existing mirror files unchanged and selecting five documentation files; zero retractions.
- `docstore_source_apply` returned `Docstore API error (HTTP 500)`. Exact supported mirror reads proved the new report and ledger had been written, but the three existing decision/canon/handoff sources retained prior hashes. This is partial application, not a verified successful apply. No identical blind retry was performed.
- A subsequent narrow plan selected only the two new report/ledger files, preserving all other mirror bytes and requesting zero retractions. Its apply also returned HTTP 500. Exact readback proved neither updated body reached the mirror: the mirror still contains their initial versions. The final local versions of all five selected documents remain pending source delivery. No further source apply was attempted without a diagnosed cause.
- Semantic indexing was not started because available operations reconcile the whole source. Existing enrichment/CDC and universal Windows-delivery gaps remain open.
- Independent stronger review passed the corrected documentation scope. All 19 original-file backups matched their initial SHA-256 values. No application tests were rerun.

## Closure receipts

- [Final verification](receipts/documentation-reconciliation-20261011/FINAL-VERIFICATION.json): original/final SHA-256 values, new local reference checks, control-character scan, manifest parsing and scoped whitespace validation.
- [Source delivery readback](receipts/documentation-reconciliation-20261011/SOURCE-DELIVERY-READBACK.json): both failed plans, zero retractions and exact mirror hashes.
- [Governed finding revision 2](receipts/documentation-reconciliation-20261011/GOVERNED-FINDING-REVISION-2.json): request, successful write and independent readback.
- [Concurrent-chat recheck](receipts/documentation-reconciliation-20261011/CONCURRENT-CHAT-RECHECK.json): final status snapshots; a notification is not an owner approval.

The lead completed the initial local documentation scope. The owner then authorized the operational continuation below. Initial failed receipts remain preserved. Canonical documentation files remain unstaged/uncommitted by this lane; the isolated code-only repair has its own commit.

## Authorized Docstore continuation — 2026-10-11

The owner authorized fixing source-apply HTTP 500 and authentication, delivering the five final documents, then verifying indexing, CDC and local readback. OVH availability is a new observation, not acceptance. Context_Files remains stopped.

| Owned paths / operation | Sole writer | State |
|---|---|---|
| Docstore source preservation, source_sync, ADR sibling and direct tests in isolated docstore-source-repair-20261011 worktree | source_quarantine_fix; parent integrates/releases | Reviewed and committed as d2223b6839e5f1f9dd7aa2143d0dec7ee0584bd4; parent owns supported deployment |
| Portable client auth/config investigation in docstore-auth-repair-20261011; canonical plugin only by later explicit assignment | auth_failure_trace read-only; parent owns any config operation | Supported portable client authenticated using existing User token in bounded child process; no credential values recorded |
| Five local final documents, ledger/report continuation and receipts; mirror apply/index/CDC | Documentation lead | Serialized delivery and exact readback |
| Portal/service migration and original/trial routing | Existing source-placement/portal chat | Coordinating; Docstore cutover not dispatched here |

All source writes preserve original bytes. Replacing a document is not evidence promotion. No retractions are requested for this delivery.

## Final delivery contract and current operational receipt

The five final local documents are fingerprinted in
[FIVE-DOCUMENTS.json](receipts/docstore-repair-20261011/FIVE-DOCUMENTS.json).
Their source and index states, actual deployment, preservation locators and hashes,
enrichment retry, fresh attribution and CDC readback are recorded independently in
[ACCEPTANCE.json](receipts/docstore-repair-20261011/ACCEPTANCE.json).
This ledger is frozen before those operations; read actual statuses there before
claiming completion or dispatching another writer.

The software repair's exact five-path commit, 172 focused tests, 332 control tests,
three skipped tests, independent source review PASS and unrelated broader test
limitations are retained in [SOURCE-REPAIR-TESTS.json](receipts/docstore-repair-20261011/SOURCE-REPAIR-TESTS.json).
The failure traceback/mount evidence and authentication readback are beside it.
All previous source-apply and governed-finding revisions remain preserved.

The remediation owner has since accepted separate working material, saved strategies
and adopted drafts with shared mobile/workdesk records (owner message
01a12b26-82a1-7243-9dac-aa2ceb6dcdad). G13's case-binding proposal remains proposed;
the planner retains those files. The portal owner retains service-advertisement and
host-migration ownership, with Docstore migration sequenced after this lane's receipt.
The custody-analysis owner retains analysis runtime delivery; this lane preserves its
mirror sources and reports actual attribution without claiming analysis acceptance.

No originals, credentials, private case sources or unrelated checkout changes are
published by the software commit. Context_Files remains stopped.
