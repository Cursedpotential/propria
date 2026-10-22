# Surreal consolidation scripts: review and dry-run receipt

Byline: Codex · GPT-6 · 2026-10-21. Source preparation/review lane. This note
records script checks and export ordering, not production deployment or final
client acceptance. It is prepared after source pin
`8eed994fd12088038b0d3c8f324b7af7acac1b00`; it remains uncommitted until the
operational parent completes its runtime receipt.

## Source and script scope

The pinned source branch `codex/surreal-consolidation-20261021` provides
`deploy/surreal-consolidation-stage.yaml` (8471 only) and `deploy/surreal-case.yaml`
(8471/8472/8473). Parsed definitions match except for published ports. Both use
the cold-copied `/data/probata/volumes/surreal-consolidated` directory and preserve
the case command, v3.2.4 image, environment credential bindings, healthcheck and
network. The retained native database preserves existing case signing keys.

The local operational scripts are `audit-sprawl/surreal_cutover.py` and
`audit-sprawl/surreal_restore_check.py` in the parent task's private workspace.
They are not repository-published migration tools. No source-review task
initiated a service stop, database import or production deployment.

The cutover preservation review added bounded checks for running containers
with matching project identity or original-volume mount overlap, plus standalone
process arguments and open file descriptors that reference original volumes.
Removed original containers are acceptable when no process or container owns
their storage. Checks run before and after copies. Copies preserve and verify
UID, GID and permission modes; file manifests retain those alongside SHA-256.
The parent's separate working-copy hash checks and helper full-command/start-time
checks remain in place. Pure mocked path/mount/process/descriptor and ownership
tests passed; these do not replace actual host isolation checks at cutover.

## Authentication and rehearsal findings

`INFO FOR ROOT` redacts root password hashes; replaying its user definitions
cannot preserve root login. The operational parent replaced Intake root-user
replay with explicit recreation using the existing private password and a login
check. Documentation root credentials require their own planned private
consumer updates. Database exports preserve database-user password hashes, while
record-access signing keys are redacted. Imported docs access signing material
therefore requires explicit regeneration and access-definition/client validation.
Case access keys remain in the native copied case database.

The operational parent reports full docs schema/data restore parity, including
redacted access definitions. Intake's original logical import failed because an
ENFORCED relation preceded its endpoint records. The first ordering adaptation
put normal records before relations; a source review identified an additional
relation-to-relation dependency (`confirms_extraction` depends on
`possible_extraction_of`). The existing repository utility
`modules/Consignatio/Intake/backend/deploy/surreal-backup/order_restore.py`
already computes those dependencies and rejects cycles.

The copied utility in the private `audit-sprawl/order_restore.py` adds only the
observed SurrealDB v3.2 `TYPE ANY` table form and treats non-RELATION tables as
prerequisites for relation loading. Nine actual timeline tables use
`TYPE ANY SCHEMALESS`. The repository's original utility was not edited.
Unknown table kinds and dependency cycles, including cycles with no data,
continue to fail closed. All five existing restore-utility test cases passed
against the adapted copy; targeted TYPE ANY and unknown-kind checks also passed.

`ordered_export()` streams original INSERT statements through private per-table
files and uses the utility on schema only, avoiding full data-export buffering.
It verifies copied data bytes/hashes and writes an order receipt. Unknown
statements, unrecognized table headers, missing headers, undefined dependencies
and unsupported multiline INSERT statements fail closed. The observed seven
initial exports contain supported data statements. A synthetic test established
exact SQL-statement multiset preservation apart from the declared access-key
replacement, and normal-record → relation → dependent-relation ordering.

## Actual seven-export ordering dry run

The review lane ran only file transformations on the seven initial Intake
exports. It independently compared complete INSERT-line SHA-256 multisets and
verified each original export hash remained unchanged. All seven passed.

| Export | Tables | INSERT statements | Data bytes |
|---|---:|---:|---:|
| consignatio/intake | 52 | 794 | 228,933,392 |
| consignatio/main | 0 | 0 | 0 |
| main/main | 0 | 0 | 0 |
| restore_drill_20260912 | 33 | 0 | 0 |
| restore_drill_bridge_20260912 | 33 | 8 | 88,671 |
| restore_drill_graph_20260912 | 33 | 7 | 78,108 |
| restore_drill_ordered_20260912 | 33 | 8 | 78,983 |

Private host receipt:
`/data/propria/audits/surreal-consolidation-20261020/ordered-preflight-v3/ALL-SEVEN-RECEIPT.json`.
The same directory retains the tested helper and adapted utility:

- `restore_check_v2.py` SHA-256:
  `a6815f1afe7cc61ba2404ef8f51b19fd55c794705d1b7466b169e21f57bf5441`.
- `order_restore.py` SHA-256:
  `e2fef3232da094440322e14f2c9effe7cb0c48a94cda6946bab378882d6eeb05`.

The parent must select these tested versions when transferring helpers to the
active audit directory. Reordering alone proves file preservation and dependency
planning; actual imports, source/readback exports, authentication and live
client acceptance remain separate operational gates.

## Staged case availability

The parent revised the plan to return the retained case service on port 8471
from the verified native copy before the docs/Intake imports finish. The merge
target must use the running managed service rather than a stopped helper, with
an explicit check that its mounted volume is the new consolidated directory.
Docs and Intake remain held until their imports and credentials are verified.
A later short managed redeploy enables aliases 8472/8473.

Existing case or memory clients can legitimately write once case availability
returns. Before/after export differences must therefore be recorded with their
concurrency context; they cannot alone prove either corruption or unchanged
case data. Native-copy hashes establish the pre-launch copy. Final inventories,
imported database export parity, client checks and deployment receipts belong to
the operational parent and are not asserted by this review note.
