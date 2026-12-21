# Workbench search in the current view

Session: 01a22d7b-ddf9-7e92-aa5f-d2c962b8573b  
Engram: `conv_aMAJkTHI_cN6H1_TF6VZZ`

## DEAD

The Workbench Search button no longer needs to replace the current view. Existing links and bookmarks to the full Search page still work.

## PIVOTED

Desktop Workbench uses the existing Search interface in a dialog. Studio starts in Holdings and the rest of Workbench starts in All sources. Both allow changing the scope. See [the search and storage contract](../specifications/PRP-003_Data_Knowledge_and_Storage.md#5-catalog-holdings-and-duckdb).

## RULINGS

Holdings is the pre-intake scope of the shared search API. The file tree reads live storage through the existing Filestash connection. Search reads the published projections and reopens through the owning reader. Marmot catalogs technical assets and lineage.

## UNCOMMITTED

Unrelated shared checkout changes were preserved.

## BLOCKED ON OWNER

No owner decision is required for the Workbench interface. Broader corpus indexing and connector coverage remain open under [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330).

## Release and verification

- Workbench main changes `5fe0c3cb9`, `60f571145` and `01a39f292`. Exact release `7ce817c5c12963ee9c2ad7f21dec01e79326c295` applies the UI change to the original Studio release `734248103d45819b31792169eb969e322533532f`. The first rollout (`3bhqn95ab0apxm8sda9gvs4z`) mounted the dialog only under the older desktop routing shell. The latest release mounts it at the router root.
- Coolify rollout `vmwdty4wpzbhirurjph6y5aw`. Exact production compiler inputs and TypeScript checks passed. Scoped lint had zero errors and two existing React Fast Refresh warnings before the root change.
- The signed-in Workbench browser opened the dialog in Studio, defaulted to Holdings, found `README.md` and displayed its exact original link. A ranged read of that link returned bytes 0–63 of the 14,854-byte file. Closing restored the same Salemnet location and keyboard focus. Activity opened the same dialog with All sources selected. Switching to Ingested records returned a real SurrealDB message match, and Open record returned the exact record JSON.
- The shared API reported Holdings, the Elasticsearch Cell vault route, and the SurrealDB record route as available when combined under All sources. Coverage was partial. Current ingested-record support reports message bodies.
- The live Marmot PostgreSQL database contained eight technical assets. See [the registration evidence](HANDOFF-2026-12-18-platform-records-and-search.md). SurrealDB's private PGWire port remains configured. The [connector readback](HANDOFF-2026-12-17-hetzner-pgwire-vault-worker.md) verified enumeration and recorded incompatible PostgreSQL plugin catalog queries.

## Resumption

Use the existing [coverage and publishing plan](../planning/TASK-330-unified-search-and-marmot-20261216.md). Establish real inventory and exact source reopening for unpublished Holdings files and extend the eligible ingested records. Verify results by scope. Independent Marmot connector work remains a metadata concern.
