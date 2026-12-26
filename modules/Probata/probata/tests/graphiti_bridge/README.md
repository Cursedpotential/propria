# Graphiti–Relate → Surreal compatibility fixture (TASK-374)

This standalone test is **synthetic only**, not the production bridge or an approved
database migration. It opens native Relate graph stores in a temporary directory
and an embedded SurrealDB in process, with no network provider, model call,
production records, server, or Neo4j deployment. Do not apply the fixture
SCHEMALESS tables to the live Analysis database.

Run on the designated VPS development environment (after the current migration
lane releases it), using a disposable virtual environment with a supported Linux
Python 3.12 runtime:

```sh
uv venv /tmp/graphiti-bridge-smoke
uv pip install --only-binary :all: --python /tmp/graphiti-bridge-smoke/bin/python -r requirements.lock.txt
POSTHOG_DISABLED=true /tmp/graphiti-bridge-smoke/bin/python smoke.py
```

Pinned and executed in an isolated Dot cloud compatibility experiment on
2026-12-26 (not the VPS integration suite): Python 3.12.16,
graphiti-core 1.0.1, relate-db 1.0.1, surrealdb 3.0.0, surrealdb-embedded 3.0.0,
embedded engine surrealdb-4.0.0. Full tested dependency resolution is captured.
The Python driver has a Neo4j client-library dependency upstream, not a Neo4j service.
Use the native default graph namespace inside each distinct physical store;
an arbitrary local namespace did not exist in the pinned engine.

## Recovered implementation

The user-authorized Dec 24 artifact `relate-sync-v2.zip` (SHA-256
`318a9d0260b02a076e2d78d30779a9beec6497d083b8361007b0d60c42326d15`)
contained a session controller, Rust stdin publisher, schema and transactional
publication SQL. The separate Rust outbox and sync core remain source candidates.
This smoke keeps the v2 schema strictly in-memory and reuses the session
scope hashing, file lock, and transaction pattern while adding actual Graphiti
typed driver reads and receipt checking. It fixes the original SQL replay:
the original initial insertion passed but exact replay caused a failed
transaction because of the early RETURN. The corrected fixture looks up the
durable receipt, rejects conflicting digests, only advances a checkpoint for a
new next sequence, and rejects edge endpoint reassignment.

Verified:

- Graphiti native Relate typed entity and edge writes and transactional snapshot.
- Exact original occurrence and revision pins retained in the projected edge.
- Separate blind/hindsight physical stores reopened with 1/2 edges respectively.
- Three native Surreal relation records, four committed batch receipts.
- Six exact replays including delayed older receipts after sequence 2.
- Two conflicting sequence/digest replays rejected; pending bytes retained.
- No API key, paid inference, production deployment, or private data used.

The fixture is intentionally limited to a typed, already-extracted input;
it does not run model-based Graphiti extraction, validate historical scope policy
for real records, or demonstrate production synchronization.

## Remaining implementation

Reconcile forward strict schema with current Analysis ownership and original
source-version contract; use existing Go/Temporal session lifecycle and separate
temporary Relate stores. Recover/compile verified Rust outbox and native reader,
pin compatible engine ABI/storage format, exercise native WAL follow and Arrow
or verified delta transport, bidirectional seed/source revision validation,
identity and retirement reconciliation, replay recovery under process failure,
and rich historical/algorithm fixtures. The corrected SQL is not a forward
production migration. No parallel production graph or competing inference lane.
See TASK-374 and DOC-370 for the governing plan.

## Native reader boundary: additional storage probe (2026-12-26)

Using the same locked wheel environment:

```sh
POSTHOG_DISABLED=true RELATE_TELEMETRY=0 /tmp/graphiti-bridge-smoke/bin/python storage_probe.py
```

Executed and lint-passed on the isolated cloud compatibility environment:

- Separate process read-only opens of a portable single-file `.rl` bundle
  cannot coexist with a writable owner (returned `storage locked`); after
  writer closure the reader saw both committed nodes.
- Native directory reader opens beside active writer, sees 1 committed node,
  remains frozen at 1 after the writer commits another, and a fresh reader sees
  2. All read-only write attempts were refused.
- Independent read-only native process reopened the actual Graphiti-created
  directory while its Graphiti writer was still active; edge endpoints,
  source occurrence and source revision matched the fixture exactly. WAL
  directory was present.

The matching upstream Relate 1.0.1 Rust crate is Apache-2.0, edition 2021,
Rust 1.88 MSRV. The pinned sources contain
[`Database::open_with`, `OpenMode::ReadOnly` / `Follow`](https://github.com/relatedb/relate/blob/v1.0.1/relate/relate/src/lib.rs),
[`Database::open_read_only`](https://github.com/relatedb/relate/blob/v1.0.1/relate/relate/src/open.rs),
[`Connection::begin`, `commit`, `rollback`](https://github.com/relatedb/relate/blob/v1.0.1/relate/relate/src/connection/txn.rs),
and [Arrow RecordBatch conversion](https://github.com/relatedb/relate/blob/v1.0.1/surfaces/relate-arrow/src/record_batch.rs).
Rust Follow refuses `.rl` and `:memory:`; use actual directory stores for that
future path. Pinned Python `relate.connect` exposes only `read_only`, not Follow.
Prefer opening a frozen native directory snapshot per acknowledged batch as
the first Rust adapter; then verify live Follow, gap reload and atomic batch
checkpoint behavior. No extra database server or Bolt required. Rust compiler
and crate build are absent from this bounded compatibility experiment;
no claim that a Rust reader, WAL follower or Arrow transport has compiled.
