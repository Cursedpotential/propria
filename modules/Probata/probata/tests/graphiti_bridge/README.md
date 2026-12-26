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
