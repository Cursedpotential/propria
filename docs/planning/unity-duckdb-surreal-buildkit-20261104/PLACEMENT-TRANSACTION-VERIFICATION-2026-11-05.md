# Placement reservation conflict and transaction verification

Byline: Codex coordinator, 2026-11-05. Owner requested backend work that can be completed independently of the UI deployment. This task verifies and repairs the placement store; it does not deploy the held application.

## Problem and correction

Two placement plans for the same container can claim an overlapping destination. The database correctly rejects the second reservation transaction. Its error handler queried the existing reservation with `SELECT ... FROM ONLY`, which returns one object, then indexed that object as `old[0]`. The resulting `KeyError(0)` hid the intended `destination_reserved` conflict.

The handler now uses the existing workspace `_read` method and accesses `plan_id` on its normalized record. The error remains a `MembershipError` with status 409. Transaction SQL, ownership rules, and source locations are unchanged.

## Actual server checks

Executed in the existing ovh-files devbox, using the cached pinned `surrealdb[embedded]==3.0.0b10` runtime. Each test used a unique retained SurrealKV fixture directory. No desktop engine run, new service, live catalog schema change, production record mutation, or storage-provider request occurred.

- Baseline: **9 passed, 1 failed**. The failure reproduced `KeyError(0)` in the conflicting-destination error path.
- Final corrected source: **47 passed in 7.88 seconds**: ten real-engine transaction cases plus 37 placement plan/receipt validation cases. The preceding corrected run also passed all 47; the final run includes the test-import lint cleanup.
- Focused Ruff check passed for the modified source and new test module on the same VPS snapshot.
- The existing backend owner independently reviewed the two-line fix and rollback regression with no actionable findings.

The real-engine checks establish:

1. Exact plan retries retain their original revision after later membership edits, and plans survive database reopen.
2. Starting a stale plan leaves no outbox, destination reservation, or home-registry change.
3. Different containers cannot reserve the same home, its parent, or its child; sibling homes remain independent.
4. When a transaction inserts a free destination before encountering a reserved one, the conflict rolls back that earlier insert, the registry update and the second outbox.
5. Publication retries preserve membership and exclusions; conflicting receipts are rejected, and later progress writes cannot regress a published operation.
6. Incomplete publication does not leave an overlay behind.
7. A later membership revision can reuse a previously published location while adding another member.

Publication receipts in these database tests are explicitly synthetic metadata. They do not establish B2 copy or content-hash correctness; the earlier independent B2 verification remains a separate receipt.

## Reproduction and receipts

Source baseline: placement commit `8609bac1194577e6a40f713dfbfdfadcc2038dd8`, plus the scoped correction and new `tests/test_placement_engine.py`.

Final corrected snapshot SHA-256: `8e98c36e34a348acefade0fa837f1f9dff93c85ad86565b6a111eb62145632cd`.

Server artifacts: `/home/kasm-user/workbench-audit/placement-engine-20261105/r3/` in the existing devbox, including `test.log`, `lint.log`, `results.xml`, `receipt.json`, and retained fixture files. Baseline and intermediate artifacts remain under siblings `r1/` and `r2/`.

Local receipts: `.runtime/placement-db-verification-20261105/run-r1.txt`, `run-r2.txt`, `run-r3.txt`, `lint-r3.txt`, source archives and `run-server.py`. The runner uses the existing native-backend cache, a separate source snapshot, and `PYTHONPATH=src`.

```text
python -m pytest -o asyncio_default_fixture_loop_scope=function -p no:cacheprovider \
  -q --tb=short tests/test_placement_engine.py tests/test_placement_plan.py
```

## Remaining release boundary

The backend conflict repair and real-engine regression task are verified. Production is unchanged. A deployed hosted-database transaction, authenticated HTTP dispatch, real Temporal retry/lost-ack flow, complete B2 publication readback and redesigned Sources UI are still distinct release gates. These tests do not close them or release the owner's combined-deployment hold.
