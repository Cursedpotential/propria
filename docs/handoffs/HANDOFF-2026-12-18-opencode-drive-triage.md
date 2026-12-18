# Hosted OpenCode MCPs and SalemNet classification

Session: Engram `conv_xXp2MX2A1xYtDHvbsfbSA`  
December 18, 2026 · [TASK-343](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-343)

## Verified

The existing Linode server reports OpenCode 1.19.5 through its authenticated API. The operator entrypoint is [OpenCode](https://opencode.int.mitechconsult.com/). Its headless profile has project configuration discovery disabled and reads the installed [MCP profile](../../modules/Probata/probata/deploy/devbox/remote-worker/opencode/mcp-profile.json) from the managed worker configuration. The setup and endpoint references are in [DRIVE-TRIAGE.md](../../modules/Probata/probata/deploy/devbox/remote-worker/opencode/DRIVE-TRIAGE.md).

Drive Triage verified both Salem85 and the owner-requested SalemNet account with their existing grants. Nemotron Lightning ran a real `drive_triage_list_accounts` call in OpenCode session `ses_d76fe8da9ffeU3xK4LFuwQobFC`. The existing regular chat model remains governed by the platform's [inference policy](HANDOFF-2026-12-17-platform-litellm-routing.md).

The supervised `propria-salemnet-drive-classification.service` job is running. At the latest checkpoint it indexed 180 document records and classified 30. The job uses filenames, paths and types to label selected document formats. The runner persists exact Drive IDs, source versions and model session IDs. Earlier readback reopened 20 saved records and confirmed 20 unique IDs. Program bytes matched the runner published in [99dd4a2a4](https://github.com/Cursedpotential/propria/commit/99dd4a2a4b412119ffe5001e56ae65763ab75a34).

## Next

The running OpenCode server loads Stele, Engram, the Propria SurrealDB workspace, ContextForge and Coolify. All five report `needs_auth`; the owner was given the OpenCode consent entrypoint. Recheck them after sign-in. Follow the running job to its final checkpoint. Resume the same private work directory and batch state if the unit stops.
