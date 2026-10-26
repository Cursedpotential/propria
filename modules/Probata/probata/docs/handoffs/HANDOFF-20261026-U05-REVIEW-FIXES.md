# U05 retained SMS review fixes — 2026-10-26

Byline: Codex / GPT-6 / U05. Source and local verification handoff; parent retains integration and release authority.

## Current readback

Source commit `834584cbc1b91f75ef66079b03442fef394affcb`, branch `codex/wb-sbv-messaging-20261026`, worktree `E:/AI_Workspace/Projects/Propria/_worktrees/wb-sbv-messaging-20261026`. This increment follows `a4e90abeb1cfa45e0e350804d066f255b04f6416`. It changes six explicitly owned source/test files. No merge, push, deployment, browser launch, VPS operation, dependency installation, database connection, allocation, grants, deletion or host power action occurred in this increment.

Parent request and current hold were independently read through Docstore `document:np9ogi1p52hb4azchg4e` and the complete source/proof reviews under `.local/wb-supervision-20261026/u05-independent-{source,proof}-review/INDEPENDENT-REVIEW-20261026.md` in the shared checkout. This adds qualifications to the prior U05 handoff and Docstore `document:75aukhih3hae9racyv2z`; it does not replace other lanes or claim parent acceptance.

## Implemented corrections

F1 confirmed: the client requested 40 but accepted 100. One `IMPORTED_MESSAGE_PAGE_SIZE = 40` now controls the request and response bound. The existing three-page cache therefore admits at most 120 records. Local tests accept exactly 40 distinct IDs and reject 41. The prepared overlap fixture returns 40 rows including one repeated boundary ID, producing 79 unique rows across two windows.

F2 confirmed: actual ReadAttribution dereferences raw_recipients.join and raw_sender.replace. A present attribution object now requires raw_sender string/null and raw_recipients string[]. Optional displayed strings and supplied direction/ordinal types are checked before rendering. Missing attribution, direction and ordinal retain unknown/unavailable behavior. Tests reject partial or malformed attribution before rendering and exercise the actual ReadAttribution component for the valid missing-direction/ordinal case. The unit test supplies a disabled query boundary and fail-closed unselected editor/link imports; it is not browser or registry acceptance.

The prepared PostgreSQL fixture no longer has endpoint/database/postgres defaults or a password-only activation switch. It requires `WB_U05_PG_ASSIGNMENT_FILE` containing the exact fields validated by `api/tests/u05_pg_assignment.py`: U05 and parent identity, explicit scoped authorization and target ID, endpoint/database/port/server-address identity, separate setup/read roles, two exact U05 schema names and absolute separate password-file references. Old `WB_U05_PASSWORD_FILE` alone cannot activate it. The eight real cases stay disabled without the assignment.

A future assigned setup must already own two empty schemas and have preconfigured reader schema usage and default table SELECT privileges. Both connection identities and nonadministrative role flags are checked before writes; nonempty schemas fail rather than being reused or cleared. The fixture creates only its eight tables and synthetic rows, performs no schema/role allocation or grant, and retains successful data. No target has been assigned and no assignment file was created. Setup/read credential and live privilege checks are prepared, not exercised. This is intentionally not proof of production schema constraints, RLS/auth, source metadata or source-byte locators.

## Local verification performed

Evidence directory: `evidence/u05-review-fixes-20261026/`. `LOCAL-CHECKS.json` records exact commands, cwd, tool versions, exit codes, log hashes and both raw Git and tested worktree hashes for all six files. Existing shared-checkout JavaScript dependencies were reused through this worktree's ignored node_modules junction; no dependencies were installed. This is local source verification, not the pinned Linux release build.

- Client/attribution contract: 15 pass, 0 fail.
- Existing reader render suite: 10 pass, 0 fail.
- Offline PostgreSQL assignment validation: 13 pass, 0 fail; no credentials or connections.
- TypeScript no-emit: exit 0.
- Focused imported-client ESLint: exit 0.
- Prepared browser harness syntax: exit 0. Three Python files compile syntactically.

