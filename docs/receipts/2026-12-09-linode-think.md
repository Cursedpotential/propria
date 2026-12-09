# Think restoration on Linode — December 9, 2026

[Stele TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308) · [Machine-readable evidence](2026-12-09-linode-think.json)

## Restored application

The current Think MCP application was moved from OVH-app to the existing Linode. Its exact source image is `propria-think:23baf472a2d9`, SHA-256 `4002813706b78b933fc46838553b0b497063748bb2441206aa7b286bc0aa8fe1`. One container, `propria-think-think-1`, uses a 512 MiB memory limit and the existing shared Docker network. No additional database or public listener was introduced.

The supported Coolify stop removed the source container before the final state copy. Source volumes and configuration remain preserved. The 36.9 MB current state, 32.1 MB read-only legacy state, and all three existing credential files passed a full rsync checksum comparison. The embedded Tailscale state was preserved, so the original private `svc:think` identity and endpoint remain in use.

An earlier 3,891,239-byte target staging copy had no container users. It was preserved at `/data/probata/migration-20261209/think/preexisting-target-think` before the current authoritative source was restored. It was not merged or deleted.

## Shared database dependencies

The current source's 8471 and 8479 listeners both belonged to the same SurrealDB process. Core verified that the restored instance contains `think/workspace` and `unified_thinking/research`. Only the two endpoint settings changed:

| Setting | Source | Linode |
| --- | --- | --- |
| THINK_HOSTED_URL | ws://100.91.190.107:8479 | ws://surreal-analysis:8000 |
| SURREAL_URL | ws://100.91.190.107:8471/rpc | ws://surreal-analysis:8000/rpc |

Namespaces, databases, application credentials, scopes, saved graph IDs and the upstream MCP credential were preserved.

## Actual read acceptance

At 19:33:32 UTC, the normal private endpoint `https://think.tilapia-skilift.ts.net/mcp` rejected an unauthenticated request with 401. The unchanged original credential passed initialize and discovery: server `think`3.0.1, 25 tools. Authenticated reads returned two hosted graphs and six run graphs.

The owner's existing saved run `dbbc8cd85e44410b9e704b2362065123` read successfully with its four entries and two edges. No graph was created, edited or exported for testing. The restored container was running with zero restarts. Private full responses remain on the server; the committed receipt contains only counts, IDs and status evidence.

The public ContextForge DNS approval gate is separate and unchanged. This receipt verifies the restored native private backend, not a completed public gateway cutover.

## Post-reboot verification

At 20:29:45 UTC, the same private endpoint and original credential passed again after booting kernel 7.0.0-44: unauthenticated 401, initialize 200, 25 tools, two hosted graphs, six run graphs and the saved four-entry/two-edge run. The container remained running with zero restarts. The machine-readable receipt retains the original restoration evidence and adds this post-reboot acceptance.
