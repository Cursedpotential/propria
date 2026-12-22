# Studio recovery and parallel extraction | 2026-12-21

## Objective

Recover the failed passage, run five processing windows across approved conversations, and reduce initial source opening time.

## DEAD

A successful parent status alone is insufficient for a complete conversation. Counting the 34 original receipts missed the successful retry. The earlier local runtime and frontend tags were absent on Linode.

## PIVOTED

The Workbench API now reads a successful retry using the original failed child identity. The historical Temporal parent remains immutable. Hosted Studio groups setup statements by dependency and checks every SDK result. Scoped passage reads retain their resolution order. Unscoped reads resolve coordinates and fetch approved source data concurrently.

## RULINGS

Use five windows total across conversations. Original evidence, approvals, pinned source selection and model settings remain intact. No automatic evidence promotion.

## Verified processing

- The original parent recorded 33 successes and a passage HTTP 503 on window 29. The exact failed input was retried under its existing workflow ID with revision 8 and two model calls. The database has one recovered candidate and 278 across 34 distinct runs. The temporary recovery entry was removed.
- Selected three and two eligible windows from two other conversations on the same approved plan. All five saved successfully with four fresh calls each and zero reused responses. Temporal recorded 114.1 seconds of simultaneous workflow execution and 8.8 seconds of simultaneous read activities. No claim about simultaneous provider inference. Receipts retained source order. The database confirmed 22 and 133 candidates respectively. Both cache keys were gone after completion.
- Elapsed times were 518 and 190 seconds. On the longest window, the omission and save steps queued for 304.9 and 139.4 seconds. Background review traffic shares the worker. Treat the queue as a separate outstanding performance issue.

## Release and timing

Source 7b31b7f2d, release e223e36a9, frontend 96f9f08cd. The replacement base was the previously running image 2362e444c2bc. The diagnostic cold Studio startup measurement fell from 11.47 to 3.32 seconds. The isolated approval and materialization path fell from 16.11 to 6.99 seconds.

The first deployed read on e223e36a9 took 12.107 seconds. Production source 8f8492750 and API release 79596304a now use four exact journals for the selected package instead of scanning 2,859. Workbench first passage after startup took 7.070 seconds, repeats 3.313 and 3.360 seconds, complete 110-turn conversation 4.046 seconds. The route returned the selected passage and two neighbors. Full pagination confirmed 278 distinct candidates including the retry and 22 plus 133 distinct candidates for the concurrent processing run. The worker was 626825bdc during that run. Subsequent worker c7fd86c1e retained the shared five slots and accepts compact inputs. The original parent history and live candidate projection intentionally differ.

## UNCOMMITTED

No remaining changes for these three requests. Shared checkout changes outside this assignment remain with their owners.

## BLOCKED ON OWNER

None for these checks.

## Resumption

Verify scheduling delay separately from provider latency. Keep source authorization and version checks. Inspect queued review work before any further worker changes. No additional processing run is needed to recover window 29. Refer to HANDOFF-2026-12-21-studio-reader-rpc.md and HANDOFF-2026-12-21-continuation-01-studio.md for other work.
