# Retained workspace browser proposal — 2026-10-28

Codex, implementation lane `01a18259-689b-7812-a006-f688a238ed7e`.
Prepared source only. This proposal does not authorize an execution slot. No new
driver, composition, browser, syntax check or test has been executed in this increment.
The release parent owns scheduling, shared dispatch and integration. Its H06/live
browser work takes the current server slot.

## Existing result to reopen

The real API run passed at source `e5341a54cd97a669d5cfdd4537e3c5e9371c1e0c`;
application source remains `9afc74868bddb110b115e554498076e6cef7e144`. Changes
between those commits are confined to three manual harness files. Retain the
completed original run, its earlier failed attempt, all logs and all originals.

| Retained input | Exact identity |
| --- | --- |
| Go fixture binary | SHA256 `2cf70b525b9388879c0759324183d4a2a6b7f3189f6f068c4bb177f948e8ddb5` |
| API result | SHA256 `f717eefb8a20c45967ff546142596a1f382502c624b511f2ab59c883e0d31215` |
| r2 launcher receipt | SHA256 `0f8707f422c032d259c2ef1beef42ed2c4ab21dc3cf249fec16713313eb5d637` |
| r2 reviewed configuration | SHA256 `37812635e2c93065d499b93b1fd2a7bbda0ecabc3007819ba65405e956b441f7` |
| Unit / revision | `pivot-fixture-689b-source-v1` / string `1` |
| Operation | `pivot-fixture-689b-operation-v1` |
| Receipt | `receipt:pivot-fixture-689b-operation-v1` |

The full sealed configuration covers 6,418 application/static/binary files, 1,551
dependency files, and all eight retained original/registration/credential input
pins. Credential values never enter this proposal, browser mounts or receipts.

The independent native PG/SurrealFS/B2 readback matched the API result. Its store
reader is the retained `verify_workspace_journey.py`, SHA256
`b3bb7b521f987288d4c72a89a1e9923a7c3a58cf1b8a1725fb0e161fe36386fd`.
The new composition calls its existing `verify()` function, without executing
its old command entrypoint or overwriting its old receipt. Actual backups and
eleven B2 upload/download readbacks already exist; a full restore is still untested.

## Prepared source

* `workspace_reopen.py` composes the unchanged Go binary, existing Python
  entrypoint, real Workbench BFF and actual built static assets. It has no seed,
  registration, placement execute or workspace preparation invocation. Idle
  workers remain on the same private queues, as confirmed by the release parent.
* `workspace_reopen_state.py` requires the same three completed workflow run IDs
  and exact complete history bytes before and after the browser. No additional
  execution, changed state or different run is accepted.
* `workspace_browser.mjs` drives actual Chrome through its debugging pipe. It
  uses actual Sources components and real keyboard input; it has no HTTP fixture
  server, replaced components or substituted responses. It receives a normal
  signed machine grant through stdin and guards page/iframe/worker requests before
  continuing them. Only same-origin GET/HEAD/OPTIONS are allowed. No global bearer
  header is installed, and the IdP credential file is never mounted in the browser.
* `workspace_browser_lifecycle.mjs` binds cleanup to the newly returned exact
  Chrome child and private profile, closes it before persisting cleanup evidence,
  and preserves profiles. Chrome stderr is retained privately, bounded to 64 KiB,
  with the in-memory machine token redacted if present.

The release parent's reference patterns are
`browser-lifecycle-activity-v3.mjs` (`a83eb57e43238f9efdfbbe08980df0ff7719ad861bef2edf5ff25a46c2c9bcef`),
`browser-core-activity-v4-final.mjs` (`a72545e2612edec85ff4defe19b6b66ae5bf6d827441288ed29a1caf44da8770`),
and `execute-activity-v5-runtime-qualified-once.py`
(`736dfd11f18c0149afafdedce06ee81e32d8528583df21f38f6402524da75f62`).
They supply lifecycle, auth and read-guard patterns, not a reusable runtime grant
or old case identity.

## Browser steps and acceptance boundary

At both 1440 and 390 CSS pixels, a new browser/profile navigates directly to
`/sources?mode=LIVE&root=fixture&unit=pivot-fixture-689b-source-v1&operation=pivot-fixture-689b-operation-v1`.
It opens the actual nested placement disclosure, tabs through Catalog unit ID,
Operation ID and Load/recheck, then opens the existing workspace with GET.

