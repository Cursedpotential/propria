# Backend task prompts

Use the global kickoff in PROMPTS.md. Paths below are repository-relative; choose the authorized checkout before editing. New filenames are proposed integration destinations, not existing capabilities.

## P0

```text
Read GOTCHAS.md A1/A2/A6/B1/B3 and PHASES.backend.md P0. Inspect existing
ContainerStudio/pyproject.toml, engine/go.mod, server/studio/mount.py and actual VPS
service/config references. Own only a new bounded runtime verification receipt under
docs/planning/unity-duckdb-surreal-buildkit-20261104/receipts/ and any narrowly scoped
dependency correction demonstrated necessary. Do not silently add a new service.
Baseline commands: from ContainerStudio, python -m pytest -q tests/test_ai_chat_detector.py
tests/test_detector_audit_fixes.py; from modules/engine, go test ./placement.
Use the existing configured server API/client for the authorized Unity/B2 probe;
record the exact reproducible command with secrets omitted. Do not invent an RPC URL.
Exit criterion: Worker reads one selected source version and independently reads a
committed Unity-registered table batch using the actual VPS/B2 configuration; exact
versions and source revision recorded.
```

## B1

```text
Read GOTCHAS.md S1/A3/A4/A6/A8/A9. Own ContainerStudio/src/propria_containerkit/
catalog_unity.py (new), focused catalog.py/api.py changes, and meaningful reader/
coverage tests in ContainerStudio/tests/test_catalog_unity.py (new). Reuse reassembly,
InventoryRow, DiscoveryReport and existing provider detectors. Inspect actual
find_name_prefix and scan callers; adding an unused adapter does not complete this.
Run existing detector tests and the new integration/coverage tests. Run one real
authorized export through the selected reader and read the findings back.
Exit criterion: Existing detector/reassembly code runs from Unity-backed inventory
for one bounded export; every observed occurrence is classified or explicitly
unresolved, with complete coverage reported honestly.
```

## B2

```text
Read GOTCHAS.md S2/S3/S5/A4/A5/B2. Own the necessary native parser/adapter changes in
server/tools/parsers/ai_chat and server/tools/_chatminer_adapter.py, new
server/intake/catalog_ingest/normalization.py and publication.py, and Go integration
under modules/engine/catalogingest. Keep backend host/queue ownership unchanged.
Implement streaming, message/version/occurrence identity, branch/part preservation,
attachment-reference status, serialized publication and commit reconciliation.
Add focused fidelity/replay tests against the real parser and authorized stores.
Commands: from Probata/probata run python -m pytest -q tests/test_catalog_ingest_normalization.py
(new); from modules/engine run go test ./catalogingest ./placement.
Exit criterion: One selected export publishes a durable batch with native-to-normalized
loss accounting, branches/parts, exact source pointers, and missing attachments
preserved; replay does not duplicate logical records.
```

## B3

```text
Read GOTCHAS.md S2/S3/A6/A7/B1. Own server/intake/catalog_ingest/projection.py (new),
server/studio/catalog_ingest.py (new operation routes) and the minimal current API
composition changes required by CONTRACT.md. Reuse the verified Surreal SDK and
namespace contract. Do not merge the old LangChain runtime or require embeddings.
Add tests/test_catalog_ingest_projection.py with actual bounded projection/readback
and interruption coverage. Run it with python -m pytest -q from Probata/probata.
Coordinate with F1 using the public contract, not backend internals.
Exit criterion: Surreal reads back the published messages/relationships, resumes an
interrupted projection, and returns an exact resolvable original reference for a
selected message.
```

## B4

```text
Read GOTCHAS.md S1/S4/A6/B2/B3. Own the narrow catalog authority adapter in
modules/engine/placement, focused workflow/service changes, and
server/intake/catalog_ingest/placement_plan.py. Retain resolve/copy/verify/finalize.
Use the actual approved casevault/containers layout. Guard membership and source
versions; handle different-byte destination collisions without overwriting. No
permanent deletion or automatic old-source cleanup is authorized by this kit.
Commands: from modules/engine run go test ./placement; from Probata/probata run
python -m pytest -q tests/test_catalog_ingest_placement.py (new). Execute only the
concrete authorized placement operation and independently read the destination.
Exit criterion: One reviewed whole-container plan completes copy/verify/location
publication/readback with stable IDs and explicit collision/stale-source behavior.
```

## B5

```text
Read GOTCHAS.md S1/S3/A8/A9. First inventory all si readers/writers and exact runtime
owners; record an explicit file/consumer allowlist in a cutover receipt before edits.
Own only that allowlist and a reversible reader-selection change. Carry legacy IDs,
source versions, observation dates and uncertainty into Unity. Do not relabel old
processing as fresh. Reconcile count differences and sample source-version links.
Run each affected module's existing checks and record exact parity/readback queries.
Do not claim an unreviewed broad consumer search is an executable cutover plan.
Exit criterion: Source inventory and consumer parity are reconciled, Unity is the
selected source authority, old si IDs resolve, and rollback does not lose source or
annotation data.
```
