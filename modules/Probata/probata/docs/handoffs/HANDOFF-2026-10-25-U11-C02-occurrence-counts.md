# U11 C02 — unknown-number activity subtotals

Byline: Codex · 25 October 2026. Bounded source increment for parent
`01a13a49-2627-7e40-809e-7d71d43177b6`; the parent owns integration, dispatch and releases.

## Delivered status

Implemented and committed as `aaee84c8e` on
`codex/wb-contact-mapping-20261025`, based on verified `origin/main`
`57965da2bd6da460b42f011add7a1bd315f9e530`. Worktree:
`E:/AI_Workspace/Projects/Propria/_worktrees/wb-contact-mapping-20261025`.
No merge, push, deployment or owner acceptance occurred. This is C02 readiness,
not completion of U11 contact mapping/device ownership.

The actual unknown-number list previously showed `total > 0` with literal
`messages: 0, calls: 0` for `no_person`. The existing query now returns message
and call subtotals from exactly the same four unresolved working-table branches.
The service passes those values through. The list explains that these are
message-participant and call-party occurrences, including repeated appearances.

The controlled mixed fixture now displays **Seen 7 / Messages 4 / Calls 3**.
The two repeated first-party participants and two repeated third-party participants
count four; both slots in one call plus one additional call slot count three.
Message-only and call-only numbers retain actual zero categories.

## Source ownership and preserved contracts

Owned production changes, relative to `modules/Probata/probata/`:

- `modules/workbench/api/app/repo/imported_entities_pg.py::working_unlinked_numbers`
- `modules/workbench/api/app/service/imported_numbers.py::unknown_numbers`
- `modules/workbench/web/src/components/identity/unknown-numbers-list.tsx` — explanatory wording only.

Owned tests: existing `modules/workbench/api/tests/test_imported.py`, plus
`test_imported_unlinked_pg.py`. The existing facade compatibility suite was exercised unchanged.
No source-owner, speaker, participant, device-owner, account-owner or address-book
semantics were changed. No new identity registry or writer was introduced.

Preserved: existing normalization/fallback rules, entity-null selection,
carried-number exclusion, invalid-number filtering, ordering/tie breaks,
query behavior, pagination, 30-second cache keys and unconfirmed-person counts.
The `n` field remains the same population total and equals `messages + calls`.
No use of `numbers_activity` or `_activity`: those count a different population
of distinct normalized records within a matter. No `DISTINCT` was added to
unresolved participant occurrences.

Existing Propria source is the sole implementation donor. The repository/service
split `7a6bc7df0d84a8087148d246f97d012e03219e03` is retained.
`ContactsImportWorkflow -> ContactsActivities -> caseidentity.Store`,
`AddContactPeople` (`178333f61e67c6630b8410775672d84d1d1efe83`) and the owner/shared-number
fix (`7b2716c1869bbc4fffd14a0c7a48709c0d8d0f03`) are unchanged. No external donor code
or new license obligations were added.

## Verification and exact bytes

Receipts are in [receipts/u11-c02-20261025](receipts/u11-c02-20261025/SUMMARY.json).

| Check | Result and boundary |
| --- | --- |
| Raw Git/archive/server source | All 819 Workbench files matched raw Git bytes before checks and after checks. `manifest.json` pins every file and the archive. |
| Focused API tests | 43 passed, zero skipped. `test_imported.py`, `test_imported_facade_compatibility.py`, `test_imported_unlinked_pg.py`; run with `--noconftest` so the broad test suite's case-policy stubs were not loaded. |
| PostgreSQL | Actual four-branch aggregate executed through production `pg._query` against isolated PostgreSQL 18.1; both call slots, repeated participants, first/third-party sources, linked exclusion, E164 precedence and zero categories passed. |
| Actual route | Existing GET `/api/imported/unknown-numbers` exercised through its production router/service/repository against real synthetic PostgreSQL. Captured bodies in `api-readback.json`; all/unconfirmed/no-person, paging and reopen passed. This route harness is not the full protected main app. |
| Web | `npm ci`, lint, build and Storybook passed. Smoke: 293 passed, one failed, eight skipped. |
| Smoke failure | Existing decoded-reader test harness lacks `@/components/packages/ai-context-package-workspace`. Both that harness and its `src/app/read/page.tsx` input have identical Git objects at the baseline and delivered commit; see `baseline-smoke.json`. No unrelated repair made. |
| Browser | Actual production bundle/Glide at 390px `/m/unknown` and 1440px `/unknown-numbers`, keyboard tabs/filter, column picker, reload and no document overflow. The HTTP fixture serves captured real-SQL GET bodies. No substituted UI components. |
| Full protected app | Import failed with `ModuleNotFoundError: lancedb`; retry using the offline package cache confirmed it unavailable. No authentication bypass, substitute main app or independent deployment. Protected API plus live UI verification remains the parent release gate. |

