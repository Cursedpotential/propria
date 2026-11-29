# Surreal ContextForge wiring

## DEAD

The retired Keycloak and OAuth bridge paths stay retired.

## PIVOTED

The existing Coolify runtime serves both private Surreal transports. Each target has one team-restricted read/write connection in ContextForge. The IBM ContextForge reference lives in the existing Dev Docs virtual server.

## RULINGS

The owner approved `tag:docker` for the three private Tailscale services, the database-level Editor, and the Agent Memory read/write key. Logto remains the owner sign-in. ContextForge uses separate vendor credentials for the two upstreams.

## UNCOMMITTED

No uncommitted release files remain in the isolated release worktree. The original shared checkout was left in place with its existing changes and the matching release edits. The temporary Agent Memory proxy file was moved out of the live proxy directory and retained as a backup after the committed Compose routes loaded.

## BLOCKED ON OWNER

None for the requested read/write verification. The Agent Memory vendor returned HTTP 500 from its direct query path and a tool error from `recall`. `remember` and exact `inspect` both worked. An interactive `msalem85` sign-in was not part of the machine-identity proof.

## Live evidence

- Deployed [commit `c717ad677`](https://github.com/Cursedpotential/propria/commit/c717ad677cdbf5cc2a1d4c830568786832f47067) to the existing applications using manual Coolify deployments `zbrdotzh9d8hnwhmjqqsvj4g` (MCP runtime) and `r6msq2zuklsjobqjs5b0xds6` (ContextForge). Both reached finished at that commit. ContextForge was read back as healthy.
- Hosted SurrealDB `a-bridge2-far` uses a dedicated `propria_contextforge` Editor at `main/main`. The transport signs that account in via the vendor WebSocket RPC and passes the short-lived database token to the vendor's native MCP. ContextForge virtual server `a23fe9af556c4f19841c67b55f2a7cf5` has 13 native tools. `surreal-cloud-db-query` created `mcp_deployment_receipt:propria_cf_cutover_20261128` in an isolated receipt table and returned the exact stored row on a separate SELECT. [Public MCP route](https://mcp.mitechconsult.com/surreal-cloud-db/mcp)
- Agent Memory `rustic-panther` uses its own service principal and key with `memory:read` and `memory:write`. ContextForge virtual server `73e159b542594f47828a373a9c53bf39` has six tools. `remember` persisted `CF-SURREAL-20261128-JUNIPER` and a separate `inspect` read the exact fact back from `entity:deployment/propria-contextforge-verification-20261128`. `forget` requires a separate vendor permission and is absent from the virtual server membership. [Public MCP route](https://mcp.mitechconsult.com/surreal-agent-memory/mcp)
- The two public routes advertised their exact resource URLs and the Logto issuer. Both rejected anonymous MCP initialization. The exact records still read back through ContextForge after the temporary setup login was revoked and the temporary vendor credential copies were removed.
- All three private Tailscale addresses were verified from ContextForge. Dev Docs retains its prior seven tools and the added IBM reference search and read tools. The existing Docstore connector returned a real search result and Storage RW returned a real stat for `/exchange` after the release.
- Coordination is recorded in Engram `conv_vwg745xc4mms409-TpoDc` and [Stele TASK-35](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-35). The wider Logto task stays open.
