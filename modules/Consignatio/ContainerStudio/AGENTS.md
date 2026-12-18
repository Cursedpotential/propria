**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Cell Studio — agent entry point

Read [Consignatio](../AGENTS.md), then the [adoption and placement contract](docs/contracts/adoption-and-placement.md). Load shared PRP-002/003/005 only for relevant scope.

Own bounded detection and preview, deterministic cell identity, revisioned membership, explicit owner adoption and one approved placement. Preserve whole files/dependency sets, original names/paths and occurrence/version pins. Do not extract message bodies or chunks at discovery, split originals, or schedule processing merely on adoption. Use Holdings for external inventory/access, existing shared Platform API and existing Go/Temporal processing.

Discover exact membership/manifest/placement/detector source under src/propria_containerkit; read applicable schema, web and tests only when needed. Use current executable definitions, not a separate schema. Preserve worker/browser authorization, approval/digest and idempotency. Test on VPS; coordinate TASK-20/19/27 and Holdings lanes. Archives are audit-only.
