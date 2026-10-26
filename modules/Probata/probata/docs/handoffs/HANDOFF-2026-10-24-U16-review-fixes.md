# U16 parent review corrections

Byline: Codex, U16 worker, 24 October 2026. Follow-up to
`HANDOFF-2026-10-24-U16-retained-graph.md` and source checkpoint `fd551fc20`.
The parent remains the sole integration/release owner. This receipt resolves the
two assigned review findings; it does not establish module or deployment readiness.

## Confirmed defects and repairs

1. `retained_graph.py` previously selected a nonexistent U12 `units` field and
   dropped its actual `outcomes`, `model_id`, optional `reason` and `attempts`.
   Compared against U12 `retained.go`'s `RetainedOutcome` and
   `RetainedUnitOutcome`, plus the exact retained graph fixture. The adapter now
   preserves all three per-unit outcomes, including status/code/shown/total
   codepoints, model identity, attempts and optional partial/failure reason.
   Optional fields remain absent when absent in the source. Candidate accounting
   stays separate from extraction coverage. The immutable adapter pin changes to
   `retained-graph/v2`, preventing new metadata from colliding with an existing v1
   projection identity. Previously retained v1 projections are not overwritten.
2. The inspector previously dereferenced `row.candidate` before validating its
   shape, even though the adapter deliberately retains null/nonobject values as
   unsupported. Candidate typing now includes those JSON values. Unsupported rows
   and nonobject candidates take an explicit safe rendering path: family, reason,
   unsupported status and a keyboard-expandable exact JSON value. They do not
   fabricate source support or source-opening actions. Supported candidate behavior
   remains intact. Malformed objects marked unsupported also use this path.

## Targeted verification from explicit Linux archive

Built the archive with:

```text
git -c core.autocrlf=false -c core.eol=lf archive --format=tar ... <staged-tree> <explicit-paths>
```

Tested staged tree: `9aef6a962c139012a268f3acc038d34ee1af44b9`.
All **479 archived regular files** were compared byte-for-byte against raw Git
blobs before transfer. Their SHA-256 values were then verified on the VPS before
and after the checks. The source manifest names each exact repository path/hash.
This avoids Windows archive line-ending conversion; receipt files added later do
not alter the tested code blobs.

Existing ovh-files devbox; isolated test directory:
`/home/kasm-user/wb-u16-review-fixes-20261024`.

Passed:

- **16 focused Python tests**. New assertions compare every noncandidate metadata
  field against the exact U12 result, explicitly verify its three per-unit outcomes,
  preserve partial/failure codes and retries, and retain null/nonobject rows exactly.
- TypeScript `tsc --noEmit` and ESLint scoped to the changed inspector: exit 0.
- The actual inspector browser test at **390px and 1440px**: supported keyboard,
  source callback and paging checks still pass. Added six unsupported cases—null,
  string, number, boolean, array and malformed object—render without a crash,
  preserve exact JSON values, keep all six rows/counts, expose no source buttons,
  fit the viewport and support keyboard expansion.

Receipts: `u16-review-fixes-20261024/{verification.json,manifest.json,review-unit.log,
review-typecheck.log,review-lint.log,review-browser.log,browser-verification.json}`.

The prior isolated Neo4j persistence/retry proof is retained as its dated v1
checkpoint. This bounded correction pass made **no database writes** and did not
rerun the full smoke suite, build, Storybook or live graph probe. The inherited
decoded-reader VM-stub failure was not edited. No broader v2 persistence claim is
made from the targeted metadata/component tests.

Production lane mapping, authorized registered collection/result opening, shared
Activity/API composition, actual typed reader connection, saved assertion selection
and working interpretation remain the same exact dependencies. There is no graph
deployment or real-case acceptance claim. No parking/completion decision is made
by this worker; the parent reviews these corrections next.
