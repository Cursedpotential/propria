# U11 C02 surgical variant on deployed 336ecdd

Byline: Codex · 25 October 2026. Parent review handoff, not a deployment receipt.
Parent `01a13a49-2627-7e40-809e-7d71d43177b6` remains sole integration/release writer.

## Exact variant and preservation

Source commit **`7f6bb498905c26709134bcefeaffb0031e73c152`** has direct parent
**`336ecdd7033a85678a451a6f4a827bb568f56026`**, the deployed baseline specified by the parent.
Branch: `codex/wb-contact-mapping-release-336ecdd-20261025`.
Same owned worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-contact-mapping-20261025`.

The diff contains exactly five authorized C02 source/test paths. All five blobs
match accepted source `aaee84c8e4f38a14968c5125ae5f6881f1fc82a1` exactly:

- `modules/Probata/probata/modules/workbench/api/app/repo/imported_entities_pg.py`
- `modules/Probata/probata/modules/workbench/api/app/service/imported_numbers.py`
- `modules/Probata/probata/modules/workbench/api/tests/test_imported.py`
- `modules/Probata/probata/modules/workbench/api/tests/test_imported_unlinked_pg.py`
- `modules/Probata/probata/modules/workbench/web/src/components/identity/unknown-numbers-list.tsx`

Before applying them, the four predecessor blobs were confirmed identical between
57965 and 336ecdd; the new test path was confirmed absent. No unrelated main,
placement, narrative, authentication or router source was transplanted.
`surgical-allowlist.json` records exact identities and content hashes.

Original branch `codex/wb-contact-mapping-20261025` remains at
`96f168a9ee259f73e43070d1cbf9b0cd074a3735`. Its source `aaee84c8e`, handoff/proof
`dcaa44e08`, log commit `96f168a9e`, archives and all retained local/VPS receipts
are preserved. Switching branches did not reset, clean, stash or delete that work.

## Behavior and provenance

This is the same accepted C02 fix. `working_unlinked_numbers` aggregates unresolved
from/to call-party and first-/third-party message-participant occurrences within
the existing four UNION ALL branches. The service returns those subtotals instead
of literal zeroes. The explanatory UI text distinguishes occurrences from distinct
messages. The mixed fixture displays **Seen 7 / Messages 4 / Calls 3**.

Existing normalization, entity-null selection, carried-number exclusion, invalid
filtering, total, ordering/ties, query/paging, cache and unconfirmed-person semantics
remain intact. `_activity`/`numbers_activity` are not joined; those use a different
distinct normalized-record/matter population.

Provenance remains existing Propria source only, particularly the repository/service
split `7a6bc7df0d84a8087148d246f97d012e03219e03`. Existing ContactsImportWorkflow,
ContactsActivities and caseidentity.Store, AddContactPeople
`178333f61e67c6630b8410775672d84d1d1efe83`, and owner/shared-number protection
`7b2716c1869bbc4fffd14a0c7a48709c0d8d0f03` remain untouched. No external donor code,
new license obligations, identity-store replacement or source-owner/participant
semantic changes were introduced. The original accepted handoff is retained in
commit `96f168a9e` and local `.local/u11-release/original-handoff.md`.

## Fresh verification on the exact variant

See [the summary](receipts/u11-c02-release-336ecdd-20261025/SUMMARY.json),
[check commands/results](receipts/u11-c02-release-336ecdd-20261025/checks.json),
and [receipt manifest](receipts/u11-c02-release-336ecdd-20261025/RECEIPT-MANIFEST.json).

| Check | Fresh result |
| --- | --- |
| Raw Git/archive/extracted source | 648 Workbench files matched before and after checks. Raw `git cat-file --batch` bytes, without Windows archive conversion. |
| Focused API | 43 passed, zero skipped, including the unchanged facade suite, existing GET regressions and real PostgreSQL four-branch/route integration. No broad conftest stubs loaded (`--noconftest`). |
| PostgreSQL/router | Separate fresh fixture server; actual production read-only repository and existing GET router, including repeated participants, both call slots, zero categories, carried/invalid exclusion, ordering/paging and reopen. |
| Lint/build/Storybook | All passed. |
| Targeted smoke | 14 passed, one failed, zero skipped across mobile-shell and decoded-reader contracts. The full smoke suite was not repeated. |
| Existing baseline failure | The decoded-reader harness cannot resolve `@/components/packages/context-package-workspace` on 336ecdd. Both harness and read-page source are unchanged by C02. This is the exact variant observation; the prior main-based proof named a different missing alias, `ai-context-package-workspace`. |
| Browser | Actual production SPA/Glide at 390px `/m/unknown` and 1440px `/unknown-numbers`, keyboard tabs/filter/column chooser, reload and no document overflow. Both screenshots visually inspected; the phone column chooser exposes 7/4/3. |
| Protected application | Fresh variant import fails first at missing `pyarrow`. The prior proof's missing `lancedb`/offline-cache limitation remains preserved. No dependency installation, auth bypass, substitute production adapter or live acceptance claim. |

Browser HTTP responses are captured from the actual existing GET route backed by
synthetic PostgreSQL. No production UI component is substituted. This controlled
HTTP proof is not a protected application journey. The screenshots deliberately
retain the unavailable/loading case header because unrelated APIs return 503.

## Before/after inputs and artifacts

The deployed baseline has identical package.json, package-lock.json, TypeScript/Vite
configuration and API requirements to the accepted proof. Existing Node dependencies
were copied to the owned variant fixture; the existing Python environment was reused.
No package manager installation or provider call ran.

`before-freeze.json.gz` and `after-freeze.json.gz` retain exact dependency/source,
harness and compiled artifact hashes. Before the run, all 30,875 Node dependency
files and all 3,477 Python environment files matched the accepted original proof.
Afterward, Python files were unchanged. Three generated Storybook cache bundles
changed; their exact paths and before/after hashes are retained in the freeze files
and `input-delta.json`. No other dependency file changed, appeared or disappeared.
Do not claim the whole dependency tree was unchanged.

Artifact directories started empty. The build produced 129 distribution files and
54 Storybook files, each hashed. The source and harness hashes matched after all
checks. Source archive SHA-256:
`e3ea861cff5323cc76333e8e5d9b65ac8d88497132c231750feea99052bcb27e`.

## Retention and remaining gates

Retained on ovh-files: container `wb-u11-release-pg-20261025`, database
`wb_u11_20261025`, no published host port; only task-owned synthetic working/registry
tables. Devbox proof directory `/home/kasm-user/wb-u11-release-20261025`; host scratch
`/tmp/wb-u11-release-20261025`; local `.local/u11-release/`. Existing original fixture
and proof directory remain intact. No password is included in committed receipts.

Related Docstore retrieval again returned HTTP 403. Governed handoff publication
has its own `docstore-publication.json`; local commit does not establish hosted
storage, exact readback or indexing.

Parent review/integration, protected actual GET plus live UI verification, deployment
and owner acceptance remain open. Wider U11 C01 candidate/run visibility, provenance,
suggestions, bulk confirmation and registry-to-message-to-UI work remain pending
U01/U10/read seams. No real contact import/mapping/relink, canonical case write,
evidence promotion, paid provider call, held Context_Files action, shared release
file change, push, merge, deployment or permanent deletion occurred.

This bounded variant is delivered for independent parent integration review.
