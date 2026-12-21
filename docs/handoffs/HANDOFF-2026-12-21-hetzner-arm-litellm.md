# Hetzner ARM LiteLLM cutover · 2026-12-21

[TASK-348](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-348)

## DEAD

The control LiteLLM application `y7bgst53rcllcz4yvzgpqlkz` stopped after the existing inference windows drained and the source showed zero established app sockets. Keep it and the local source configuration for rollback. Its last serving deployment was `fqoflkmsc0foykk2vqaz24pr` at `6bc61418134a71ee780e34e861012076ee8fdd36`.

## PIVOTED

Use the existing Tailscale mesh between control and ARM. The existing tailnet HTTPS service `litellm.tilapia-skilift.ts.net` still terminates on control and forwards to control loopback. A pinned HAProxy TCP relay now owns that loopback listener and the `litellm:4000` alias on the existing `probata` Docker network. ARM restricts its application origin to control. The control database socket proxies to the original PostgreSQL loopback endpoint and accepts traffic only from ARM on `tailscale0`. The PostgreSQL data stayed on control.

## RULINGS

Matt approved “Approve the private tunnel and finish the move” and asked to use the existing Tailscale service addresses where possible. Both relay legs use the existing mesh without an additional VPN or SSH tunnel. Existing caller addresses and credentials remain valid. The control and ARM firewall rules drop unrelated peers before Docker NAT.

## UNCOMMITTED

The ARM service definition is on `codex/task-348-litellm-arm` at `16e01783ad5879af10327e1c1b1a0c50475883bf`. Host-local deployment settings and credential files stay on the deployed hosts. Other checkout changes were left in place.

## BLOCKED ON OWNER

None for the migration. A successful upstream completion was unavailable during the cutover checks. The pre-cutover free OpenRouter route returned 401 from both hosts, and the NVIDIA embedding route returned 410 from both. It remains possible to exercise a currently working upstream model when one is identified.

## Live verification

- Coolify application `jvlmoripwsywlv0cnwl3mlzu` finished deployment `z5hb8jfsea15hfwr9eycm3h3` and reports healthy on ARM. The running container uses native image `sha256:83ead050a8e93842f3468a6cad3c43a0abb267915cdc84a0db8354cfd42dfd7c`. The host startup script matched byte-for-byte. PostgreSQL-backed reads returned the same five stored key IDs and the model catalog contained the same 893 IDs before switching.
- At 15:58:34 UTC the control relay started. After cutover the live ContextForge container received HTTP 200 and 893 entries from its existing local Docker alias. Both the original control loopback and Tailscale HTTPS service returned HTTP 200 for the 893 model IDs and five stored keys. A workstation connection to the ARM origin timed out and incremented the peer-deny rule. A workstation connection to the PostgreSQL relay was denied. ARM reached the original database.
- The displaced control container used 545.2 MiB and the control relay used 10.78 MiB at measurement. Control available RAM measured 3,242 MiB before and 4,041 MiB after on the shared host. Root free space measured 65,706,401,792 bytes before and 65,680,728,064 bytes after. Images were retained, including the old LiteLLM artifact. ARM LiteLLM measured 1.063 GiB before the cutover.

## Operations and rollback

The control host holds the relay manifest and config at `/etc/propria/litellm-relay/`. Its image pin is `haproxy@sha256:b0277d2d1dd31051fc74fe5f81b3ed1c9df10046b43a5ec3cf7eb3ce1e7a7d62`. Docker reports the relay is running with restart policy `unless-stopped`. The control `propria-litellm-db.socket` is enabled and requires its scoped firewall service. The ARM `propria-litellm-arm-origin.service` is enabled before Docker.

If rollback is needed, drain inference, stop the control HAProxy relay with its Compose file, and redeploy the retained LiteLLM source through Coolify. Use the original verified Git revision and image digest. Verify both the existing Docker alias and tailnet hostname, including the stored-key read. Once the source serves, stop the ARM application through Coolify. The source database never changes.
