**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Intake — retained Platform interfaces

Read [Consignatio](../AGENTS.md), then the [retained Platform interfaces contract](docs/contracts/platform-interfaces.md). Consult PRP-002/003 and the selected native/Brain contracts through the shared specification index only when relevant.

Studio owns detection, membership, adoption and placement. Holdings owns external discovery and access. Retain the actual Intake backend in backend/src/casebible_index and relevant source reader, native processing, attachment and workspace interfaces. Do not create an independent filesystem organizer, competing catalog or duplicate extraction pipeline. Preserve exact adopted package/version pins, full native fields, source occurrences and original-reader fidelity. Use existing Go/Temporal workflow and PostgreSQL operational receipts. No automatic evidence promotion or mandatory record SHA.

Use scoped executable contracts, current API registrations and nearest applicable AGENTS.md. Preserve browser/server and worker authorization, source/proposal/annotation separation, stable record IDs and windowed UI. Never expose privileged credentials in renderers. Do not treat demo or mock as live proof. Test on VPS; coordinate TASK-20/21/22/27/35 and existing Holdings owners. Historical planning is explicit audit input only, not active instructions.
