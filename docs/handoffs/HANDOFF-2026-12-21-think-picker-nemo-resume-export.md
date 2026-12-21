# Unified Thinking picker, Nemo, resume and export

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-21
Stele: TASK-307, TASK-346

> Then finish Unified Thinking. Fix the damn method picker, wire Nemo through LiteLLM/NIM, and actually test in ChatGPT that it picks and uses the right methods, resumes a run, and exports it. Use the improvements we discussed.

- **DEAD** · No service retired.
- **PIVOTED** · The picker uses the embedded method manifest on open. The live `think_methods` operation still serves the same manifest to agents.
- **RULINGS** · One hosted Think plugin, with advanced operations and the command library behind Code Mode. Runs use embedded SurrealKV. Explicit exports use hosted Think graph storage.
- **UNCOMMITTED** · No Think release files remain outside the published commits for this change.
- **BLOCKED ON OWNER** · No owner action required for this acceptance run.

## Observed on the deployed connector

- In signed-in ChatGPT, searching the Methods picker for Graph Thinking opened the run editor with the chosen method. In a separate [decision run](https://chatgpt.com/c/6b2942e8-8800-83ea-8c2d-fe48abdd85e1) without a named method, ChatGPT chose Graph Thinking, compared release options, confirmed 30 core methods through the live tools, and saved checkpoint `2590073453fd4700a5fac30a4762e822` on run `49889da786f1477a9e8c1325bcdf4782`.
- A [fresh ChatGPT chat](https://chatgpt.com/c/6b2944bb-6ab8-83ea-b4bf-ce4461130741) resumed that checkpoint after a runtime deployment, exported it, and reopened the hosted result. The installed connector independently read snapshot `d7fa7376f75f594edbb0320faae8dd6c9cd6b22d5cc349f86a89b02b41288e6f`, including its source run link, 12 entries and 11 relationships.
- Live auxiliary inference went through internal LiteLLM and NVIDIA NIM. `nvidia/nemotron-3-ultra-550b-a55b` remains primary and returned `DEGRADED function cannot be invoked`. `nvidia/nemotron-3.5-lightning-30b-a3b` completed the review as fallback, with `fallback_used: true` in independent installed-connector output.

- In the [installed ChatGPT app](https://chatgpt.com/mcp-app/asdk_app_6b188c6cfa408191868fa21da3b78c3c/think-private-upstream-graph-open), `/sequential` selected Plan, with ReAct and sequential orchestration on. Starting the run and recording a follow-up step succeeded. Independent readback of `9ed0b0cead67494ebdb5083a40084c11` found both entries recorded as `plan`, linked in order, and three saved subtasks. The same deployed connector reopened the existing hosted export after the final rollout.

## Release references

- Propria `8b9d52e0cbdd6331c615e515db9c187187a9188b` bundled the method manifest, preserved explicit choices, improved latest-run resume, and enabled auxiliary key-file handling. `9573f9bbe5e1d99076e482436f4a74ebde5fd6f4` applied shortcut arguments to the editor. `b5de8b86ba312a7e38a45f5e20edc3d3ac2c0a01` corrected the malformed sequential preset. `52e515b72b69aab28f29f6b2dee1a5e42165ffc3` aligned the MCP run input with the app and existing storage contract.
- The runtime deployment is pinned to `propria-plugins` `9e82b18af208c86c1949da8882010dab75feb0f4`. Final Coolify deployment `8pwr4wqxxhqeidxajkxk4b2u` reused the existing hosted runtime and its existing LiteLLM key.
- The initial mounted binary replacement triggered automatic restarts because its ownership changed. Ownership was restored. Subsequent replacements preserved and verified the existing owner and mode, and retained the prior binary alongside the operation receipts.

## Remaining work

NIM Ultra reported a provider degradation during acceptance. The configured Lightning fallback served the request. Scope here was the ChatGPT picker, method execution, resume, export, and auxiliary route. Stele retains the broader Think and fleet task scopes.
