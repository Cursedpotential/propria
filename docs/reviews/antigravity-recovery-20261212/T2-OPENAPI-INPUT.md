# Captured production OpenAPI input support

Agent: `recover_t1`, GPT-6.2-Sol. December 12, 2026. Scope: the two existing frontend generator entry points; no local Node execution or generated-file edits by the agent.

## Agent final report, verbatim

Both Workbench generators now accept a captured OpenAPI JSON document through `PLATFORM_OPENAPI_FILE`. The TypeScript generator passes the file to the official CLI, and the Zod generator loads it into its existing pipeline. When both environment variables are set, the file takes precedence. When only `VITE_API_URL` is set, both generators continue to use the API URL. [TypeScript generator](E:/AI_Workspace/Projects/Propria/modules/Probata/probata/modules/workbench/web/scripts/gen-api-types.mjs), [Zod generator](E:/AI_Workspace/Projects/Propria/modules/Probata/probata/modules/workbench/web/scripts/gen-api-schemas.mjs), [OpenAPI TypeScript CLI documentation](https://github.com/openapi-ts/openapi-typescript/blob/main/docs/cli.md)

The scoped diff check passed. Generation and verification against the deployed API snapshot are pending.

## Subsequent parent execution

Both generators subsequently passed in the existing VPS devbox using the actual authenticated production snapshot. The [parent receipt](../../../modules/Probata/probata/docs/receipts/2026-12-12-task310-openapi.md) records the exact snapshot and final acceptance frontier. This report preserves the agent's source-stage statement; it does not claim that source review alone was production acceptance.