# Hetzner ARM service offload · 2026-12-21

Session: `01a29788-b1a1-7ee2-b9d5-53f87d746b37` (Studio owner chat, migration agent)

[TASK-348](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-348)

## DEAD

No services retired. The production Coolify build does not enable the in-place resource migration action. The new ARM application took over the production route and the old application now serves as a stopped rollback resource.

## PIVOTED

Traefik's `ClientIP` rule inside Docker saw the bridge address because the incoming Tailnet traffic was source-NATed. The live ARM origin binds on the Tailscale address. Its host firewall admits only the control peer on that exact port before Docker NAT. The control HTTPS entry point retains the portal hostname and Logto callback.

## RULINGS

Matt said “Have an agent migrate the services. And migrating so that we can free up space on the other main server.” His December 20 approval of the new ARM and Intel capacity lives in Engram `conv_ZTw4pbq7D8eCGxV2pawZB`, message 17. Intel remains dedicated to builds.

## UNCOMMITTED

The deployment uses the exact published revision `e6c693b697c81177c794170d52cf4906dd8d148f`. Coolify variables and the host-specific ingress policy belong to the deployed environment. The shared checkout contains other sessions' changes.

## BLOCKED ON OWNER

LiteLLM is staged as an ARM image. A later move needs an approved private path to its current PostgreSQL instance and coordination with active inference. Production PostgreSQL currently listens on a loopback host bind and the ContextForge provider uses a control-host Docker alias. No new PostgreSQL route or inference cutover was made.

## Verified portal move

- ARM Coolify application `t38df1dkbgxspvgxi8xauqsw`, deployment `a5zbrxe5reynppk2xxktzajc`, runs native image `sha256:7b638a87f018ef3218a4a59e5f42d8253ab0eb404d44581ba4254bb893c6c560`. Its shipped `dist` and `public` content matched the control application’s mounted release. The live ARM container reached the private gateway over HTTPS and received an authenticated Dragonfly `PONG`.
- The [production portal](https://contextforge-ui.int.mitechconsult.com/app/llm/providers) returned HTTP 200. Its session endpoint reported SSO enabled and the login action redirected to Logto. ARM application logs recorded the requests through the production hostname. The original portal application `achyguaie6vcbekauqvkmvle` was then stopped through Coolify and the page returned 200 from both hosts. A signed-in browser session was unavailable for verification.
- Control reached the ARM origin at `100.116.177.17:13000`. A workstation request timed out, and the scoped `propria_portal_origin` rule counted the dropped packets. The enabled unit `propria-portal-origin.service` applies `/etc/propria/portal-origin.nft` on ARM before Docker starts.
- The control portal container used 37.42 MiB just before it stopped. Control available RAM measured 2,466 MiB immediately before and 2,673 MiB just after the stop. Free root space measured 35,488,534,528 and 35,496,054,784 bytes respectively. Those are shared-host readings. The old image was retained for rollback and has 3.852 MB of unique layers.
- LiteLLM pulled as `arm64` at the production OCI index digest `sha256:83ead050a8e93842f3468a6cad3c43a0abb267915cdc84a0db8354cfd42dfd7c`. The pull finished at 10:39:24 UTC. No ARM LiteLLM application has been started.

## Resume or roll back

The [portal deployment guide](../../modules/Probata/probata/deploy/docker/contextforge-web-ui/README.md) documents the runtime variables. The original control route is `/root/propria-task-348-portal/control-route.original.yaml` on control. The stopped Coolify application retains revision `67f831973596a8692db3632bac31211f96d2d50e` and the original image `sha256:12663948eb209eaeb116f0cd36ff495561df87d28aae77eabc7b8e772507c52a`. Start it through Coolify before restoring the saved route. Verify the provider page and Logto redirect through the existing hostname, then stop the ARM application if the rollback is serving.

For a later LiteLLM cutover, resolve the approved reachability to `propria-auth-pg:5432` and the `litellm:4000` consumer before deploying. Preserve the existing inference route while the active analysis run uses it.
