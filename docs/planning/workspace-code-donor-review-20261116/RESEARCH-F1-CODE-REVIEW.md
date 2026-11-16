# F1 independent source review and recovery corrections

Research: `/root/donor_audit` and `/root/backend_outputs`. Persisted and reconciled by Codex · GPT-6.1 Sol · 2026-11-16. Reviews inspected the changing uncommitted frontend worktree. Their findings are source observations, not live tests. Paths below are under `modules/Probata/probata/modules/workbench/web/src/`; reported line numbers belong to each review snapshot and can move.

## UI/recovery review

The first donor_audit review found three concrete recovery defects and one conditional data-shape concern:

1. metadata-decision.tsx225,238,257,309 froze a body before POST, retained it after a confirmed non-durable422/409, locked all edits and offered only the same invalid retry. Required: distinguish confirmed pre-storage refusal from ambiguous delivery; preserve owner choices and expose explicit edit/reconciliation; new key only for a revised attempt.
2. Restored receipt matching182 lacked revision, and applied254 suppressed a new P1 editor/reconciliation. Required: keep old receipt as history; match actual draft revision and expose current-proposal reconciliation when workflow/revision changes. Local applied drafts had the same defect.
3. pin200–205 changed package workflow/file but retained the preceding file's decision parameter until a new response. Identity guard avoided false application, but stale/missing readback could lock the next file. Required: clear old URL receipt when binding changes, retain same-decision retries.
4. Conditional: identifier_person's enclosing proposal may be a raw-ID→person mapping. CorrectedValue69 parsed by the enclosing object's type, so a full-name target edit would need JSON quoting. No current runtime proposal established this shape; target-aware name parsing was recommended.

Positive source observations: packageDraftKey uses package/file; workflow remains observation/delivery. No initial field approval. Corrections remove that field's approval; builder rejects both. Raw identifier targets and unresolved raw_id remain explicit. Polling retains original edited proposal/revision, controlled inputs and stable keys; no observed polling-driven focus reset. Empty/failed/incomplete pending reads differ and global truncation is preserved. Actual shared Button/Input/Checkbox/ReviewSelection/ReviewStatusChip and pw tokens are used. Relevance is one labelled three-state control. Independent wrapper mounts P1 above retained output loading/error. Readback shows actual stored choices/actor, checks pins and does not claim accepted-field names are a complete metadata snapshot.

Final bounded pass found two further conditions after those fixes:

5. A confirmed-refusal draft with a frozen attempt could not reconcile after a revision/workflow change: Edit draft disabled on stale while Review current excluded frozen attempts. Include confirmedRefusal in explicit stale reconciliation and preserve old attempt/choices in prior.
6. File-selection fallback matched file key but not URL workflow; remembered old runs precede current URL runs. A reload could select the old workflow. Match both; distinguish same-package/file run labels.

The final pass confirmed per-package sessionStorage with separate file entries/full attempts, pre-POST persistence gate, revision checks, reconciliation outside applied branch, literal identifier names, URL binding cleanup, zero field approvals and explicit relevance-only choice. No other blocking issue was identified in that bounded source pass. No runtime/browser/storage/focus or backend validation was performed by the child.

## Backend-contract/retry review

Initial backend_outputs review independently found:

1. Confirmed pre-storage422 froze invalid input. A concrete trigger: source_party unresolved with raw_id longer than1024; client required only nonblank, actual models.py125 rejects length. Without an edit path the value could not be shortened while retaining the draft.
2. One URL receipt slot per package loses fileA's stored send_failed ID when fileB is reviewed. Unapplied IDs do not occur in member.decisions and no list route exists. Preserve references per package/file with workflow/revision.
3. Ambiguous network failure after server storage loses the request key on reload because frozen body/key were component-only. Persist frozen attempts before dispatch or recover a server reference; same-key retry within a mounted component was already correct.

Other paths matched source contracts: known singly pinned stored/send_failed restores and body-free /send retry; applied HTTP500 is recovered as applied; rejected409 reconciles instead of automatic retry; pending is filtered through actual membership and initial Send independently checks package/workflow/file/revision.

Final bounded pass confirmed those three fixes, then found:

4. Body-less403 on `/decisions/{id}/send` cannot prove nothing was stored: route299 reads an existing row before authorization. The same applies to an ambiguous attempt retried after authorization loss. Never clear known/ambiguous delivery coordinates and mint a new key from that refusal; only first-attempt history can establish a pre-storage refusal.
5. Restored receipt matched selected workflowB but could be spread into a package/file draft belonging to workflowA at the same revision. Require the receipt also to match localDraft.file.workflowId; different workflow remains explicit reconciliation.

Final source positives: per-package storage keeps independent file entries, frozen bodies and decisions; every POST follows successful persistence; remembered runs are membership-filtered; stored retry keeps ID; request-key conflict is separate history, not active application; revision matching and older-applied reconciliation exist. Child made no changes or runtime calls.

## Root disposition in final F1 source

All listed corrections are implemented. Package-owned tab storage is `propria:package-review:<packageId>`, containing per-file drafts, original proposal/revision, delivery workflow, frozen request body/key, decision and prior snapshots. No other file's recovery reference is replaced. Invalid storage is retained and reported; failure to save blocks POST. Storage is tab-local recovery, not a server draft journal or cross-device persistence claim.

Confirmed initial pre-storage403/409/422 can explicitly edit retained choices. Known stored/ambiguous attempts retain coordinates on a later authorization refusal. Key conflicts preserve the actual conflicting receipt separately. Applied500 retains real outcome. Rejected409 exposes explicit reconciliation. New P1 revision and workflow selection cannot inherit an unrelated receipt; URL fallback requires full workflow identity, and duplicate file observations have distinct run labels. Identifier targets accept full literal names; proposed JSON values/null/false/zero remain distinct. No ordinary decision is sent automatically.

Root fixed final-pass findings after the children reported them; their reports do not establish independent re-review of those last lines. Focused lint/build and the read-only real-API browser check are recorded in the F1 receipt. Populated P1, live reload/retry/stale-tab and owner acceptance remain blocked by the real run/backend prerequisites. All review findings are retained here rather than silently presenting source inspection as product acceptance.
