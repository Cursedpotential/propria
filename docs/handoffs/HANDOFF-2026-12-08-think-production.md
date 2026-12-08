# Think production handoff

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f

Date: 2026-12-08

[TASK-307](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-307) tracks the hosted Think workflow.

- **Rulings:** Use the existing Coolify management context `ionos` for service operations. The separate `coolify_tty-Feb` context is for terminal operations. Its denial of a management read did not reflect the management token's permissions. Both documented host aliases authenticated with their configured keys.
- **Dead and pivoted:** The existing `unified-thinking-mcp` service now runs the Go Think implementation. The old execution volume remains attached read-only. Its previous Compose definition is preserved in a root-only backup on the VPS.
- **Uncommitted:** Operational credentials, embedded graph data, and Docker/Tailscale state are held on the deployment host.
- **Open:** OAuth onboarding for plugin clients. The existing Think alias accepts an authenticated ContextForge owner session. Anonymous requests return 401 and OAuth protected-resource metadata returns 404. Logto client onboarding was not changed.

The production image is `propria-think:178310814`, built on `ovh-app` from commit `178310814c08b040dda490010c7c07447a95b951`, with digest `sha256:d53dc68bd7626db45b864728117dc49aa7482fb7b944b9396d725dfe9b0a8543`. Source and build validation are in [Think](../../modules/think/README.md). The hostname fix validates the Tailscale Service name and rejects unrelated hosts. The approved private listener is `svc:think`.

The owner-private gateway `8c6f65b984844ec0aae5c7b151bb787a` restored the existing virtual server ID `0b1f3fa3a6604cc39189b852e6ef313f`. An authenticated request through the [existing Think MCP alias](https://mcp.mitechconsult.com/think/mcp) discovered all 20 tools, loaded an original method, created and read a graph, wrote and read a real bundled document, recorded an evidence-linked observation, resumed a checkpoint, and wrote and recalled a memory. Verification graph `00e95f6ac0ce48209ff694861fbfbd60` contains the bundled material used in the check.
