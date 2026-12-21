# Live MCP feature and fleet audit

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-21 ET

## DEAD

Retain the current decisions in [DEAD-PIVOTED](../DEAD-PIVOTED.md). The gateway still lists Custom Runtime and Holdings Personal/read/write registrations. This audit did not retire routes or change the Holdings-as-search-scope design.

## PIVOTED

None.

## RULINGS

No new owner decisions. Use [TASK-346](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-346) and [TASK-307](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-307) for current Think scope. Engram receipt: `conv_ZZ42y0UAF8jKYvoCiNhZh`. Exact December 20 feature conversation was not identified in Engram or accessible chat history. Current-thread requirements and the [December 19 implementation handoff](../../modules/think/docs/handoffs/HANDOFF-2026-12-19-think-346-pass2-opencode.md) were used to identify features.

## UNCOMMITTED

This audit adds this handoff. No deployment or runtime configuration changed. Unrelated edits in the shared checkout are outside this audit.

## BLOCKED ON OWNER

No owner action for these failures. Sign-in acceptance across all Antigravity connections and ChatGPT workflows was not established.

## Objective and evidenced state

Verify real operations using the installed MCP connectors and signed-in app. Where installed operations failed, check the existing private process as a diagnostic. The private checks used the existing configured service credentials.

- **SurrealDB connector** — Code Mode queries read the live target namespace/database on Analysis (`analysis/main`), Docs (`probata/docs`), and Cloud (`main/main`). In Cloud, created `mcp_deployment_receipt:surreal_connector_audit_20261221_bbf2c9a6b` and separately selected marker `surreal-cloud-connector-audit-2026-12-21`. No Analysis write was run. The graph profile catalog returned graph operations. Specialist/library file lookup returned 10 matches. Agent Memory `recall` failed with MCP `-32603`. A read-only query draft failed with LiteLLM HTTP 400. [ChatGPT graph app](https://chatgpt.com/mcp-app/asdk_app_6b22d25b27c481919faa517ba78af498/surreal-workspace-open-workspace) first showed “App unavailable,” then opened on retry with four Analysis nodes and three links, then showed “App unavailable” again during a node inspection. A graph edit was not verified.
- **Unified Thinking** — [Signed-in saved run check](https://chatgpt.com/c/6b28e9fc-c7d8-83ea-a0bd-f730862ba995) and independent managed checkpoint readback from this deployment cover run `05fec18e9d3643f5ad4362ad133dac22`, checkpoint `c0c3cd5a842e498ea07fc5d1d5c607b4`. Live Code Mode discovery returned orchestration, ultrathink, multi-perspective, constructive dissent, auxiliary assist, and command listing. The listing returned all eleven selected slash commands. These catalogs are feature discovery. Method-by-method and append-to-export acceptance remain open. An actual auxiliary call returned `disabled` and listed the unset configuration requirements.
- **Installed operations** — Court Filing searched for MC 01, fetched the official Supreme Court PDF, and inspected fillable fields. Coolify listed six registered servers. Drive Triage listed two accounts, while its index-status attempt failed. Filestash listed seven root items. People Discovery's browse handler returned an app-only result envelope. The library call failed and an actual source-to-Studio workflow was not verified.
- **Failures** — Platform Search returned HTTP 502 in both `platform` and `external` scopes. No Holdings result was opened. Docstore search, Agent Workers health/recent, File Toolkit repair catalog, and ContextForge connections returned connector errors. ContextForge health separately returned version 1.1.3 and skill discovery returned the installed catalog. Direct runtime probes using the existing credentials also timed out within a 22-second operation envelope for Docstore search, File Toolkit repair catalog, Agent Workers health, and ContextForge connections. Geospatial Intelligence returned a real Dawarich deployment, then failed to connect with `FileNotFoundError`.
- **Coverage** — Seafile was held out of acceptance while being rebuilt. The audit did not establish all ChatGPT app actions, client sign-ins, or full app-by-app workflow acceptance. No routing, certificates, keys, or app installations changed.

The runtime resolved the private ContextForge hostname. Direct requests from inside that same runtime timed out on the private health listener and File Toolkit initialization. Docstore initialization succeeded in one repeat while its search remained unverified. This isolates a failure before client-side OAuth for at least one request. The cause of the intermittent connection remains unconfirmed.

## Resumption

Trace ContextForge virtual-server and provider calls from the private runtime with phase-level timings. Verify fixes through the affected installed operations and signed-in launchers. Keep the Surreal Cloud marker available as write/readback evidence. Verify an Analysis graph edit using a dedicated record and run the Think method and export acceptance against the exact feature conversation once identified.

## Owner scope correction and follow-up verification

The active review is SurrealDB and Geospatial Intelligence. Court Filing, Docstore, File Toolkit and Agent Workers are deferred. Shared search is being rebuilt. See [the current priorities](../URGENT-TODO.md#mcp-acceptance-priorities--2026-12-21) and [TASK-341](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-341).

- SurrealDB's Cloud verification record still returned the exact marker through the installed Code Mode tool. The installed workspace action returned `Unknown tool: open-workspace` for the same Cloud target. The private service listed three tools and returned the Cloud launch payload for its published tool `surreal-workspace-open-workspace`. The short hyphenated name failed on that same service. The ChatGPT app again displayed Analysis before the frame disappeared with “App unavailable.” The name mismatch is confirmed on the installed action. Its relationship to each browser failure remains unverified.
- The original Geo release brief and the owner's rebuild decisions were recovered from Engram `conv_5oZwYLZjXVj80EoTpMJA8`. The hosted version 1.0.3 lists six entry points, 19 reference files and 21 operations. A single live Code Mode composition opened all six skills. The Geo launch action returned the catalog, CRS and database design references returned text, a WGS84 to EPSG:3857 projection ran through pyproj 3.8.0, and a signed-nanosecond clock comparison returned the expected 200 ms across the minute boundary.
- The original 68-file v2 donor archive is broader than the live file catalog. The source contains standalone Google Timeline conversion, hardened DuckDB extraction and tile-generation scripts, plus references absent as standalone paths from the hosted catalog. Some capabilities could be represented by merged references or separate project-owned adapters. Their equivalence and live access were not established. Geo acceptance requires the owner’s skills, references and executable logic for rebuilding the database. Dawarich and retired database connections are outside this check.

No runtime, routing, or database changes were made in the follow-up.
