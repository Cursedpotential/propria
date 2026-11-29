# Never-archived documentation inventory

Generated 2026-11-29, read-only. Scope: tracked doc files (.md/.mdx and report-type .txt/.html/.csv/.json/.tsv/.jsonl/.patch) not under docs/archive, not in identical.txt/edited.txt, not in forks/node_modules/vendored/to_be_deleted/_superseded/skills/plugins.
"linked from route?" = a route document (seed set: root AGENTS.md, docs/specifications/**, 2 decisions + README, DONORS, DEAD-PIVOTED, restructure workflow/dispatch/environment, HANDOFF-CONVENTION, module AGENTS.md, Probata INDEX/specifications/contracts) links the file (direct) or links a file that is linked (indirect, depth 2). "+dir" = the unit directory itself is linked.
"referenced by code?" = the unit path (or, for single files, the path/basename) appears as a string in tracked code/config (py/ts/go/sh/yml/json etc., 63 MB scanned). Path-string match only; indirect/runtime-computed references are not seen.
Last commit date is the newest commit touching any file in the unit. Many units show 2026-10-26 because of one bulk import/normalisation commit, not authorship date.

## Repo root and docs/ top level (individual files)

| path | files | last commit | linked from route? | referenced by code? | class | note |
|---|---|---|---|---|---|---|
| README.md | 1 | 2026-11-26 | direct(1/1) | yes | KEEP-CURRENT | living root/operational file |
| SURFACE-DESIGN-CONTRACT.md | 1 | 2026-11-05 | no | no | UNSURE | root contract doc (2026-09/10, accepted); referenced by code/README; not on 00_START_HERE route; content may predate restructure | 1 file(s) mention dead systems (xplorer) |
| SYSTEM-BOUNDARIES.md | 1 | 2026-10-26 | indirect(1/1) | yes | UNSURE | root contract doc (2026-09/10, accepted); referenced by code/README; not on 00_START_HERE route; content may predate restructure | 1 file(s) mention dead systems (weaviate) |
| docs/URGENT-TODO.md | 1 | 2026-11-29 | direct(1/1) | yes | KEEP-CURRENT | living root/operational file |

## Nested AGENTS.md / AGENT_MEMORY.md (individual)

| path | files | last commit | linked from route? | referenced by code? | class | note |
|---|---|---|---|---|---|---|
| modules/Consignatio/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Consignatio/ContainerStudio/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Consignatio/Intake/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Legal-desktop/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L46:agno, L64:portkey, L65:agno |
| modules/Legal-desktop/web/AGENTS.md | 1 | 2026-10-26 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/.duckdb/AGENTS.md | 1 | 2026-11-12 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L13:hash gate, L51:agno, L52:weaviate |
| modules/Probata/probata/deploy/AGENTS.md | 1 | 2026-11-12 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/deploy/docker/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/deploy/docker/n8n/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/docs/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L7:walks |
| modules/Probata/probata/docs/awaiting-verification/AGENTS.md | 1 | 2026-11-28 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/docs/reference/repair/reference/buildkit-v3/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/knowledge/AGENTS.md | 1 | 2026-11-12 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/modules/custom/llm_probe/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/modules/custom/llm_probe_ui/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/modules/engine/AGENTS.md | 1 | 2026-11-16 | direct(1/1) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/modules/workbench/AGENTS.md | 1 | 2026-11-28 | direct(1/1) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/modules/workbench/design-mockups/unified-operator-surface/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/modules/workbench/web/AGENTS.md | 1 | 2026-11-28 | indirect(1/1) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/AGENTS.md | 1 | 2026-11-28 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/AGENTS.md | 1 | 2026-11-16 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L16:xplorer, L41:xplorer |
| modules/Probata/probata/modules/workbench/web/src/components/agent-chat/AGENTS.md | 1 | 2026-11-22 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/scripts/docstore/AGENTS.md | 1 | 2026-11-25 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/server/AGENTS.md | 1 | 2026-11-12 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L16:agentos, L43:agentos |
| modules/Probata/probata/server/analysis/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/server/api/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/server/contracts/AGENTS.md | 1 | 2026-11-12 | direct(1/1) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L22:agno, L34:agno |
| modules/Probata/probata/server/core/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/server/evidence/AGENTS.md | 1 | 2026-11-25 | direct(1/1) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L19:custody-gate, L34:agno |
| modules/Probata/probata/server/geo/AGENTS.md | 1 | 2026-11-16 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/server/temporal/AGENTS.md | 1 | 2026-11-12 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/server/timeline/AGENTS.md | 1 | 2026-11-12 | direct(1/1) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L16:agno |
| modules/Probata/probata/server/tools/AGENTS.md | 1 | 2026-11-12 | direct(1/1) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L75:agno, L84:agno |
| modules/Probata/probata/server/tools/repair/AGENTS.md | 1 | 2026-10-26 | no | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) | DEAD-SYSTEM LINES: L86:walks, L88:walk |
| modules/Probata/probata/sql/AGENTS.md | 1 | 2026-11-12 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/Probata/probata/tests/AGENTS.md | 1 | 2026-11-12 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/family-court/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/family-court/workbench/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/tool-runner/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/vestigia-geodata_processor/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |
| modules/vestigia-geodata_processor/vestigia/AGENTS.md | 1 | 2026-11-28 | route(1/1 seed) | no | KEEP-CURRENT | module/nested AGENTS.md (living routing doc) |

## Nested README.md in modules (individual)

| path | files | last commit | linked from route? | referenced by code? | class | note |
|---|---|---|---|---|---|---|
| modules/Consignatio/ContainerStudio/README.md | 1 | 2026-11-20 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (superindex) |
| modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/ai_chat/README.md | 1 | 2026-11-16 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/facebook_meta/README.md | 1 | 2026-11-16 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/generic_phone_messages/README.md | 1 | 2026-11-16 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/generic_unknown/README.md | 1 | 2026-11-16 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/google_takeout/README.md | 1 | 2026-11-16 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/sms_backup/README.md | 1 | 2026-11-19 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/ContainerStudio/src/propria_containerkit/providers/snapchat/README.md | 1 | 2026-11-16 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/Intake/README.md | 1 | 2026-11-28 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/Intake/backend/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (superindex,walk) |
| modules/Consignatio/Intake/backend/deploy/surreal-backup/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/Intake/backend/migrations/surreal/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/Intake/backend/sample_docs/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/Intake/evidanceio/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/casebible/casebible-coordination/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agno,neo4j) |
| modules/Consignatio/casebible/catalog_reconcile/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/casebible/r2-b2-migration-codex/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Consignatio/docs/receipts/lake-publish-20260927/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Consignatio/docs/receipts/lake-publish-20261004/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Consignatio/docs/wiki/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | docs README |
| modules/Legal-desktop/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agno) |
| modules/Legal-desktop/docs/planning/2026-09-13-advocatio-reconciliation/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Legal-desktop/resources/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/README.md | 1 | 2026-11-25 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agentos,agno,neo4j,portkey) |
| modules/Probata/probata/deploy/_retired/README.md | 1 | 2026-11-12 | no | no | ARCHIVE | README inside dated/retired docs folder | 1 file(s) mention dead systems (agno,neo4j) |
| modules/Probata/probata/deploy/devbox/remote-worker/README.md | 1 | 2026-11-12 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (authentik) |
| modules/Probata/probata/deploy/docker/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agentos,agno,neo4j,portkey) |
| modules/Probata/probata/deploy/docker/contextforge/README.md | 1 | 2026-11-27 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/docker/gateway/portkey/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agno,neo4j,portkey) |
| modules/Probata/probata/deploy/docker/librechat/README.md | 1 | 2026-11-14 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (superindex) |
| modules/Probata/probata/deploy/docker/n8n/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agno) |
| modules/Probata/probata/deploy/docker/n8n/workflows/proffer/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/docker/parser-activity-runtime/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/docker/proffer-starter/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/docker/proffer-worker/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/docker/progress-board/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/duckdb-elt/holdings/README.md | 1 | 2026-11-28 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/filestash/README.md | 1 | 2026-11-29 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/kasm/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/keycloak-cimd/README.md | 1 | 2026-11-24 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (keycloak) |
| modules/Probata/probata/deploy/litellm-model-gateway/README.md | 1 | 2026-11-12 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/portal/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (authentik) |
| modules/Probata/probata/deploy/spacedrive/README.md | 1 | 2026-11-28 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/deploy/temporal/README.md | 1 | 2026-11-25 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agentos,agno,portkey) |
| modules/Probata/probata/deploy/worker-consolidation/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (superindex) |
| modules/Probata/probata/docs/adr/README.md | 1 | 2026-11-28 | no | no | UNSURE | docs README |
| modules/Probata/probata/docs/awaiting-verification/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/awaiting-verification/atomic-parse-driver-20260906/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/handoffs/2026-09-06-rename-followups/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/handoffs/evidence/u05-linux-preparation-20261026/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder | 1 file(s) mention dead systems (walks) |
| modules/Probata/probata/docs/handoffs/evidence/u05-linux-preparation-r2-20261026/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder | 1 file(s) mention dead systems (walks) |
| modules/Probata/probata/docs/pending-review/2026-09-12-docstore-persistence/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-12-handler-schema-reconcile/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-20-docstore-0.8.1-r1/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-20-guard-raw-generation/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-20-register-raw-format-subtype/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-21-derive-execution-path/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-26-docstore-0.8.1-r2/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-27-docstore-0.8.1-r5/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-28-docstore-0.8.1-r6/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/pending-review/2026-09-28-docstore-0.9.0-git-build/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder | 1 file(s) mention dead systems (walks) |
| modules/Probata/probata/docs/receipts/2026-09-27-librechat-mongo-transfer/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/receipts/2026-09-27-librechat-proof/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/receipts/2026-10-02-html-tool-bench/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/receipts/2026-10-02-kasm-proof/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder | 1 file(s) mention dead systems (authentik) |
| modules/Probata/probata/docs/receipts/2026-11-04-docstore-full-sync/README.md | 1 | 2026-11-04 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/docs/reference/repair/README.md | 1 | 2026-11-12 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/docs/reference/repair/reference/buildkit-v3/README.md | 1 | 2026-11-12 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/docs/rescued/2026-09-26-context-catalog-pivot-worktree/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder | 1 file(s) mention dead systems (portkey) |
| modules/Probata/probata/docs/reviews/2026-08-23-cross-repo-evidence-audit/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder | 1 file(s) mention dead systems (agno) |
| modules/Probata/probata/docs/reviews/2026-08-25-schema-audit/reconciliation-domains/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder | 1 file(s) mention dead systems (neo4j,walks,weaviate) |
| modules/Probata/probata/docs/schema/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/knowledge/personal_history/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (walks) |
| modules/Probata/probata/knowledge/relationship_timeline/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (walks) |
| modules/Probata/probata/modules/ConflictAnalysisApp/docs/README.md | 1 | 2026-11-04 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/custom/llm_probe_ui/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/custom/media-tools/README.md | 1 | 2026-11-12 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/engine/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (walk) |
| modules/Probata/probata/modules/engine/holdingsops/README.md | 1 | 2026-11-29 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/engine/parked/seal/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/workbench/api/README.md | 1 | 2026-11-25 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (authentik,portkey,walks,xplorer) |
| modules/Probata/probata/modules/workbench/design-mockups/README.md | 1 | 2026-11-05 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/workbench/design-mockups/evidence-operations-desk/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/workbench/design-mockups/modular-service-cockpit/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/workbench/design-mockups/temporal-case-atlas/README.md | 1 | 2026-11-15 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (walk) |
| modules/Probata/probata/modules/workbench/web/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/modules/workbench/web/public/brand/README.md | 1 | 2026-11-05 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/scripts/docstore/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/scripts/docstore/memory-schema-fallback/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/scripts/docstore/schema/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/scripts/docstore/schema/applied-2026-09-16-memory/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/scripts/memory_ab/README.md | 1 | 2026-11-04 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (walks) |
| modules/Probata/probata/scripts/surreal_kv_migrate/README.md | 1 | 2026-10-30 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/server/api/README.md | 1 | 2026-11-25 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agentos,agno,portkey,walk) |
| modules/Probata/probata/server/core/README.md | 1 | 2026-11-25 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agno) |
| modules/Probata/probata/server/evidence/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agno) |
| modules/Probata/probata/server/tools/visualizers/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/sql/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (agno) |
| modules/Probata/probata/sql/_stale/bootstrap-retired-20260907/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/sql/_stale/migrations-retired-20260907/README.md | 1 | 2026-10-26 | no | no | ARCHIVE | README inside dated/retired docs folder |
| modules/Probata/probata/sql/bootstrap/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/Probata/probata/workers/knowledge-reconciler/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code | 1 file(s) mention dead systems (authentik,superindex) |
| modules/Probata/probata_build_crew/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/family-court/README.md | 1 | 2026-11-12 | direct(1/1) | no | KEEP-CURRENT | route-linked README |
| modules/family-court/console/README.md | 1 | 2026-11-12 | no | yes | CODE-ADJACENT | README beside code |
| modules/family-court/console/src/content/custody-guide/README.md | 1 | 2026-11-12 | no | no | REFERENCE-MATERIAL | app content readme |
| modules/family-court/console/src/content/custody-guide/sources/README.md | 1 | 2026-11-12 | no | no | REFERENCE-MATERIAL | app content readme |
| modules/family-court/console/src/content/reference/README.md | 1 | 2026-11-12 | no | no | REFERENCE-MATERIAL | app content readme |
| modules/family-court/console/src/content/toolkit/README.md | 1 | 2026-11-12 | no | no | REFERENCE-MATERIAL | app content readme |
| modules/family-court/workbench/README.md | 1 | 2026-11-12 | no | no | CODE-ADJACENT | README beside code |
| modules/tool-runner/think-library/README.md | 1 | 2026-10-26 | no | no | CODE-ADJACENT | README beside code |
| modules/vestigia-geodata_processor/README.md | 1 | 2026-11-12 | direct(1/1) | no | KEEP-CURRENT | route-linked README |
| modules/vestigia-geodata_processor/vestigia/docs/adr/README.md | 1 | 2026-11-28 | no | no | UNSURE | docs README |

## Directories

| path | files | last commit | linked from route? | referenced by code? | class | note |
|---|---|---|---|---|---|---|
| design-contract | 3 | 2026-10-26 | no | yes | CODE-ADJACENT | design-contract package docs (live code package) | 2 file(s) mention dead systems (xplorer) |
| design-contract/examples | 1 | 2026-10-26 | no | no | CODE-ADJACENT | design-contract package docs (live code package) |
| docs/blueprint | 1 | 2026-11-28 | direct(1/1)+dir | yes | KEEP-CURRENT | linked directly from a route document |
| docs/decisions | 2 | 2026-11-28 | route(2/2 seed) | yes | KEEP-CURRENT | canonical route document | 1 file(s) mention dead systems (walks) |
| docs/design | 3 | 2026-11-28 | direct(1/3) | yes | KEEP-CURRENT | dated 2026-11-27+ active work (docstore publication / UI audit / MCP discovery / audit reconciliation); not on route |
| docs/handoffs/[>=2026-11-27] | 25 | 2026-11-29 | direct(4/25) | no | KEEP-CURRENT | handoff 2026-11-27 or later | 15 file(s) mention dead systems (agno,keycloak,superindex,walk,xplorer) |
| docs/planning | 2 | 2026-11-12 | direct(0/2)+dir | yes | ARCHIVE | dated or historical docs folder, not on route | 2 file(s) mention dead systems (agentos,agno,authentik,neo4j,portkey) |
| docs/planning/container-studio-20261101 | 1 | 2026-11-04 | no | no | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (superindex,walk) |
| docs/planning/container-studio-20261104 | 2 | 2026-11-04 | indirect(1/2) | yes | ARCHIVE | dated or historical docs folder, not on route | 2 file(s) mention dead systems (superindex) |
| docs/planning/donor-reconciliation-20261029 | 6 | 2026-11-03 | no | yes | ARCHIVE | dated or historical docs folder, not on route | 2 file(s) mention dead systems (portkey,xplorer) |
| docs/planning/intake-to-view-20261031 | 4 | 2026-11-04 | no | no | ARCHIVE | dated or historical docs folder, not on route | 3 file(s) mention dead systems (agno,authentik,hash gate,superindex,walk) |
| docs/planning/intermediate-intelligence-20261113 | 1 | 2026-11-15 | no | yes | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (superindex) |
| docs/planning/mcp-discovery-20261128 | 2 | 2026-11-29 | no | no | KEEP-CURRENT | dated 2026-11-27+ active work (docstore publication / UI audit / MCP discovery / audit reconciliation); not on route | 1 file(s) mention dead systems (keycloak,superindex) |
| docs/planning/workbench-rebuild-20261018 | 21 | 2026-11-01 | indirect(1/21) | no | ARCHIVE | dated or historical docs folder, not on route | 19 file(s) mention dead systems (custody gate,neo4j,walk,weaviate,xplorer) |
| docs/planning/worktree-completion-20261018 | 4 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 4 file(s) mention dead systems (authentik,neo4j,superindex,walk,weaviate) |
| docs/receipts | 14 | 2026-11-29 | direct(1/14) | yes | KEEP-CURRENT:11/ARCHIVE:3 | MIXED; 10 x dated 2026-11-27+ active work (docstore publication / UI aud; 3 x dated or historical docs folder, not on route; 1 x linked directly from a route document | 10 file(s) mention dead systems (agentos,agno,authentik,custody gate,hash gate) |
| docs/recovered | 8 | 2026-11-04 | no | yes | ARCHIVE | dated or historical docs folder, not on route | 4 file(s) mention dead systems (agentos,agno,authentik,hash gate,neo4j) |
| docs/reviews | 49 | 2026-11-29 | direct(1/49) | yes | KEEP-CURRENT | dated 2026-11-27+ active work (docstore publication / UI audit / MCP discovery / audit reconciliation); not on route | 1 file(s) mention dead systems (agno) |
| docs/specifications | 15 | 2026-11-29 | route(15/15 seed) | no | KEEP-CURRENT | canonical route document | 10 file(s) mention dead systems (custody gate,keycloak,superindex,walk,weaviate) |
| make-it-work | 3 | 2026-11-23 | indirect(2/3) | yes | UNSURE | MVP-20261122 spec/plan/execution; indirectly linked (depth 2), 2026-11-22 work | 2 file(s) mention dead systems (keycloak,superindex) |
| modules/Consignatio | 3 | 2026-11-15 | direct(0/3)+dir | yes | UNSURE | undated, not on route | 2 file(s) mention dead systems (agno,neo4j,walk,weaviate,xplorer) |
| modules/Consignatio/ContainerStudio/docs | 12 | 2026-11-28 | no | no | KEEP-CURRENT:11/ARCHIVE:1 | MIXED; 11 x top-level file of a module docs dir linked (dir-level) from ; 1 x dated handoff/receipt/report inside a dir-linked docs folder | 1 file(s) mention dead systems (authentik,keycloak,walk) |
| modules/Consignatio/ContainerStudio/docs/contracts | 1 | 2026-11-28 | direct(1/1) | no | KEEP-CURRENT | linked directly from a route document |
| modules/Consignatio/ContainerStudio/schemas | 1 | 2026-11-04 | no | no | CODE-ADJACENT | schema beside code |
| modules/Consignatio/Intake/backend/docs | 25 | 2026-11-28 | no | no | ARCHIVE:13/UNSURE:12 | MIXED; 13 x dated or historical docs folder, not on route; 12 x undated, not on route | 7 file(s) mention dead systems (neo4j,portkey,superindex,weaviate,xplorer) |
| modules/Consignatio/Intake/backend/docs/receipts | 1 | 2026-10-28 | no | no | ARCHIVE | dated or historical docs folder, not on route |
| modules/Consignatio/Intake/backend/docs/runbooks | 2 | 2026-11-23 | no | no | UNSURE | undated, not on route | 1 file(s) mention dead systems (superindex,weaviate) |
| modules/Consignatio/Intake/backend/tests/manual | 1 | 2026-10-28 | no | no | CODE-ADJACENT | beside code |
| modules/Consignatio/Intake/backend/third_party/surrealfs | 1 | 2026-10-28 | no | no | REFERENCE-MATERIAL | third-party license/notice text |
| modules/Consignatio/Intake/docs | 23 | 2026-11-28 | direct(0/23)+dir | yes | ARCHIVE:13/KEEP-CURRENT:10 | MIXED; 13 x dated handoff/receipt/report inside a dir-linked docs folder; 10 x top-level file of a module docs dir linked (dir-level) from  | 11 file(s) mention dead systems (agno,portkey,walks,weaviate,xplorer) |
| modules/Consignatio/Intake/docs/contracts | 1 | 2026-11-28 | direct(1/1) | no | KEEP-CURRENT | linked directly from a route document | 1 file(s) mention dead systems (superindex) |
| modules/Consignatio/Intake/docs/receipts | 3 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 3 file(s) mention dead systems (authentik,portkey,weaviate,xplorer) |
| modules/Consignatio/Intake/docs/transcripts | 2 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 2 file(s) mention dead systems (neo4j,weaviate,xplorer) |
| modules/Consignatio/Intake/evidanceio/pages | 1 | 2026-10-26 | no | no | CODE-ADJACENT | beside code |
| modules/Consignatio/casebible | 7 | 2026-10-26 | no | yes | ARCHIVE | casebible coordination board / migration receipts / compact summaries (Aug-Oct), superseded | 2 file(s) mention dead systems (agentos,agno,walk,weaviate,xplorer) |
| modules/Consignatio/casebible/casebible-coordination | 6 | 2026-10-26 | no | no | ARCHIVE | casebible coordination board / migration receipts / compact summaries (Aug-Oct), superseded | 5 file(s) mention dead systems (agentos,agno,neo4j,portkey,walk) |
| modules/Consignatio/casebible/casebible-coordination/specs | 20 | 2026-10-26 | no | no | ARCHIVE | casebible coordination board / migration receipts / compact summaries (Aug-Oct), superseded | 9 file(s) mention dead systems (agentos,agno,neo4j,walk) |
| modules/Consignatio/casebible/casebible-coordination/status | 4 | 2026-10-26 | no | no | ARCHIVE | casebible coordination board / migration receipts / compact summaries (Aug-Oct), superseded | 3 file(s) mention dead systems (agentos,agno,neo4j) |
| modules/Consignatio/casebible/r2-b2-migration-codex | 3 | 2026-10-26 | no | no | ARCHIVE | casebible coordination board / migration receipts / compact summaries (Aug-Oct), superseded | 1 file(s) mention dead systems (xplorer) |
| modules/Consignatio/casebible/r2-b2-migration-codex/remote-runtime | 2 | 2026-10-26 | no | no | ARCHIVE | casebible coordination board / migration receipts / compact summaries (Aug-Oct), superseded |
| modules/Consignatio/casebible/tools | 1 | 2026-11-04 | no | yes | ARCHIVE | casebible coordination board / migration receipts / compact summaries (Aug-Oct), superseded |
| modules/Consignatio/chat-rag-surreal/docs | 1 | 2026-11-04 | no | no | UNSURE | undated, not on route | 1 file(s) mention dead systems (superindex,weaviate) |
| modules/Consignatio/docs | 5 | 2026-11-25 | direct(0/5)+dir | yes | KEEP-CURRENT:4/ARCHIVE:1 | MIXED; 3 x living operational file (to-do / change log); 1 x top-level file of a module docs dir linked (dir-level) from ; 1 x dated handoff/receipt/report inside a dir-linked docs folder | 4 file(s) mention dead systems (agentos,agno,authentik,keycloak,neo4j) |
| modules/Consignatio/docs/handoffs | 3 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 3 file(s) mention dead systems (agno,authentik,neo4j,portkey,weaviate) |
| modules/Consignatio/docs/planning | 1 | 2026-11-28 | direct(1/1) | no | KEEP-CURRENT | linked directly from a route document |
| modules/Consignatio/docs/policy | 2 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route |
| modules/Consignatio/docs/receipts | 45 | 2026-11-12 | no | yes | ARCHIVE | dated or historical docs folder, not on route | 19 file(s) mention dead systems (agno,neo4j,portkey,superindex,unity catalog) |
| modules/Consignatio/docs/reviews | 1 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (weaviate) |
| modules/Consignatio/docs/specifications | 1 | 2026-11-28 | direct(1/1) | no | KEEP-CURRENT | linked directly from a route document | 1 file(s) mention dead systems (weaviate) |
| modules/Consignatio/docs/transcripts | 9 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 5 file(s) mention dead systems (neo4j,walk,walks,weaviate,xplorer) |
| modules/Consignatio/docs/wiki | 15 | 2026-11-04 | no | yes | ARCHIVE | dated or historical docs folder, not on route | 10 file(s) mention dead systems (agno,neo4j,portkey,superindex,walk) |
| modules/Legal-desktop/data/records-requests | 2 | 2026-11-24 | no | no | REFERENCE-MATERIAL | records-request data |
| modules/Legal-desktop/docs | 8 | 2026-10-26 | direct(0/8)+dir | yes | ARCHIVE:5/KEEP-CURRENT:3 | MIXED; 5 x dated handoff/receipt/report inside a dir-linked docs folder; 2 x top-level file of a module docs dir linked (dir-level) from ; 1 x living operational file (to-do / change log) | 7 file(s) mention dead systems (agentos,agno,portkey,weaviate) |
| modules/Legal-desktop/docs/planning | 90 | 2026-11-12 | no | no | ARCHIVE | dated or historical docs folder, not on route | 40 file(s) mention dead systems (agno,authentik,custody gate,neo4j,portkey) |
| modules/Legal-desktop/docs/receipts | 11 | 2026-11-12 | no | no | ARCHIVE | dated or historical docs folder, not on route | 3 file(s) mention dead systems (authentik) |
| modules/Legal-desktop/docs/reports | 7 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 7 file(s) mention dead systems (agentos,agno,portkey,weaviate) |
| modules/Legal-desktop/docs/reviews | 14 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 8 file(s) mention dead systems (agno,authentik,xplorer) |
| modules/Legal-desktop/docs/transcripts | 2 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route |
| modules/Probata/probata | 1 | 2026-10-26 | direct(0/1)+dir | yes | UNSURE | undated, not on route | 1 file(s) mention dead systems (agentos,agno,neo4j,portkey) |
| modules/Probata/probata/.github | 1 | 2026-10-26 | no | yes | CODE-ADJACENT | doc/fixture beside live code |
| modules/Probata/probata/data/chat-sample-analysis | 22 | 2026-10-26 | no | no | ARCHIVE | dated sample-analysis output | 7 file(s) mention dead systems (agno,neo4j,walk,walks) |
| modules/Probata/probata/data/recovery | 11 | 2026-10-26 | no | no | REFERENCE-MATERIAL | recovered case-document conversions (data) |
| modules/Probata/probata/deploy | 1 | 2026-11-16 | no | yes | CODE-ADJACENT | doc/fixture beside live code |
| modules/Probata/probata/deploy/docker/n8n | 1 | 2026-10-26 | no | yes | CODE-ADJACENT | doc/fixture beside live code | 1 file(s) mention dead systems (superindex) |
| modules/Probata/probata/deploy/docker/surreal-phase1-runner | 1 | 2026-10-26 | no | no | CODE-ADJACENT | doc/fixture beside live code |
| modules/Probata/probata/deploy/worker-consolidation | 1 | 2026-10-26 | no | no | CODE-ADJACENT | doc/fixture beside live code |
| modules/Probata/probata/docs | 25 | 2026-11-28 | route(1/25 seed) | yes | ARCHIVE:10/KEEP-CURRENT:8/UNSURE:7 | MIXED; 10 x Probata docs top-level, dated/ledger/superseded, unlinked; 6 x linked directly from a route document; 4 x Probata docs top-level; linked only at depth 2 from route | 20 file(s) mention dead systems (agentos,agno,authentik,custody-gate,neo4j) |
| modules/Probata/probata/docs/COMPACT-SUMMARY | 6 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 6 file(s) mention dead systems (agentos,agno,authentik,custody gate,neo4j) |
| modules/Probata/probata/docs/adr | 1 | 2026-10-31 | no | no | UNSURE | undated, not on route |
| modules/Probata/probata/docs/awaiting-verification | 77 | 2026-11-15 | no | no | ARCHIVE | dated or historical docs folder, not on route | 67 file(s) mention dead systems (agentos,agno,custody gate,hash gate,neo4j) |
| modules/Probata/probata/docs/consolidated | 2 | 2026-11-15 | indirect(0/2) | no | ARCHIVE | dated or historical docs folder, not on route | 2 file(s) mention dead systems (agentos,agno,authentik,neo4j,portkey) |
| modules/Probata/probata/docs/contracts | 5 | 2026-11-28 | route(5/5 seed) | no | KEEP-CURRENT | canonical route document |
| modules/Probata/probata/docs/design | 16 | 2026-11-15 | no | no | ARCHIVE:13/UNSURE:3 | MIXED; 13 x dated or historical docs folder, not on route; 3 x undated, not on route | 8 file(s) mention dead systems (agno,hash gate,neo4j,portkey,walk) |
| modules/Probata/probata/docs/docstore | 3 | 2026-10-26 | no | no | ARCHIVE:2/UNSURE:1 | MIXED; 2 x dated or historical docs folder, not on route; 1 x undated, not on route | 1 file(s) mention dead systems (walk) |
| modules/Probata/probata/docs/handoffs | 160 | 2026-11-29 | indirect(1/160) | no | ARCHIVE:155/KEEP-CURRENT:5 | MIXED; 155 x dated or historical docs folder, not on route; 5 x module handoff dated 2026-11-27 or later | 64 file(s) mention dead systems (agentos,agno,authentik,custody gate,hash gate) |
| modules/Probata/probata/docs/pending-review | 12 | 2026-11-15 | no | no | ARCHIVE | dated or historical docs folder, not on route | 5 file(s) mention dead systems (authentik,custody gate,weaviate,xplorer) |
| modules/Probata/probata/docs/planning | 65 | 2026-11-17 | no | no | ARCHIVE | dated or historical docs folder, not on route | 52 file(s) mention dead systems (agentos,agno,authentik,custody gate,neo4j) |
| modules/Probata/probata/docs/plans | 11 | 2026-11-15 | no | no | ARCHIVE | dated or historical docs folder, not on route | 8 file(s) mention dead systems (agentos,agno,authentik,neo4j,portkey) |
| modules/Probata/probata/docs/probata-surface-buildkit | 1 | 2026-10-26 | no | no | UNSURE | undated, not on route | 1 file(s) mention dead systems (xplorer) |
| modules/Probata/probata/docs/receipts | 9 | 2026-11-12 | no | no | ARCHIVE | dated or historical docs folder, not on route | 3 file(s) mention dead systems (agentos,agno,superindex,weaviate) |
| modules/Probata/probata/docs/recovered | 1 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (agno) |
| modules/Probata/probata/docs/reference | 43 | 2026-11-20 | indirect(1/43) | no | UNSURE:34/ARCHIVE:9 | MIXED; 34 x undated, not on route; 9 x dated or historical docs folder, not on route | 14 file(s) mention dead systems (agno,neo4j,walk,walks,weaviate) |
| modules/Probata/probata/docs/registers | 2 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 2 file(s) mention dead systems (agentos,agno,authentik,walk,weaviate) |
| modules/Probata/probata/docs/rescued | 1 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (portkey,unity catalog,weaviate) |
| modules/Probata/probata/docs/research | 12 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 11 file(s) mention dead systems (agentos,agno,neo4j,portkey,walk) |
| modules/Probata/probata/docs/reviews | 188 | 2026-11-15 | no | no | ARCHIVE | dated or historical docs folder, not on route | 136 file(s) mention dead systems (agentos,agno,authentik,custody gate,hash gate) |
| modules/Probata/probata/docs/runbooks | 4 | 2026-11-28 | no | no | UNSURE | undated, not on route | 1 file(s) mention dead systems (agno,portkey,weaviate) |
| modules/Probata/probata/docs/schema | 2 | 2026-10-26 | no | no | UNSURE | undated, not on route | 2 file(s) mention dead systems (agno,neo4j,walk,walks,weaviate) |
| modules/Probata/probata/docs/schemas | 2 | 2026-10-26 | no | no | ARCHIVE:1/UNSURE:1 | MIXED; 1 x dated or historical docs folder, not on route; 1 x undated, not on route |
| modules/Probata/probata/docs/specifications | 4 | 2026-11-28 | route(4/4 seed) | no | KEEP-CURRENT | canonical route document | 2 file(s) mention dead systems (custody gate,walk) |
| modules/Probata/probata/docs/transcripts | 2 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (neo4j,weaviate,xplorer) |
| modules/Probata/probata/docs/visualizations | 1 | 2026-10-26 | indirect(0/1) | no | UNSURE | undated, not on route |
| modules/Probata/probata/knowledge/legal | 2 | 2026-10-26 | no | no | REFERENCE-MATERIAL | legal knowledge reference |
| modules/Probata/probata/knowledge/platform/docs | 2 | 2026-10-26 | no | no | UNSURE | undated, not on route | 2 file(s) mention dead systems (agentos,agno,walks,weaviate,xplorer) |
| modules/Probata/probata/modules/ConflictAnalysisApp/docs | 5 | 2026-11-04 | no | no | ARCHIVE | imported conversation transcripts/reports for an app, dated |
| modules/Probata/probata/modules/custom/media-tools | 1 | 2026-11-12 | no | no | UNSURE | undated, not on route |
| modules/Probata/probata/modules/custom/pilot | 11 | 2026-10-26 | no | no | ARCHIVE | dated probe outputs (nim-chat-probe runs) |
| modules/Probata/probata/modules/custom/tool-skills | 9 | 2026-10-26 | no | no | REFERENCE-MATERIAL | reusable skill text (out of scope, skills dir) | 3 file(s) mention dead systems (agno,portkey) |
| modules/Probata/probata/modules/engine | 1 | 2026-10-26 | no | yes | CODE-ADJACENT | engine module docs beside code |
| modules/Probata/probata/modules/engine/holdingsops | 1 | 2026-11-29 | no | no | CODE-ADJACENT | engine module docs beside code |
| modules/Probata/probata/modules/engine/proposal | 1 | 2026-10-26 | no | no | CODE-ADJACENT | engine module docs beside code |
| modules/Probata/probata/modules/workbench | 2 | 2026-10-26 | direct(0/2)+dir | yes | CODE-ADJACENT | workbench module release/notice docs beside code |
| modules/Probata/probata/modules/workbench/design-mockups | 1 | 2026-10-26 | no | no | ARCHIVE | per-file agent-memory note (superseded memory scheme) |
| modules/Probata/probata/modules/workbench/web | 12 | 2026-11-04 | direct(0/12)+dir | yes | CODE-ADJACENT:6/REFERENCE-MATERIAL:6 | MIXED; 6 x workbench module release/notice docs beside code; 5 x third-party license/notice text; 1 x vendored donor capability notes | 3 file(s) mention dead systems (superindex,xplorer) |
| modules/Probata/probata/scripts/docstore | 2 | 2026-10-26 | no | yes | CODE-ADJACENT | doc/fixture beside live code |
| modules/Probata/probata/scripts/docstore/mapping | 2 | 2026-10-26 | no | no | CODE-ADJACENT | doc/fixture beside live code | 1 file(s) mention dead systems (neo4j,weaviate) |
| modules/Probata/probata/scripts/jev_eval | 1 | 2026-10-26 | no | no | CODE-ADJACENT | doc/fixture beside live code | 1 file(s) mention dead systems (weaviate) |
| modules/Probata/probata/scripts/surreal_kv_migrate | 2 | 2026-10-30 | no | no | CODE-ADJACENT | doc/fixture beside live code |
| modules/Probata/probata/server/analysis/config | 1 | 2026-10-26 | no | no | CODE-ADJACENT | doc/fixture beside live code |
| modules/Probata/probata/server/evidence/.agent-memory | 1 | 2026-10-26 | indirect(1/1) | no | ARCHIVE | per-file agent-memory note (superseded memory scheme) |
| modules/Probata/probata/sql/.agent-memory | 1 | 2026-10-26 | no | no | ARCHIVE | per-file agent-memory note (superseded memory scheme) |
| modules/Probata/probata/tests/fixtures/swift_mvp | 1 | 2026-10-26 | no | no | CODE-ADJACENT | doc/fixture beside live code | 1 file(s) mention dead systems (agentos) |
| modules/family-court/console/src/content/custody-guide | 120 | 2026-11-12 | no | no | REFERENCE-MATERIAL | console app content (custody guide / toolkit / reference): data for the app | 17 file(s) mention dead systems (custody gate,walk,walks) |
| modules/family-court/console/src/content/toolkit | 123 | 2026-11-12 | no | no | REFERENCE-MATERIAL | console app content (custody guide / toolkit / reference): data for the app | 1 file(s) mention dead systems (walk) |
| modules/family-court/console/src/content/tools | 2 | 2026-11-12 | no | no | REFERENCE-MATERIAL | console app content (custody guide / toolkit / reference): data for the app |
| modules/family-court/console/src/mcp-app | 1 | 2026-11-12 | no | yes | CODE-ADJACENT | app README beside code |
| modules/family-court/workbench/docs | 3 | 2026-11-12 | direct(1/3)+dir | yes | KEEP-CURRENT | top-level file of a module docs dir linked (dir-level) from 00_START_HERE; check content for dead systems | 1 file(s) mention dead systems (authentik) |
| modules/tool-runner | 5 | 2026-10-30 | direct(2/5)+dir | yes | KEEP-CURRENT:2/CODE-ADJACENT:2/UNSURE:1 | MIXED; 2 x linked directly from a route document; 2 x tool-runner docs; 1 x undated, not on route | 3 file(s) mention dead systems (agno,authentik,superindex) |
| modules/tool-runner/family-library/agents | 9 | 2026-10-26 | no | no | CODE-ADJACENT | prompt/command library consumed by tool-runner | 1 file(s) mention dead systems (walk) |
| modules/tool-runner/family-library/commands | 7 | 2026-10-26 | no | no | CODE-ADJACENT | prompt/command library consumed by tool-runner |
| modules/tool-runner/think-library | 4 | 2026-10-26 | no | yes | CODE-ADJACENT | registries/schemas consumed by tool-runner |
| modules/vestigia-geodata_processor/vestigia/.memsearch/memory | 2 | 2026-10-26 | no | no | ARCHIVE | per-file agent-memory note (superseded memory scheme) | 2 file(s) mention dead systems (agno) |
| modules/vestigia-geodata_processor/vestigia/docs | 3 | 2026-10-26 | direct(1/3)+dir | yes | ARCHIVE:2/KEEP-CURRENT:1 | MIXED; 2 x dated validation report; 1 x linked directly from a route document |
| modules/vestigia-geodata_processor/vestigia/docs/design | 4 | 2026-11-12 | direct(0/4)+dir | no | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (neo4j,walk) |
| modules/vestigia-geodata_processor/vestigia/docs/mockups | 1 | 2026-10-26 | no | no | ARCHIVE | dated or historical docs folder, not on route |
| modules/vestigia-geodata_processor/vestigia/docs/plans | 5 | 2026-11-13 | direct(0/5)+dir | no | ARCHIVE | dated or historical docs folder, not on route | 2 file(s) mention dead systems (authentik,keycloak) |
| modules/vestigia-geodata_processor/vestigia/docs/reviews | 2 | 2026-11-13 | no | no | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (walk) |
| modules/vestigia-geodata_processor/vestigia/docs/transcripts | 1 | 2026-11-10 | no | no | ARCHIVE | dated or historical docs folder, not on route | 1 file(s) mention dead systems (agno) |
| modules/vestigia-geodata_processor/vestigia/docs/transformations | 2 | 2026-10-26 | indirect(0/2) | no | ARCHIVE | dated or historical docs folder, not on route |
| modules/vestigia-geodata_processor/vestigia/ops | 2 | 2026-10-26 | direct(0/2)+dir | no | ARCHIVE | dated validation/test reports |
| scripts/docstore | 2 | 2026-10-26 | no | yes | CODE-ADJACENT | scripts docs next to live scripts |
| scripts/docstore/mapping | 2 | 2026-10-26 | no | yes | CODE-ADJACENT | scripts docs next to live scripts | 1 file(s) mention dead systems (neo4j,weaviate) |
| scripts/docstore/memory-schema-fallback | 1 | 2026-10-26 | no | yes | CODE-ADJACENT | scripts docs next to live scripts |
| scripts/docstore/schema | 1 | 2026-10-26 | no | yes | CODE-ADJACENT | scripts docs next to live scripts |
| scripts/memory_bridge | 1 | 2026-11-04 | no | no | CODE-ADJACENT | scripts docs next to live scripts |
| scripts/preserved/domain-mcp-selector-20261017 | 1 | 2026-10-26 | no | no | CODE-ADJACENT | scripts docs next to live scripts |

## Totals by class (doc files)

- ARCHIVE: 1003
- REFERENCE-MATERIAL: 280
- KEEP-CURRENT: 214
- CODE-ADJACENT: 138
- UNSURE: 85
- total: 1720
## Appendix A: nested AGENTS.md / AGENT_MEMORY.md describing dead systems as live (hand-verified)

No tracked AGENT_MEMORY.md exists outside modules/*/to_be_deleted/agent-memory-20261112/ (excluded). Findings, file:line:

- modules/Probata/probata/server/AGENTS.md:16 and :43 - FastAPI/AgentOS entrypoint (AgentOS retired)
- modules/Probata/probata/server/contracts/AGENTS.md:22 and :34 - agno/postgres session stack described as the live heavy dependency
- modules/Probata/probata/server/evidence/AGENTS.md:9, :16 (custody.py "THE single entry gate", sha256 H1, "only writer"), :19 (custody-gated workflows on native agno.workflow), :25 (immutable/append-only evidence), :34 (agno), :101
- modules/Probata/probata/server/timeline/AGENTS.md:16 - "heavier Agno stack"
- modules/Probata/probata/server/tools/AGENTS.md:75 (tools wrapped as agno @tool in server/agents/tools/gateway_tools.py), :84
- modules/Probata/probata/modules/engine/AGENTS.md:14, :47-49, :79 - "owns custody hashing", "Custody hashing never moves", H1->H2->H3 (conflicts with Probata AGENTS.md:13/:28 "no custody gate, no mandatory per-record hash"; may be valid only for the later evidence process)
- modules/Probata/probata/server/AGENTS.md:19, :35, :60, :90 and server/api/AGENTS.md:8 and modules/workbench/web/AGENTS.md:57 - custody spine / "do not bypass custody" (softer; check against the context-first rule)

Correctly negative (state the system is dead/retired): modules/Legal-desktop/AGENTS.md:46,:64,:65; modules/Probata/probata/AGENTS.md:13,:28,:51,:52; modules/Probata/probata/docs/AGENTS.md:7.
False positives of the keyword scan: unit-workspace/geo/AGENTS.md:16,:41 ("Explorer" matched "xplorer"); server/tools/repair/AGENTS.md:86,:88 and server/tools/AGENTS.md:67,:91 (code "walk", not the killed walk process).
AGENTS.md inside archive-like folders (classed KEEP-CURRENT as AGENTS.md, but location suggests stale): modules/Probata/probata/docs/awaiting-verification/AGENTS.md, modules/Probata/probata/docs/reference/repair/reference/buildkit-v3/AGENTS.md.

## Appendix B: caveats

- Heuristic classification at file level, aggregated to directories; MIXED rows show per-class counts.
- Dir-level links (e.g. 00_START_HERE linking modules/Consignatio/Intake/docs/) were treated as keeping that folder's top-level files; dated subfolders (receipts, transcripts, handoffs, reviews, planning, wiki) inside them are ARCHIVE.
- "+N non-doc tracked files" in archive-candidates.txt: the directory also holds code/config/data files that a doc archive must leave alone.
- Dead-system keyword counts are per file (superindex, weaviate, neo4j, agno, agentos, xplorer, walk, unity catalog, portkey, authentik, keycloak, custody gate); they include mentions that say the system is dead.
