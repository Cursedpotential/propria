# U05 single-job Linux verification preparation — r2

**LOCAL PREPARATION ONLY. No execution approval is included.** Product source remains
`834584cbc1b91f75ef66079b03442fef394affcb`. Parent alone may approve this sealed plan,
release the nonoverlapping heavy-work slot, and authorize transfer/allocation/lifecycle.

This r2 preparation addresses exactly the two parent findings in review SHA256
`95b4d301749afd06a71fa64c8510543b076d04ff693663ba794abff4b41fae5d`.
The original sealed preparation and commit `019d9100a43816905db39c7fd6599c3632728d35`
remain unchanged. The existing raw archive was copied byte-for-byte, not repacked.
Only the proposed incoming directory changes to r2; the still-unallocated job run ID,
container name and stage remain r1. See `R2-CHANGES.md` for the bounded change map.

## Review entry points

- `spec.json`: exact host, filesystem UUIDs, immutable image, dependency/runtime hashes,
  paths, UID and resource bounds.
- `supervisor.py`: approval gate, absent-path/name checks, extraction, explicit mounts,
  captured ID/config verification, monitoring, exact-owned stop, and preserved receipts.
- `watchdog.py`: independent supervisor-death/resource guard with the same exact-ID stop boundary.
- `runner.py`: immutable source/runtime/dependency checks and six once-only commands.
- `common.py`: inventory, source/mode verification, durable receipts and pure guard predicates.
- `pack_source.py`: raw Git object packaging; no checkout filters or `git archive` conversion.
- `test_preparation.py`: offline helper checks; not Docker or application acceptance.
- `reviewed-create-command.json`: generated command and mount preview, not an invocation.
- `plan-seal.json`: binds every input. Parent approval must name its SHA256.

The local source archive is 18,309,120 bytes, SHA256
`8d486848b292eb0ebf8e021b7503e8e9aad7380529a43516f7949f548052d88b`.
Its 654 blobs contain 17,787,788 raw bytes, with original executable/symlink modes.
Some tracked design-mockup blobs are Windows binaries. They are preserved as raw
source membership, never used as this Linux job's dependencies or executables.

## Proposed execution boundary — not performed

Target: ovh-files. Root `/srv` filesystem UUID
`2783898c-cc7e-4065-8a0b-35a029af6aa8`; `/data` UUID
`f6d4c644-471a-446b-8619-3971ffc612a6`. Host identity is pinned by hostname and hashed
machine ID. Existing image ID is
`sha256:0c2aa34d674197af334af48d7eb4bdb6d051b3a986cbef711d8eee8037ddc21b`.

Reviewed incoming path: `/srv/wb-u05-inputs-834584c-20261026-r2`.
Absent new stage/name: `/srv/wb-u05-verify-834584c-20261026-r1` /
`wb-u05-verify-834584c-20261026-r1`. No reuse, overwrite or rerun fallback exists.
Inputs themselves count against the workload storage allowance. Parent-approved
transfer must preserve the exact sealed membership; unexpected files are rejected.

The parent creates its real approval file separately from this sealed directory.
`approval.example.json` is deliberately false and unusable. Required fields include
both explicit execution authorization and heavy-slot release, the plan-seal hash,
parent/run identity, a slot receipt and an unexpired UTC deadline within two hours.
Approval is rechecked for expiry immediately before create/start. The supervisor
must be invoked with Python `-B` so no unsealed bytecode appears in the inputs.

Prepared command shape, for later authorization only:

```text
python3 -B /srv/wb-u05-inputs-834584c-20261026-r2/supervisor.py
  --execute
  --inputs /srv/wb-u05-inputs-834584c-20261026-r2
  --approval <separate-parent-created-approval-file>
```

No actual approval, upload, stage, container, build, browser, SQL target or schema
was created during preparation. Parent must verify that U01 heavy work has ended
and issue the slot receipt; this helper does not infer a slot from idle processes.

## Isolation and writes

Image `Config.Volumes` was independently read and is **null**. Spec declares an
empty volume set and rejects any difference. All mounts are explicit bind mounts;
container readback rejects anonymous, extra, missing or writable dependency mounts.

The managed desktop entrypoint is replaced with `/usr/bin/env -i` and the Python
runner. Every inherited image environment key is blanked before the selected clean
environment is applied; VNC values and desktop-service switches are not inherited.
Container UID/GID is 1000:1000; root filesystem read-only; all capabilities dropped;
no-new-privileges; private cgroup namespace; network none; IPC none; no published
ports, host namespaces, socket, devices, secrets, healthcheck or Docker logging.
There is no image pull, package install, automatic removal or removal command.

Raw source/control and exact existing JS/Python dependencies are read-only binds.
The writable `node_modules` directory contains per-entry links into `/deps/node`,
with its own `.cache`, `.vite`, and `.vite-temp` directories. Every workload write
is routed into the new root-filesystem stage: outputs, caches, HOME/XDG, `/tmp`,
disk-backed `/dev/shm`, browser profile and proof. No workload tmpfs is used.
Docker's necessary container metadata stays on `/data` under its separate allowance.