The screenshots show the controlled boundary plainly: the surrounding case header
is unavailable/loading because unrelated APIs return 503. Do not describe these
as live case/identity acceptance. No naming, confirmation, registry relink or
contact materialization was exercised or authorized.

`input-freeze.json.gz` records SHA-256 and size for all 30,875 retained Node dependency
files, 3,477 Python environment files and 133 compiled distribution files.
Runtime versions: Node 22.23.3, Python 3.12, Chrome 154.0.8037.97, uv 0.12.22,
PostgreSQL 18.1. Reproducible check/capture/browser/freeze scripts are retained.
`RECEIPT-MANIFEST.json` covers the delivered receipt files.

Two verification failures were corrected in the harness, not hidden: Windows
Git archive conversion produced CRLF differences, rejected before testing; the
accepted archive was generated from raw `git cat-file --batch` objects. The CDP
helper initially omitted Enter text and had DOM readiness/serialization races;
the final script uses actual keyboard events and Boolean DOM readiness checks.
Final browser screenshots were visually inspected at both widths.

## Retained fixture and delivery boundary

Host: authorized `ovh-files`. Database container `wb-u11-pg-20261025`, database
`wb_u11_20261025`, no published host port. It contains only this task's synthetic
`working` and `registry` tables, populated in a separate PostgreSQL server.
Production repository connections retain their read-only transaction setting.
The fixture remains for review; no tables, rows, containers or files were deleted.
Devbox source and proof: `/home/kasm-user/wb-u11-20261025`; host delivery scratch:
`/tmp/wb-u11-20261025`; local scratch: this worktree's `.local/u11/`.
Fixture passwords are outside committed artifacts and are not included in receipts.

The required related Docstore read failed HTTP 403 at the governed backend.
Governed handoff publication is tracked in `docstore-publication.json` separately;
no successful indexed-body/readback claim may be inferred from this local commit.
Parent remains the sole shared-package/dispatch/release writer. No shared checkout
or another owner's worktree was edited. The source commit's five changed paths
and this task's handoff/receipts are the complete delivery allowlist.

History preflight used the current root/scoped instructions, complete current
handoff and owner corrections, the current parent chat read, CNF, `.remember`
and shared Memsearch. Local MEMORY.md had no matching U11/C02 hit. The Claude
DuckDB query failed schema binding (`message` unavailable); Karpathy skill was
not found in the installed skill roots. These are history-provider gaps, not
replacement authority over the explicit current C02 brief.

## Remaining work and parent handoff

1. Integrate this bounded five-file source commit through the parent's release lane;
   verify the protected actual GET and identity UI against the integrated build.
   Retain the existing unrelated smoke failure as a separate baseline gate.
2. U11 C01 remains open: candidate/run visibility, held/simulated/materialized state,
   source provenance and the controlled registry-to-message-to-UI journey.
3. Suggestions and bulk confirmation/correction remain dependent on the current
   U01/U10/read seams. No fabricated adapter contracts were introduced.
4. Historical contact import was a dry-run rollback. No real mapping/import/relink,
   canonical case write, evidence promotion, AI body PostgreSQL storage, paid model
   call, held Context_Files work, private-case publication or host power action occurred.

U11 is available for parent review of this increment; wider module completion and
any next assignment remain with the parent.
