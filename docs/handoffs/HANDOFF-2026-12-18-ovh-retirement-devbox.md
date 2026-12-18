# OVH retirement and Coolify adoptions · December 18, 2026

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f

## DEAD

- The OVH App Coolify forwarding helper and its original IONOS controller route. Both OVH hosts are retired as deployment targets. See [DEAD-PIVOTED](../DEAD-PIVOTED.md).

## PIVOTED

- Git-backed Coolify on Linode owns Devbox, Marmot, Spacedrive, Legal Work Desk and the Temporal UI. Court Filing System is on Hetzner, where the Coolify controller and ContextForge already run.

## RULINGS

- The owner retired both OVH hosts for current implementation and directed the Devbox and Marmot corrections. The verbatim request is in Engram conversation `conv_Nnk4x59HO_aD_WnM1XJlS`. Deployments used Git-backed Coolify. Placement kept the runtime and catalog data together on Linode.

## UNCOMMITTED

- These deployment recipes, source changes and receipts are pushed to the main branch. Any unrelated edits in the shared workstation checkout were left in place.

## BLOCKED ON OWNER

- None for the verified cutovers. Historical host data and rollback copies are retained.

## Where it stands

- The [OVH exit audit](../planning/2026-12-18-ovh-retirement.md) records the app IDs, inputs, output checks, route proofs and failed baselines. [Connections](../CONNECTIONS.md) has the current entrypoints.
- Coolify's existing private DNS and Tailscale Service each returned the real managed Filestash app from Hetzner. The old loopback forwarding container stopped. The old hosts were drained of 33 stale advertisements plus their migrated production service claims.
- Devbox [recipe](https://github.com/Cursedpotential/propria/commit/6972a9f58e3aad7a04529f5b45372d07709f2483). All four relays, the Vault mount, the installed package layer and the persistent output copy were verified. Both named Agent Workers jobs completed and returned the expected results. The earlier Codex attempts tracked Hetzner LiteLLM OOM kills. The verified release uses the private image captured on Linode. A clean build from the Git recipe remains unverified.
- Marmot used its existing Linode PostgreSQL and authenticated catalog search passed. The catalog was empty. [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330).
- Spacedrive's protected UI and RPC readback passed with the same eight saved source identities. Existing provider listing and Holdings catalog failures remain on [TASK-67](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-67). Fresh interactive owner sign-in was not exercised.
- Court preserved its drafts, private document route and existing public MCP. The real named MCP returned the official PC 556 fillable form fields. Recheck the existing exact peer in the Court private handler after a ContextForge replacement.
- Legal preserved its private workspace and evidence catalog. Signed owner identity, native API docs, Office discovery and an editor asset passed. There were no persisted Work Documents for a save test. [TASK-293](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293).
- Temporal's two private aliases returned both namespaces and the same real workflow as a direct server read. The obsolete dashboard and empty-input OVH archive job stopped. [COMP-194](https://app.stele-ai.dev/p/propria-bhian/nodes/COMP-194).

## Resumption

- Use [TASK-299](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-299) for the typed placement, raw-preview and Legal records handlers in the single Platform API. The old OVH port refuses connections and the legacy URL on Workbench is a false 200 returning its SPA. The real wrappers return 503. The existing active assignment owns the contract repairs.
- Use [TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308) for infrastructure receipts and final rollback reference. Retire historical copies only after their authoritative destinations and actual consumers are established.
