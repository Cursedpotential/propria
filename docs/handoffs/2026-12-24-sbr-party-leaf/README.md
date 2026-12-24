# Reviewed single-function rollout handoff: explicit *67 dialing

Status: **completed on live Analysis SurrealDB 4.0.1 at 21:53:22 UTC; independently verified**.
Target: the existing Analysis SurrealDB schema, using the configured
`analysis/main` target and owner-controlled SurrealKit connection. Source:
`2ff4065e1`, canonical file
`modules/Probata/probata/sql/surreal/analysis-main/database/schema/02_functions.surql`.

## Scope and exact definitions

The only affected object is `fn::sbr_party`. The full current deployed
definition was read using `RETURN (INFO FOR DB).functions.sbr_party;`.
It exactly equals the isolated server-normalized definition
[expected-before.txt](expected-before.txt) (544 characters; a live read-only
equality assertion returned true). The committed source inserts one
explicit-star caller-ID predicate and returns the final ten digits as +1 NANP
only if the complete dial string matches. No other function or table is part
of the leaf. The old public synthetic input `*678105550101` resolves to
`678105550101` in production; ordinary `+18105550101` resolves correctly.

| Artifact | SHA-256 |
|---|---|
| [apply.surql](apply.surql) | `a854c61fb52f4221b5fca31fedf2aed3407ce99c3beb0e0721ba9a8e52266be9` |
| [rollback.surql](rollback.surql) | `0c405ac28adc5a605deb75ca9baa9d838734724a73236ae9097c60aa81b8b1c7` |
| [expected-before.txt](expected-before.txt) | `00b926ad57da9a4f714e3b9e619e9888fac7b09870f61f58e734d21cbecd6ff0` |
| [expected-after.txt](expected-after.txt) | `6605534dc5993619afd8f5fc0b9994d9f1c92bd127a992935a4f83ee4dcec871` |
| [rollout-steps.fragment.toml](rollout-steps.fragment.toml) | `ddc7ed5fd8e86d72ed016f30572f9beb2e5a1302c5fb6f1185d06c1394f64c15` |

## Reviewed rollout steps

The [fragment](rollout-steps.fragment.toml) supplies eight exact pinned
SurrealKit `run_sql`/`assert_sql` steps for the operator's currently reviewed
manifest. Start checks the entire prior definition and old synthetic
behavior, applies the single-function overwrite, then asserts the complete
new definition and synthetic result. Rollback overwrites the old exact
definition and verifies both definition and behavior. Only the two DDL
statements mutate a schema definition; no data mutation/backfill is included.

This is a **fragment, not a registered rollout**. The deployment owner must
incorporate it into the reviewed current-chain SurrealKit manifest with actual
source/target schema hashes and snapshots. Do not invent hashes, run
`sync` or `rollout up`, or apply a frozen full copy of
`schema/02_functions.surql`: the dry-run identified unrelated drift in
functions/indexes. Do not mark unrelated definitions/file drift as applied
because one function changed. Keep a truthful leaf-specific receipt and the
other migration scopes separate. Run `rollout lint` on the composed manifest
before applying. Reversibility is **definition only**: rollback does not
change rows written under either rule.

