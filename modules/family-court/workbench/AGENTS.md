**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Family Court Workbench — scoped agent entry point

Read [parent guide](../AGENTS.md), then [local architecture](docs/ARCHITECTURE.md) for sidecar/webview changes. Discover the precise component or API contract instead of loading all module docs.

Preserve the loopback sidecar, explicit shared-store configuration, scoped authorization and no secrets in the frontend. No silent local production-store fallback. Reconcile actual shared Reference/Analysis access against PRP-003 and TASK-38; retain existing local UI state only where its ownership is valid. Do not modify another module's contracts without loading its scoped guide. Run applicable checks on the VPS devbox. No legal filing or evidence promotion by implication.
