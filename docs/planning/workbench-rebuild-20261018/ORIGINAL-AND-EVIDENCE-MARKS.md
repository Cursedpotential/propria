# Known original and evidence-candidate review marks

Byline: Codex, 18 October 2026. Authority: the owner's 11:34 EDT message in chat `01a13a49-2627-7e40-809e-7d71d43177b6`. Add two quick review marks to the current rebuild plan. This document changes the plan only; it does not mark any real item or implement a control.

The [later AI export clarification](AI-EXPORT-CONSOLIDATION.md) makes Known original optional and secondary for AI chats. The goal is complete content assembled from complementary copies, with verified duplicates collapsed; selecting an original is never a prerequisite or automatic tie-breaker. The control remains available as source metadata and for other source types.

## Two simple controls

| Checkbox | Plain-English meaning | What is saved |
|---|---|---|
| **Known original** | “I recognize this as the original or canonical copy I want to use.” | Owner recognition of this exact retained source occurrence/version. Show “Marked by you” so recognition is distinguishable from independent verification. |
| **Evidence candidate** | “I expect to use this as evidence later.” | An owner-selected shortlist mark on an eligible source, item or passage, pinned to its source version and locator. |

Both default unchecked. A single click saves and lets reading continue, with compact Saving / Saved / Could not save feedback. Optional notes are independently editable; no required reason, modal, approval ceremony or new processing job is needed. Provide **Known originals** and **Evidence candidates** filters, clear labels and counts, direct links back to the marked source, and bulk mark/clear through the existing selection and correction contracts. Preserve marks across paging, navigation, reload and sessions.

These sit alongside **Hindsight** and **Send to Surreal**. All four intentions are independent. Row-selection checkboxes remain separate from review marks. Checking or clearing one must not toggle another, change relevance, approve extracted claims or start extraction, transfer, custody, sealing or packaging.

## Known original is recognition of a source

The mark captures the owner's knowledge even when automated matching has not established the relationship. It can be set while an initial-file-hash check is pending, failed or unavailable; that status remains visible and unchanged. Never manufacture a successful integrity check from the mark.

“Canonical” here is the owner's choice of source copy, not a command to change database authority, deduplicate, merge, replace files or discard variants. Preserve every original, sidecar and package member. Two marked copies may coexist. If a separately defined source group needs one preferred representative, use its existing explicit reconciliation action; do not silently choose, unmark another copy or force reconciliation merely to save recognition. A known original does not establish the truth of its contents or resolve a conflicting account.

Apply this source-level mark to a file or explicitly selected package/version. From a passage, graph result or timeline event, show and mark the exact supporting source, rather than pretending a derived claim is itself an original. Multiple supporting sources remain individually selectable. No automatic expansion to all attachments, package members or duplicate occurrences.

An original AI export can be recognized as an original export while remaining context permanently. The mark never changes its AI origin or makes its assertions independent corroboration.

## Evidence candidate is an early shortlist

Use **Evidence candidate**, with the short helper “For later evidence review,” so the checkbox is useful now without claiming completed admission. It is deliberately sparse and owner-set, never inferred from relevance, Known original, a graph relationship, normalization, extraction agreement or Surreal selection.

The lifecycle remains: original file plus initial hash; context intake/appropriate normalization; extraction, review and analysis; then explicit owner approval of selected eligible material; then the separate full custody/evidence workflow. A candidate mark is not that later approval and must not satisfy a promotion authorization check. Clearing it does not revoke or rewrite an already completed custody event.

AI conversations and their derived assertions, summaries and generated works remain ineligible under the owner's existing rule. Explain “AI context cannot become evidence” on the unavailable candidate control and enforce this in the writer as well as the interface. The separately retrieved human-message original can be shortlisted under its own source identity. For mixed-origin graph entities or timelines, choose eligible supporting sources/assertions; do not mark a mixed aggregate as evidence or infer eligibility from its display label. Unknown origin remains explicitly unresolved until supported, with a source-inspection link.

## Existing contracts and bulk behavior

Extend the existing attributed review/correction overlays and source adapters; do not add a new annotation store, copy AI bodies into PG, or fabricate normalized AI rows. Retain subject/source/version/native locator, mark value, actor, annotation time, revision and optional note. Creation of this annotation does not invent a historical discovery or occurrence time.

Bulk edits use **Leave unchanged / Set / Clear**, mixed-state display, frozen cross-page membership, exact affected count, expected revisions and per-item results. A mixed batch can say “8 eligible; 2 AI context items excluded”; never show all ten as saved. No hidden expansion of scope. Reconcile timeouts before retrying and preserve completed writes. Keyboard or pointer toggling must not select the row or open it accidentally. Mobile keeps labels, save feedback and filtered return navigation usable.

Marks bind to the retained version. A replacement at the same path or regenerated result does not inherit them silently; preserve the earlier mark with its original version and show the distinction. Existing references to that same exact source/version show the same saved state through their adapters. Search, graph and timeline projections may display those annotations, but a projection read is not proof of a successful write. Retrospective annotations keep their own time and remain separate from original content for later perspective-correct retrieval.

## Delivery and acceptance

R1 supplies both controls in the first usable review slice where applicable; R2 generalizes bulk and filters; R4/R5 expose source-linked marks in timeline and graph review; R6 verifies persistence and failure recovery. No additional destination or delayed as-lived dependency is required. Preserve all existing tools, source viewers and Go/Temporal orchestration contracts.

- **A41:** Known original saves, filters and reopens on the exact source/version without changing hash status, other copies or formal authority; independently retrieved AI originals remain context.
- **A42:** Evidence candidate produces an eligible shortlist, never starts custody or supplies later approval, and cannot be assigned to AI-origin content in the UI or writer.
- **A43:** Both marks remain independent of each other, Hindsight, Surreal selection and row selection across keyboard/mobile/single/bulk/reload flows, including partial failures and unknown outcomes.
- **A44:** Replaced paths, duplicate occurrences, multiple originals, mixed-source results and stale revisions preserve exact scope and prior marks; no silent inheritance, automatic conflict resolution or broadened evidence selection.

Acceptance requires controlled representative browser journeys and persisted writer/readback results. This planning update claims none of those product outcomes.
