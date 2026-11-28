# SurrealDB consolidation deployment recipe — 2026-10-21

Byline: Codex · GPT-6 · 2026-10-21. Source preparation for the owner-authorized
three-instance consolidation; runtime migration and acceptance belong to the
parent operational lane. This document is not a deployment or data-parity receipt.

The retained `surreal-case` runs the same `surrealdb/surrealdb:v3.2.4` image and
`rocksdb:/data/case.db` on `/data/probata/volumes/surreal-consolidated:/data`.
Populate this new target by cold-copying the stopped native case volume,
preserving ownership, existing case records, database access definitions and
JWT signing keys. All three original native volumes remain physically intact
for rollback. Case, memory, documentation and Intake retain their existing
namespace/database identities and writer authority; sharing the physical engine
does not merge those responsibilities or grant cross-database access.

The case Compose definition adds host ports 8472 and 8473 as aliases for the same
container port 8000. Every mapping uses `${BIND_IP:-127.0.0.1}`; production must
retain `BIND_IP=100.91.190.107`. Existing Tailscale services and client URLs can
continue forwarding to their current ports. The MCP allowlist includes
`surreal.tilapia-skilift.ts.net`, `surreal-case.tilapia-skilift.ts.net`,
`surreal-docs.tilapia-skilift.ts.net`, `surreal-intake.tilapia-skilift.ts.net`,
the tailnet IP, and both loopback names. An existing Coolify
`SURREAL_MCP_ALLOWED_HOSTS` override must be expanded to the same set; the Compose
default cannot override a value already present in Coolify.

The six RocksDB memory settings are copied exactly from `deploy/surreal-docs.yaml`.
The former 2 GiB/1.5 CPU cgroup limits are removed because the docs definition
records an `available_parallelism=1` vector-ingest deadlock under those limits.
The docs exchange bind remains `/data/probata/exchange/surreal-docs:/exchange`;
preserve its existing contents and permissions. The external `probata` network,
case command, root credentials, restart policy and healthcheck stay in place.
Coolify continues to add its own managed application network.

## Cutover sequence owned by the operational lane

1. Record exact application configuration, image/commit pins, environment key
   names, namespace/database inventory, access definitions and backup hashes for
   all three instances. Preserve secrets only in their current private storage.
   Verify final exports and an independent restore before importing production.
2. Quiesce relevant writers and take the final export/count/definition readback.
   Stop all three instances through Coolify before copying native data. Preserve
   cold copies of all three native volumes, then copy the original case volume
   to the new `/data/probata/volumes/surreal-consolidated` target, preserving
   ownership and `case.db`. With the managed case instance still stopped, use
   an isolated temporary loopback helper on that copied target to import
   documentation, Intake and retained restore-drill databases under their
   original names. Do not overwrite a colliding database without comparing it.
   Preserve unrelated namespaces and empty database identities according to the
   migration receipt. Verify imported hashes/counts and native case JWT login,
   then stop the helper before the managed case instance opens the target.
   Never let two processes open the same RocksDB directory simultaneously.
3. Disable auto-deploy for old `surreal-docs` application
   `r13ehbwuw3xji8x9mibeypp0` and old `surreal-intake` resource
   `av9iykza3zdq7s9uwa3cmoss`; record readback of the effective trigger settings.
   Verify they remain stopped and host ports 8472/8473 are free. Their
   original Compose definitions, credentials, storage and backups stay intact.
   Prevent manual or webhook deployment of those retired resources after cutover;
   their definitions intentionally retain the old ports for rollback.
4. Configure retained case application `qkcbapa8ozh4ynda2u69055z` to the reviewed
   source commit on `Cursedpotential/propria`, base directory
   `/modules/Probata/probata`, Compose `/deploy/surreal-case.yaml`, and watch path
   `modules/Probata/probata/deploy/surreal-case.yaml`. Preserve the full existing
   environment and managed networks. Ensure the allowlist override and exchange
   directory above are correct, then deploy through Coolify.
5. Verify version/health and authenticated access on all three ports and existing
   Tailscale hostnames. Compare the complete pre/post namespace/database inventory,
   schema/functions/access definitions and per-table counts. Exercise Docstore,
   case/JWT login, agent memory and Intake using their existing client paths.
   Port aliases do not translate credentials: independently provision equivalent
   scoped access for migrated clients, or update their private configuration to
   authorized retained-instance credentials. Never assume old root passwords work.
6. Resume writers only after parity and real client read/write checks pass. Record
   exact deployed commit, backup/restore receipts, inventories, client checks,
   stopped old resources and disabled deployment triggers in the runtime receipt.

## Rollback

Quiesce writers first and preserve fresh exports from the consolidated instance;
all three original volumes stop receiving writes before the cold copy. Compare and reconcile any
new writes before sending clients back to them. Use Coolify to redeploy the
retained case from its recorded prior commit/configuration (8471 only), verify
8472/8473 are free, and start the preserved old docs and Intake resources using
their original definitions and credentials. Verify authentication, inventories,
counts and real client paths before resuming writers. Do not copy a stale native
volume over the retained case data and do not delete any old volume, export or
backup. A rollback that ignores writes since cutover would lose updates.

## Source verification and limits

The sanitized Coolify case read on 2026-10-21 matched the existing repository
command, image, original native data bind, 8471 mapping, healthcheck and `probata` network.
It had no separate JWT environment key; the operational parent confirmed native
database access definitions/signing keys must be retained. The installed
SurrealDB deployment guide records `svc:surreal` and the `surreal` hostname;
the parent also supplied the `surreal-case` hostname, so both are preserved.
Related Docstore retrieval and memsearch were consulted; their older physical
separation descriptions precede this explicit consolidation authorization.
Static configuration checks establish source consistency only. No live Coolify
deployment is performed by this source-preparation lane.