API suite execution remains unavailable locally: initial inherited pytest configuration requested absent `server.observability.pytest_reporter`; explicit config then reached the application import and failed on missing `boto3`. No missing dependency was stubbed or installed. The standalone assignment tests use their own explicit empty pytest config and no application conftest. A first test invocation used the wrong cwd and a first TypeScript invocation named a nonexistent tsconfig.app.json; corrected commands/results are recorded. A receipt-printing attempt hit Windows cp1252 on the test checkmark; final receipts use ASCII status output. These failed attempts do not constitute passing API checks. The eight PostgreSQL tests were previously skipped; this increment did not collect or execute them, and the new legacy-switch test awaits the full API environment.

## Prepared browser strengthening — not executed

The updated harness compares independently specified ordered record IDs after each earlier/newer page and eviction, enforces the 120-row bound, compares Results IDs and exact source/version/generation/record coordinates, and checks reload source identity and the new thread's exact five IDs. It uses request-stage CDP Fetch interception before navigation, allowing only GET/HEAD/OPTIONS to the exact synthetic origin. Service workers are bypassed and a fixture CSP blocks workers/frames and off-origin content. CDP request/response/failure events and interception decisions are recorded separately from fixture API rows/statuses. These safeguards are source-reviewed and syntax-checked only; their runtime effectiveness and the updated UI journey remain unverified. No new screenshot or visual claim is made.

No VPS build, browser, large staging, installation or database work is authorized without a concrete parent capacity reservation and target. The parent reported 1,246,707,712 bytes free on /dev/sdb, approximately 173 MB above its 1 GiB reserve; this is a dated parent snapshot, not a fresh capacity reading. Alternative capacity remains parent-owned. Future staging must use raw Git blob bytes from the pinned revision and record archive/source/dependency/toolchain identities, exact command/exit and output manifests. No new release archive or remote budget has been consumed here.

## Historical proof corrections and recovered original transports

`ORIGINAL-BROWSER-TRANSPORTS.json` preserves original tool call/output excerpts with session locator, line, call ID, timestamp and record SHA256. Recovery read the existing session only; it did not rerun history.

- Original final invocation: 2026-10-26T13:07:05Z, call `call_8036bb9f3a024a088629a408c3b29e1d`, session 28675. It ran the standalone final harness in the v4 source web cwd with proof output `browser-final`.
- Original completion: 13:07:50Z, call `call_75eb9aa2b69f48cea2399220ebbdf641`, chunk `f71676`, exit 0 and both 390/1440 results. The same call read back harness hash `e73ee3c7b9afe943bb91de6004d88a93db741829322b0461d831fdc2759d8fc9`. Parent's retained browser.json hash is `34eb92eb6e75cebbde30ed87690e98d1e93dacd2eeb4c76a6bf231fdc60b3d1a`. Invocation destination, completion, and independently reviewed retained receipt jointly establish the historical run; the completion chunk itself does not hash browser.json.
- First screenshot timeout: 12:55:02Z, session 85674, v2 path, 15-second capture timeout, chunk `67dd15`, exit 1.
- Second screenshot timeout: 13:01:45Z, session 82387, v3 path, 45-second capture timeout, chunk `77e472`, exit 1. Both counts are supported by original transport records. No pixels/visual acceptance follows.

The historical 652-file archive matched its manifest but was NOT wholly raw-Git-byte equal: 297 raw matches and 355 CRLF-only differences, zero other drift per parent comparison. The final copied harness differed from its Git blob by exactly 131 CRLF bytes (13,561 versus 13,430 bytes). Retained source/output/dependency stability does not turn those transformed inputs into raw-byte-identical release inputs. Likewise the earlier Docstore handoff matched after CRLF normalization and terminal whitespace trimming, not raw bytes; prior broad exact-equality wording is qualified here.

The prior browser receipt contains 122 fixture API GETs, not a complete Chrome request inventory. Twelve expected failures mean four 503, four 404 and four malformed 200 responses: eight HTTP errors plus four schema failures. Historical tests did not compare every ordered retained window, exhaust all 301 records, prove transport abort, or establish exhaustive keyboard traversal. The stronger prepared harness cannot retroactively upgrade that proof.

## Remaining ownership and acceptance

Parent review, pinned Linux build/default smoke/Storybook, strengthened browser execution and real PostgreSQL acceptance remain outstanding. Native source-byte locators, iMessage, attachment opening, alternate timestamps, annotation/correction reopen, authenticated deployment, visual/physical-phone review and full module/owner acceptance remain open. Donor MIT license and notices remain intact. This handoff is a governed documentation delivery; semantic indexing and any separate memory-store publication are distinct and unclaimed.