Observed dependency inventories use all entries, file hashes, modes and literal
symlink targets, including existing caches/bytecode. They are intentionally a new
complete inventory recipe, not the older filtered 30,869/3,477-file recipe:

- JS: 34,193 entries / 30,828 files; hash in `spec.json`.
- Python: 4,828 entries / 3,675 files; hash in `spec.json`.

The JS tree has no symlinks escaping its root. Python's interpreter resolves to the
pinned `/usr/bin/python3.12` image binary. Source package/lock hashes matched the
retained JS installation. Drift at the future start fails; it is not silently accepted.

## Resource guards and durable stopping

2 CPUs; 3 GiB memory; memory+swap equals memory (no added swap); 384 PIDs.
Start requires at least 8 GiB host MemAvailable; ongoing floor is 4 GiB.
Root reserve 20 GiB; `/data` reserve 1 GiB. Workload reservation 1 GiB, with an
800 MiB stop threshold to leave response margin; inputs are included. Aggregate
`/data` free-space reduction over 32 MiB triggers stop, even if another job caused it.
Host swap is effectively exhausted and is never treated as capacity.

Supervisor and independent watchdog append/fsync timestamped samples and decisions.
Sample interval target is two seconds; filesystem walks and bounded Docker reads
add latency. ENOENT for vanished transient entries is counted rather than crashing
the monitor; other traversal errors fail closed. Source integrity uses separate
strict full checks. Total runtime limit is one hour, individual commands twenty
minutes, and individual output files are limited to 128 MiB.

Mount sources are generated with canonical PurePosixPath strings on Windows and
Linux. Immediately before create, the generated argv, mounts, environment, labels
and runner argv must exactly equal the sealed reviewed preview. Only the two
explicit plan-SHA label placeholders may be substituted; all other differences fail.

The supervisor records the create command, returned exact 64-character ID, name,
labels and inspected configuration before start. On uncertain create it queries
only the exact unique name and matching owner labels; it never creates a replacement.
On failure or handled SIGINT/SIGTERM/SIGHUP, it rechecks captured ID/name/image/labels,
stops that container, escalates only that ID to KILL if needed, and verifies stopped
state. A separate watchdog starts and reports ready before container start. A dedicated
pre-start gate requires the captured container still created/not running, a matching
watchdog PID/container readiness receipt, no failure receipt, and a live watchdog.
Liveness/failure are checked again immediately at start dispatch. Pre-create admission
is separate and does not require a watchdog. It checks
the supervisor's PID plus process-start ticks, resources and total timeout, and stops
the same job if the supervisor disappears. The supervisor also fails if the watchdog
dies while the job runs. Neither process removes the container or any artifact.

Docker-daemon failure, simultaneous forcible loss of both host monitor processes,
or host loss cannot be proven recoverable by local preparation. Failed stop
verification is recorded as `manual_stop_required`, never as successful cleanup.
An uncertain create may require parent readback if the daemon finishes after the
bounded identity-recovery call; it is never followed by an automatic start or retry.

## Once-only checks and proof

Commands are serial: full web lint; default smoke (including TypeScript/Vite);
Storybook; existing reader render tests; scoped API tests including the offline
assignment cases; then the exact strengthened synthetic production-component browser.
`runner.py` holds the exact argv/cwd/env list and records starts/exits/output hashes.

Default smoke has `SMOKE_BROWSER` absent. Only the explicit browser command receives
it and `U05_PROOF_DIR`. Both original/new SQL assignment variables are absent; no
DB target or credentials are supplied. JUnit verification requires all eight real
PostgreSQL cases to be present and skipped. No screenshot command is added or retried.

The browser runs the pinned production build with request-stage synthetic-origin
guards, separate network/request/status receipts, ordered-ID windows and source
identity checks. Network none is an independent egress boundary. No live database,
authentication, deployment, pixels, physical phone or full-module acceptance follows.

On success, runtime/dependency/raw-source checks run before and after; the host also
checks preserved source/dependencies/image/config and output manifests after stop.
Failure exits stop the job promptly rather than keeping child commands alive for a
postcheck. The host still inventories preserved outputs and dependencies. Missing
or incomplete runtime-after receipts on a failed job remain explicit incomplete checks.

## Unresolved runtime and read-only-mount compatibility

- The new container has not been created: Docker acceptance of IPC-none plus the
  disk-backed `/dev/shm` bind and exact readback representation remain unverified.
- Image runtime binary hashes must match inside the fresh image. The running devbox
  layer inspection showed no changed pinned binaries; Chrome's extensions directory
  was added. No running-container filesystem is copied into the proposed job.
- Vite/Storybook/tests might attempt an unanticipated write through a read-only
  source/dependency path. Such a failure stays preserved; no mount widening or retry.
- The 2-CPU/3-GiB budget may be insufficient. Failure does not authorize more memory,
  swap, CPU, a second run or overlap with U01.
- Lifecycle, watchdog stop/escalation, resource monitoring and the strengthened
  browser guards have not been validated against a running job. Offline tests only
  establish pure configuration/identity/budget decisions and archive consistency.

No SQL assignment is prepared. Future execution-specific schemas must not alias
`wb_u05_working`; a future assignment's server port must match `inet_server_port()`.
These constraints are retained for a separate authorized SQL task.