This follows [SurrealKit 1.0.0-rc.2 rollout documentation](https://github.com/surrealdb/surrealkit/blob/v1.0.0-rc.2/README.md#rollouts)
and the pinned [manifest action implementation](https://github.com/surrealdb/surrealkit/blob/v1.0.0-rc.2/crates/surrealkit/src/rollout.rs):
whole-file planned expansion, inline run_sql/one-value assert_sql,
explicit rollback. We intentionally do not generate a broad desired-state
plan or edit the live rollout catalog.

## Exact-version fixture receipt

Official SurrealDB **4.0.1**, embedded `mem://` only in an isolated existing
devbox test process, no listener/credentials/production records. Tests at
2026-12-24 21:34–21:36 UTC:

- [fixture.surql](fixture.surql): five assertions passed. Old and new
  literal vectors, canonical identifier equality with explicit caller-ID dial
  string, bare 67 remaining distinct, and rollback old vectors. Fixture INFO
  readback showed old definition restored byte-for-byte. Inputs include
  plain ten-digit, US1/+1, explicit *67 and *671, punctuation, nonbreaking
  space, international, short, malformed/group and RCS examples.
- [manifest-fixture.surql](manifest-fixture.surql): all six actual
  `assert_sql` expressions of the eight-step fragment passed after executing
  the exact two leaf overwrites. The expected normalized definitions were
  captured from this exact server version.
- Production performed only INFO and synthetic literal checks (no DDL,
  reads of original messages, or row changes). Old definition equality
  was true.

**Never execute either complete fixture against a live database.** They
deliberately test both forward and rollback; the first also defines helper
functions in memory. Live operator uses only the reviewed start/rollback
fragment or the exact leaf SQL under that process.

## Worker activation dependency

The Go fix normalizes explicit *67 before SQLite conversation grouping, but
`fillRawRow` intentionally copies the original XML address and MMS addresses
to SurrealDB unchanged. The worker calls `fn::normalize_run`, which uses
`fn::raw_to_message`; this function reads original sender/recipient addresses
and calls `fn::sbr_who` → `fn::sbr_identifier` → `fn::sbr_party`. Therefore
the worker binary can deploy independently, but affected new SMS/MMS import
or normalization must wait for this leaf to be verified. Otherwise grouping
is corrected but raw sender/recipient identity may still resolve incorrectly.

Additional callers include `fn::alias_norm`, `fn::resolve_any`,
`fn::sbr_addr`, `fn::run_device_owner` and `fn::sbr_join_parties`.
The explicit valid-NANP test is narrow; already stored bare 67 variants are
not inferred to be equivalent. Existing identifiers, raw evidence/H2,
message records, relations, and case data are not rewritten by the definition
overwrite. Historical caller-ID grouping corrections in the viewer are
separate. Do not reprocess an old source/version or rebuild old normalized
records automatically as part of this rollout.
## Formal staged rollout (added 21:41 UTC)

The reviewed lexical target is the baseline; the isolated lexical planning
project was copied and **only** the `fn::sbr_party` definition was replaced.
The installed SurrealKit 1.0.0-rc.3 offline dry-run reported exactly one
modified file and exactly one modified entity, no adds/removes. It generated
a formal manifest and snapshots; its forward expansion was narrowed to the
single frozen function, not the entire schema file. The checked old/new
definition and literal assertions and exact rollback remain in the manifest.

- Rollout ID: `20261224213956__sbr_party_explicit_nanp_caller_id`.
- Source lexical hash:
  `e147205edf752bd48eb60d8e3ffae582d70da51c4fa72144eb85ddb7afd0767c`.
- Target schema hash:
  `0233e32d6cd473dafbd9f03379b6bef9e0cc62cc0103bfa4c6d0459c2b3f47f7`.
- Formal [manifest](../../../modules/Probata/probata/sql/surreal/analysis-main/database/rollouts/20261224213956__sbr_party_explicit_nanp_caller_id.toml)
  SHA-256 / targeted lint checksum:
  `3d88f12d168c76635fdbebfec36810930bf361cecad55c0cf97a636dbf7d6300`.
- The formal forward file is the exact single-function `apply.surql`
  digest above, frozen under the manifest's `schema/02_functions.surql`
  path. This is **not** the full canonical schema file.

The frozen forward artifact rather than a run_sql-only expansion is
intentional: rc.3 treats a manifest without frozen files as a legacy plan
against the entire current schema. A frozen leaf records only the parsed
function delta in the catalog and preserves ordering enforcement. The
rollback remains the exact reviewed old definition as run_sql.

Targeted `rollout lint` passed; a second offline dry-run in this isolated
leaf-only project reported no extra changes. Structural snapshot comparison
against the lexical snapshot confirmed zero added/deleted entities and
only one changed statement hash (`fn::sbr_party`). The containing file
hash metadata necessarily changed for other definitions in that same file,
not their statements. The verified actual manifest SQL and digest-checked
frozen artifact were executed against official SurrealDB 4.0.1 embedded
memory: all six assertions passed, including rollback exact definition and
synthetic literals. No production execution was attempted.

**Production ordering requirement.** Start this exact manifest only after the
lexical rollout completes all eight native full-text indexes and their
readiness assertions and the deployment owner verifies ordering. The
subsequent vector rollout must chain from the leaf target above. Do not
reconcile unrelated live drift, run a broad plan, or execute a whole-file
definition overwrite.

## Production receipt (2026-12-24 21:53 UTC)

The owner-approved exact manifest was staged in the existing platform API
container with the verified SurrealKit 1.0.0-rc.3 binary. The lexical
predecessor's final manifest `e01e70bbfc9a31bfa84f3c7a1f59ced4978a08409cb994b6e4dacf46faa2ca52`
was copied with all eight digest-verified frozen files. Its ledger and index
readiness had completed at 21:52:05.353826813Z; an independent status read
confirmed all 24 lexical start steps and compatibility level 4. The leaf's
source hash matched the lexical target; its original approved manifest and
frozen SQL hashes were unchanged and passed targeted lint again.

- Live leaf precondition: exact old definition equality and 14-value synthetic
  vector both returned true independently. No prior leaf ledger record existed.
- `rollout start` exited 0 with all five start steps completed. The only
  forward schema statement was the frozen `fn::sbr_party` overwrite.
- Standalone live readback of the new definition and 14-value vector both
  returned true, after the start step had committed.
- `rollout complete` exited 0. Final ledger status was `completed` at
  **2026-12-24T21:53:22.699548552Z** (start 21:52:52.014241116Z), with all
  five expected completed steps, target hash `0233e32d6cd473dafbd9f03379b6bef9e0cc62cc0103bfa4c6d0459c2b3f47f7`.
- Existing platform API container remained running/healthy on independent
  Docker health readback. No broader schema sync, raw record mutation,
  backfill, or case-data reads were performed; no rollback was needed.

The next vector rollout must chain from this exact completed leaf. Worker
binary deployment and any authorized processing/replay remain distinct
operations; this receipt establishes the database function is ready.