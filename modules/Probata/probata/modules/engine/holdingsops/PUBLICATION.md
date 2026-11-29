# Holdings publication composition

This source extends the producer contract introduced at `450232d1`. It reuses the existing Go starter, Temporal worker, operational PostgreSQL pool and task queue. It publishes verified provider events through the existing ELT service; it never executes provider effects.

## Runtime boundary

The starter's optional `HOLDINGS_OPERATIONS_CONFIG_FILE` descriptor supplies a fixed owner, producer, admitted roots, expected existing database role, exact direct peers, a dedicated producer credential reference and an explicit dispatch-owner selection. An unset descriptor leaves the API unmounted. Invalid enabled configuration fails startup. Exactly one existing starter instance owns the recovery scans. The normal existing tsnet HTTPS service is required; the legacy plain listener is rejected.

The worker's optional `HOLDINGS_PUBLICATION_CONFIG_FILE` descriptor supplies fixed authorities, the expected database role, a verified HTTPS publisher origin and its separate publisher credential reference. Only the worker reads that publication credential. Workflow history carries bounded operation/event references and no credentials or file bytes. These descriptors are trusted deployment configuration, never caller-selected fields.

The new source does not configure either descriptor or apply migration `0101`. The provider evidence extension and its migration are separate additions. Existing provider writers remain separate until their coordinated interception and journal composition are activated.

## Publication and recovery

The publication activity reloads committed events, normalizes exact event bytes, then saves normalization, catalog import and Tantivy projection as distinct immutable checkpoints. A verified intermediate effect may publish before the overall operation finishes. A failed or lost publication reply is recovered from saved phases; it cannot authorize another physical provider operation.

The recovery dispatcher uses separate fair UUID keyset cursors for pending dispatch and pending publication. A blocked operation advances the relevant cursor, so later operations can progress. A page-level storage or context failure retains the page cursor. A dispatch acknowledgment cannot clear a newer producer update.

Temporal terminal-state inspection reads the exact described run without following a replacement run. A retained prior dispatch/publication receipt blocks automatic restart when Temporal history is unavailable. Explicit recovery must reconcile that prior execution. There remains an ambiguity if a start was accepted but both its response and its local checkpoint were lost, followed by cancellation and expiry of external history; this source does not infer that no workflow ever ran.

Remote publication uses verified HTTPS with no proxies or redirects. The generic client has a separately explicit literal-loopback HTTP exception; the intended cross-runtime composition uses HTTPS. The normal worker bootstrap rejects a non-HTTPS publisher origin.

## Executed source verification

The exact VPS source overlay passed on November 29, 2026 at 07:28:59 UTC using the existing cached Go 1.26.6 toolchain, read-only offline module resolution, CGO and the existing `fts5` build tag. Each of `holdingsops`, `postgres`, `runtimeapi`, `profferworker` and the starter compiled. Five focused producer contract groups passed, including seven copy-proof rejection cases.

The canonical source, original starter/worker files, and dependency manifests remained unchanged during the overlay run. The seven added files in this publication are the exact VPS-formatted bytes. This verifies source/type compatibility and those selected contract cases. It does not establish migration application, PostgreSQL transaction behavior, deployed service composition, Temporal dispatch, provider writes or live cross-app acceptance.
