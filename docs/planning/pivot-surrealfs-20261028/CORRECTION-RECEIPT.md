# H04 SurrealFS correction receipt — 28 October 2026

Source is implemented and tested at `e279e4f6e802c106a089377f3112d5d82b2d178b`.
This additive correction preserves the previous source `b27111c32`, receipt
`23f0c3aef` and earlier real SurrealFS proofs. It is not an application deployment
or completion of the owner's entire fresh rebuild.

The parent independently reviewed and reserved the exact three-file revision patch
against b271 before application. Shared production Go registration, starter routing
and Workbench deployment configuration remain parent-owned and unapplied here.
The isolated worktree is `pivot-surrealfs-runtime-20261028`; no dirty main work was copied.

## Implemented corrections

Known placement DTO revision fields become exact decimal strings at the BFF response
boundary before browser JSON parsing. Canonical int64 strings return as exact Python
integers to the unchanged Go contract. Unsafe numeric browser JSON, booleans, floats,
noncanonical text and overflow are refused. Existing positive/default/optional-null
field semantics remain; unrelated nested source/provider metadata is not traversed.

Workspace selection now retains the previous verified manifest/member/preview on
failed reopen or retry, qualifies that view as unconfirmed for the current attempt,
accepts only a matching validated response, and isolates unit/revision/receipt/mode
changes. The browser behavior is implemented and built; its actual browser acceptance
is still outstanding.

Both new credential readers use lstat, regular-file and size checks, no-follow/nonblocking
open where available, same-inode descriptor verification and a bounded read. File errors,
links, malformed UTF-8 and growth return safe503 responses without secret disclosure.

Before workspace GET or POST dispatch, the authenticated Workbench relay rereads exact
unit/receipt identity, revision, content, membership, final home and source verification.
Every member must pass the existing configured-source-root/key/version predicate.
Middleware-established subject identity is used; browser identity headers are ignored.
Actor-private workspace naming alone is not entitlement. Dedicated internal service
credentials and Temporal invocation remain trusted internal boundaries.

The server-configured Python Activity queue is explicit so the isolated proof can use
private queues without polling a shared worker queue. Browser input cannot select it.

Exact donor metadata and attribution are preserved under backend/third_party/surrealfs,
with an image COPY instruction. The pinned donor and installed distribution contain no
LICENSE/NOTICE. MIT metadata declarations are recorded, but authoritative permission
notice/distribution review is unresolved. No image was built or published by this correction.

## Verification and practical limits

Raw log hashes and source-file hashes are in `CORRECTION-SOURCE-TEST-MANIFEST.json`.
Local full logs are retained in Propria `.local/pivot-runtime-20261028/`.

| Check | Actual result | Scope |
| --- | --- | --- |
| Superindex focused service tests | 11 passed; Linux service exit0,98.5MiB peak | Real file/lock behavior and authentication boundaries; Temporal client substituted in dispatch contract test |
| Workbench workspace/revision tests | 41 passed,0.54s;2 existing FastAPI warnings | Actual middleware/router/serialization; placement HTTP/provider authority uses explicit test doubles, not live end-to-end proof |
| Go workspace tests | PASS,0.094s | Temporal SDK test environment, not a live workflow |
| Go fixture command | Compiled; no test files | Real-component composition prepared; never launched |
| Frontend lint | 0 errors,25 existing warnings | Actual candidate source |
| Production frontend build | Passed | Actual components; no browser acceptance implied |
| Full smoke suite |318 total,307 passed,11 skipped,0 failed | Exact existing suite; skips retained, not counted as passes |
| Storybook build | Passed | Build only |
| Ruff / whitespace check | Passed for owned additions / diff | Static validation |

Superindex command: `python -m pytest -q -p no:cacheprovider` against
`tests/test_surrealfs_service.py`, unique retained basetemp,1GiB/CPU100%/Tasks128,
120-second systemd limit on ovh-files. Log `correction-tests-r1.log`.

Workbench command: `python -m pytest -q -p no:cacheprovider` against
`tests/test_unit_workspace.py tests/test_placement_revisions.py`, network-none,
read-only existing image digest
`sha256:fe6c3254ccd1b7fec58993ed1fc0fbd015f3a1bd962675dc3bbf833d8ab70d09`,
1GiB/CPU1/128PIDs, unique retained writable temp path on ovh-app.
Container `pivot-workspace-correction-tests-r3` is retained stopped.

Go command: `go test -p 2 ./superindex ./tools/pivot-workspace-proof`, GOMAXPROCS2,
GOMEMLIMIT512MiB,180-second limit in the existing devbox. No dependency install.
Frontend command: sequential `npm run lint && npm run smoke && npm run build-storybook`,
300-second timeout,Node1GiB heap, separate owned source directory and existing own
node_modules. Parent released the shared slot before frontend validation. The Go job
had already finished when the capacity-collision notice arrived; no further Go job ran.
The frontend command returned before its slot was released back to the parent.

Process readback found zero visible PIDs using the owned frontend working directory;
18 other cwd reads were permission-denied even inside the container as root. This is
not a global process-absence proof. The future launcher records exact child IDs/groups
and container ID to make its stop receipt stronger.

## Prepared next test and remaining gates

Harness proposal closure: `1217544da8f32de810009811ce94bcf071c6d360`, following
`6134fa24f` and `a81641f46`. See `COEXISTENCE-PROPOSAL.md` and the source launcher.
It uses actual PG/B2/Go/Temporal/Superindex/SurrealFS and actual Workbench main/static
source with the existing verified machine JWT contract. API-only launcher is prepared,
not executed. Its exact run configuration/image transport/build closure/resource slot
and owned-stop handling still require coordinator review. Browser driver/acceptance
is a separate remaining test; no new listener or workflow has started.

Production remains on its earlier verified application source. Infrastructure's Surreal
3.3.4 deployment and retained PostgreSQL test are separate receipts, not a deployment
of this new application slice. No canonical case data, originals, legacy services or
production route/configuration were changed by these correction commits.

Still outstanding: actual full API and browser journey; failure/retry/cold reopen and
source stream evidence across all real components; authoritative donor notice closure;
production placement read/writer composition, registration/config integration, governed
application deployment and live acceptance. Conversation/claim/comprehensive created-work
extraction, investigation, legal draft adoption, complete migration/import and cutover
are not established by this workspace increment.

Publication and semantic indexing are tracked separately after this source receipt.
Byline: Codex, H04 implementation chat01a18259-689b-7812-a006-f688a238ed7e.