For each of the two members, it selects Preview original, verifies the actual
iframe URL/title/sandbox and real response, follows Download original with the
real anchor, and checks full downloaded bytes and the range response against the
retained hashes. The displayed provider version and complete workspace response
must match the successful API receipt. Screenshots and DOM readbacks are private.

The proposed controlled outage stops only the composition's own Python process
group. The same browser clicks Open/reopen, receives the actual 503 and must keep
the last verified member list and selected iframe. Restarting the same frozen
entrypoint must permit a GET reopen with identical pointers. A subsequent page
reload must preserve the exact pinned unit/operation URL and reopen successfully.
These outage actions are proposed source, **not yet assigned execution**.

Independent native store reads and all three native Temporal histories run again
after owned processes/containers stop. Exact equality is required, including
provider versions, original bytes and completed history bytes. The baseline files
are also reread. Failure is retained; there is no automatic retry or repair.

This is a workspace reopening gate, not full Sources/app acceptance. The existing
isolated Go composition does not implement all Case page or other background
endpoints. The driver records real ancillary errors separately without hiding
them or replacing their responses. No extraction, legal adoption, full fixture
restore, production deployment or owner acceptance is claimed by this check.

## Image prerequisite actually completed

Infrastructure ran the separately assigned metadata probe once. Exact image
`sha256:0c2aa34d674197af334af48d7eb4bdb6d051b3a986cbef711d8eee8037ddc21b`
contains Node 22.23.3 and Chrome 154.0.8037.97 with the reviewed hashes and resolved
libraries. The image probe container
`97afd472323e6deff6f3ba2cae144322fe25c1bfbef1c6addf1f05ede9a964e1`
is stopped/exited 0. Receipt `/var/tmp/propria-browser-image-probe-20261028-r1/result.json`
has SHA256 `97f918e0c05fb2b59c24e8c4df44bc2c78b6378b514bbcd737ce1f22e0adc83a`.
No actual Chrome browser was launched. Sandbox, host-network and mount compatibility
remain real-run gates; no `--no-sandbox`, install, copied binary or alternate image
fallback is permitted by this proposal.

## Proposed runtime preparation for parent review

The operator must select a fresh `browser-reopen-*` run root, transport a separate
five-file driver directory (four new files plus the exact independent store reader),
and generate a manifest with `scope`, `run_root`, `driver_root`, `driver_files`,
`image_probe_path` and `image_probe_sha256`. Scope is
`retained-workspace-get-browser-v1`; `driver_files` maps the exact five basenames
to their independently checked hashes. No placeholder manifest is executable.
The source directory/files must be readable by UID 1000, contain no secrets and
be mounted read-only. The old source/static roots remain unchanged.

Review and pass that manifest's exact SHA256 as the second CLI argument. The
operator independently verifies host identity, current capacity, source closure,
absolute bind paths, normal auth configuration, unique name/path absence and
the finite systemd deadline before dispatch. The manifest is execution evidence,
not an application permission flag or an ingestion gate.

Proposed limits are a **new budget**, not reuse of the old API allocation:

| Owned group | Memory | CPU | Tasks |
| --- | --- | --- | --- |
| Outer Go/Python/operator unit | 1536 MiB, no swap | 1 CPU | 192 |
| BFF container | 768 MiB, no swap | 0.5 CPU | 64 |
| Browser container | 1536 MiB, no swap | 1 CPU | 192 |
| Maximum combined allocation | 3840 MiB | 2.5 CPU | 448 |

Use a finite 1500-second outer runtime and sufficient bounded stop time for
owned shutdown plus independent final readbacks (up to 360 seconds). Browser
driver self-expiry is 600 seconds, host browser wait 660 seconds, BFF self-expiry
900 seconds. Browser container has its own fresh private UID-1000 proof/profile
directory, host networking to reach the unchanged loopback BFF, no Docker socket,
no existing home mount and no credential directory. Docker containers are retained.
The new composition records their exact returned CID, name, image, nonce and
creation time, and never adopts an old CID for cleanup. Independent parent closure
readback is still required before releasing the shared runtime slot.

Source review and the image prerequisite are not substitutes for running the
new code. Next checks must be explicitly scheduled by the release parent; new
source syntax/lifecycle checks and the real browser result are currently pending.
