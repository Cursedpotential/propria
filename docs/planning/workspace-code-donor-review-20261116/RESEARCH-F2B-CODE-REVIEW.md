# F2B independent source reviews and dispositions

Codex · GPT-6.1 Sol · 2026-11-16. Root persisted the findings and analysis of all three read-only Research agents. They inspected source, made no edits, and ran no project tests, browser, API mutations or deployments. Runtime evidence belongs to [the F2B receipt](../../receipts/2026-11-16-codex-frontend-F2B.md).

Review scope: Proposed chunk review, its typed client/model, the existing RAGFlow presentation adapter, package/file draft storage shared with P1, and the existing workspace mounts. Source inspected after the F2A increment; final tested source is the `305347b78` archive plus the ten exact frontend files in the receipt's hash manifest.

## Research `/root/donor_audit`

The agent identified three defects, all corrected before final VPS checks:

| Finding | Root disposition |
|---|---|
| Expanded Proposed referenced an undefined `containerId` | Bind `props.containerId`; TypeScript build subsequently passes |
| Paging could leave the selected editor on a chunk outside the shown page, or retain selection across plan changes | Key page/selection state by plan reference; choose the edited chunk from the current page; update selection with paging |
| Unresolved process reads could produce an overly certain empty-queue message | Use the same incomplete-read predicate for truncation and unresolved queries; show the query/run errors and reminders |

The remaining analysis found that package/file owns draft identity, while plan revision and workflow remain nested coordinates. The plan reader verifies actual package/file/reference/revision/generation pins; source links use the canonical source identity. Native turn order is preserved without numeric interval expansion, timestamp sorting or JavaScript substring reconstruction. Assistant turns have no speaker editor, and identifier-level edits are refused when that identifier also covers assistant turns. Initial plan approval is false; boundary edits clear approval and force a rechunk decision. Label choices do not approve the plan automatically.

The compact card performs reads only. The RAGFlow adaptation replaces its text extractor completely when rendering plan metadata and hides Full text/Preview in that mode. Existing text callers retain the default extraction, receipt, selection and callback paths; `ContextPackageWorkspace` still uses that default. The adjacent upstream manifest retains its original pin/license/hash authority and identifies the new optional metadata slot as a Propria adaptation. The UI separates journaled owner choices from the original immutable plan.

## Research `/root/backend_outputs`

The agent found that a failed read of an old plan could hide all retry controls, even when a frozen attempt or stored decision was already present. Root moved recovery controls outside the successful-plan rendering branch. A plan is required to form a new decision; retrying an existing frozen body/key or a stored decision no longer depends on rereading that old plan.

Other reviewed properties: chunk/segment edits use actual ordered targets and merges, while server size limits and refusal history remain authoritative. Boundaries force `approve:false`; non-boundary choices require explicit approval. Date, conversation-label and relevance targets are checked against the actual plan. Draft persistence precedes POST and a failed write blocks dispatch. Stored decisions retry by their existing identity; ambiguous attempts retain the same frozen body and key. A later authentication refusal cannot unlock an earlier ambiguous attempt. Key conflicts display the actual stored receipt separately.

A new rechunk plan reference/revision produces a new unapproved draft while retaining the prior draft and decision. G2 displays actual choices separately from immutable plan data. The plan's applied/refused history remains visible. Exact source pins are preserved; no text slicing or undefined created-work control was introduced. The [contract report](RESEARCH-F2B-CONTRACTS.md) preserves and corrects the earlier recommendation about immutable labels rather than silently dropping it.

## Research `/root/historical_inspiration`

The agent compared the shared draft hook and P1/P2 callers against committed F2A `305347b78`. The P1 draft interface, empty draft, decision body, URL pin and complete delivery function are unchanged after newline normalization. P1 keeps prefix `propria:package-review:` and contract `propria.package-review-drafts/v1`; the envelope remains `{contract,package_id,files[fileKey]:draft}`. It retains the complete frozen attempt, decision and prior revision data. Package/file remains the key, with workflow/revision inside the record.

The hook rereads sibling file records before merging a write and updates a synchronous reference for consecutive edits. Unreadable package records remain untouched and surface a per-package error; a failed save returns false and blocks POST. The hook has no effects, API calls or automatic submission. P2 uses the separate prefix `propria:package-chunk-review:` and contract `propria.package-chunk-review-drafts/v1`, so the phases cannot load each other's draft envelopes. No P1 storage migration is needed.

One defect was reported: the first P2 validator accepted truthy strings/arrays as boundaries, labels or relevance maps. Root added plain-object/non-array checks, preserving malformed records as errors instead of loading them as usable drafts. Engram donor sequence 33 preserves the agent's original analysis. The root's final source/check increment is sequence 34.

## Verification boundary

These reviews establish source findings and dispositions. The final VPS build, focused lint, seven production-model checks, Storybook and real-API empty-state navigation were checked separately. There was no real E1 pending file, so populated decision delivery, reload recovery, stale tabs, accepted/refused rechunk results and owner acceptance remain outstanding. No mock response or synthetic case workflow was supplied to fill that gap.
