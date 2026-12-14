# Studio committed Container listing in Go

Session: 01a270b2-662b-7560-9fcb-d669f9132925

**DEAD** — Nothing retired in this increment.

**PIVOTED** — Live committed Container enumeration moved from the Python workspace reader to Go on Linode.

**RULINGS** — “Yes, as much of it should be Go native. As possible.” See [PRP-002 §1](../specifications/PRP-002_System_Architecture.md#1-architecture-in-one-view), [TASK-296](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-296), and Engram `conv_YtSD42c_3IyuYz9gci3fb`.

**UNCOMMITTED** — This increment is in Git. The shared checkout has separate edits in the Platform API contract, generated client and Studio mount entry point.

**BLOCKED ON OWNER** — None for the deployed listing. The remaining contract and route consolidation overlaps those edits and needs coordination with their active owners.

## Deployed and verified

- `15ef6193a` and `898fdad87` route the live Workbench listing, `/v1/studio/containers`, and the enumeration step of `/v1/cells` through one native Go operation. The existing Proffer worker uses the SurrealDB Go SDK over WebSocket RPC. The API calls the worker through its private Unix socket, with the socket directory mounted read-only on the API. Standalone Studio and other profiles without a configured socket still use their existing local reader. The mounted detail and `/v1/cells` item projection still execute Python.
- Both Linode apps ran `d995f5575b43a778e664b4f376b57d199a7ec950` for final readback. Proffer worker deployment `pt9crrlvheeql9xnefj6umd2`. Platform API deployment `hkgznesedb0oikfsrnhgkscr`. Direct socket and public HTTP comparisons matched the baseline for seven real Container heads, cursor pagination, and the terminal empty page. Both HTTP list routes still returned 422 for `limit=501`, the two `/v1/cells` projections matched, and the untrusted direct Workbench-path request returned 403. Hosted Sources rendered seven rows in Chromium. The Go devbox probe also recomputed the stored membership digests and counts from real entries for all seven heads without a cache write.
- The first Linode Compose attempt rejected an interpolated bind path. `898fdad87` uses literal bind paths and keeps the project variable for the runtime setting. Proffer startup also surfaced an inherited `formats.yaml` that conflicted with the binary's generated photo metadata route. `dd0156201` and `54efe59b2` package the exact registry in both runtime images and explicitly include it in their Docker build contexts. The worker loaded all 30 formats and resumed polling. Workbench's package-types endpoint returned `photo_metadata` for `media_image`.

## Remaining on TASK-296

The hosted Workbench listing still uses a path documented by the mounted Studio schema. The mounted schema serves 110 paths and the separate ContextForge Studio projection serves 15. The [Platform API specification](../specifications/platform-api.openapi.yaml) designates `/v1/cells` as the successor to `/v1/studio/containers`, but the current Cell response and Workbench's listing response are different. Coordinate the shared contract and client changes, preserve Workbench authorization and the ContextForge callers, and verify the callers on one published Platform contract before removing the obsolete paths. Native detail, membership and write operations and the durable agent migration remain open.
