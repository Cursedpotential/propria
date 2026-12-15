# DNS migration and service readbacks

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f

[Results and open dependencies](../receipts/2026-12-14-dns-cutover.md) · [TASK-293](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293) · [DOC-319](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319) · Engram `conv_tGs8Tm1hwmtgx3xSgzI2n`

- **DEAD** — Retired client entries and stopped deployments were left inactive.
- **PIVOTED** — The Devbox alias exposes authenticated A2A only. Agent Workers serves MCP.
- **RULINGS** — Follow DOC-319 and the private Filestash restriction. ContextForge upgrade remains with TASK-294.
- **UNCOMMITTED** — Live provider records and workstation settings are outside Git. Remote main contains the scoped commits. The shared checkout remains behind and other edits were preserved.
- **BLOCKED ON OWNER** — No approval required to continue diagnosing. A new Temporal UI would change the December 9 scope. Native LiteLLM dashboard acceptance needs its own authenticated session.

The objective is to migrate every service to the agreed names and test actual operations. Both hosts passed 41 of 42 route checks. Keep TASK-293 open. Resume with the B2 catalog read failure, the retired OpenList dependency and trusted identity at Workbench. Recheck the two OVH records and remaining clients before retiring working compatibility paths. Repeat the live route script and application reads after each repair.
