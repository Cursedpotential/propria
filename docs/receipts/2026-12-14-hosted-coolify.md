# Hosted Coolify operator verification

Use [Coolify (Logto)](https://coolify.mcp.mitechconsult.com/mcp) for operations and [the dashboard](https://coolify.int.mitechconsult.com/) for interactive management. The [connection directory](../CONNECTIONS.md) contains server, application, database and MCP addresses.

## What runs where

The Hetzner controller manages `propria-coolify-mcp-hetzner` (`bxztsxwx5bspyhp7frz9gznn`) from [the Git-backed definition](https://github.com/Cursedpotential/propria-plugins/blob/0f3d1aba9f7307ada8a065461d7bbe2b50ffaf14/plugins/coolify-write/compose.hosted.yaml). Deployment `szeopkk9zserss3luy8luc5y` finished at `0f3d1aba9f7307ada8a065461d7bbe2b50ffaf14` and reached healthy status. Packaging followed in [a8105457](https://github.com/Cursedpotential/propria-plugins/commit/a81054575436dba2040f32942381cf24aab5ce66).

The original ContextForge virtual server `e0bc95b5e93148e785154c350fc72830` joins two upstreams. The native gateway `coolify-native` holds a dedicated read-only credential. The hosted operator uses the management credential for CLI and typed API operations. The terminal credential stays separate. Linux Coolify CLI 1.11.0 is installed at `/usr/local/bin/coolify` in the hosted application. Each command gets its own temporary CLI context. No workstation CLI session is required.

The full virtual server advertised 50 native read operations and 48 hosted tools. The installed Codex package selects eight initial tools, including describe, execute and the operator skill. Describe listed 45 typed operations. Code mode supports named calls, assignments and indexing. Other clients can expose the full server catalog.

## Live readbacks

- The named endpoint listed servers and infrastructure. The CLI changed the hosted app description and a separate API read confirmed the saved value.
- After ChatGPT refreshed Coolify (Logto), the connected tool set returned the operator skill, operation catalog and server list. A single hosted program read application status with both the CLI and API. The same connector triggered [the actual Dawarich deployment](2026-12-14-dawarich-host.md) and subsequently confirmed healthy status through both interfaces.
- Codex installed Coolify 1.6.0, ContextForge 0.3.0, SurrealDB 1.1.0 and Filestash Storage 1.0.0. The four manifests and 16 skill files matched the published source after newline normalization. Both SurrealDB connections returned database information.
- The separate older ChatGPT Coolify RW entry failed catalog discovery. It is superseded by Coolify (Logto). The retired OVH Coolify MCP and MemSearch containers are stopped and their two named service handlers are absent. Existing data was retained. Search now lists the two Docstore operations. Family Court stays disabled.
- [Storage tools](2026-12-14-storage-filestash.md) and [Drive and desktop readbacks](2026-12-14-filestash-drives.md) cover the separate Filestash connections. The current session no longer lists the two storage tool namespaces after refresh. The named MCP endpoints were verified independently.
- [Legal Work Desk](2026-12-14-legal-workdesk-host.md) rendered the dashboard and review route. Its legacy matter client still expects a missing API. The Office editor advertises the previous hostname. The two remaining application-level checks are independent of dashboard DNS.

The route check passed 40 of 41 active expectations from both Hetzner and Linode. The retained Temporal UI returned 503. Native Temporal remains the deployed scheduler under the [minimal restoration decision](../decisions/2026-12-09-minimal-linode-restoration.md).
