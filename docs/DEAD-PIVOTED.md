# Dead / Pivoted Systems Registry

**Do not resurrect these systems. Check this file before using any legacy system name.**

## Killed / Dead

| System | Status | Date Killed | Replacement | Notes |
|--------|--------|-------------|-------------|-------|
| **Semantica (vendored + native/retained worker)** | DEAD | 2026-12-18 | LangExtract / approved extraction pipeline | Removed `server/vendored/semantica` (12 MB), 10 Python modules (`semantica_*`, `native_semantica*`, `retained_*`), `semantica_extractor.py`, `modules/engine/nativeextraction/`, `profferworker/native_extraction*.go`, `pystep.py` / `platform_steps.go` / `flow/conversation.go` registrations, and Semantica tests/fixtures. Logged in `/home/antigravity/operations-ledger/propria-tearout-20261218.jsonl`. |
| **Legacy AI chat pipelines (`ai_content`, `ai_context`, `context_chat_ingest`) & dead-end embed steps** | DEAD | 2026-12-18 | `split_chat_export` + `recover_chat_works` + P2 Chonkie chunks + future SurrealDB vector index | Removed both competing legacy AI-chat pipelines (`ai_content*.py`, `ai_context*.py`, `context_chat_ingest.py`, `ai_content_activities.py`, `ai_context_graph_activities.py`), Go Proffer workflows (`ai_content*.go`, `context_first*.go`, `context_atomic_ai*.go`), `document_context_embed_activity`, and misleading `/v1/search/status` vector flag. Retained `server/context_chunks/` helper and existing `"embedded"` JSON bundles on disk as historical cache. |
| **Dead Brain stage files (`package_brain_activities.py`, `package_brain_commit.py`)** | DEAD | 2026-12-18 | — | Follow-up to 2026-12-02 Brain retirement (TASK-299 part C). Removed Python files and `pystep.py` registrations. |
| OVH App and OVH Files as Propria deployment targets | DEAD | 2026-12-18 | Hetzner and Linode through Coolify | Owner retired both targets. Active service advertisements and the verified entrypoints moved to Hetzner or Linode. Retain historical data until its authority is proven. The exact cutovers and remaining broken callback settings are in the [OVH exit audit](planning/2026-12-18-ovh-retirement.md) and TASK-308. |
| OVH Coolify forwarding helper and IONOS proxy routes | DEAD | 2026-12-18 | Hetzner Coolify through private DNS and the approved `svc:coolify` Tailscale service | Relay stopped, OVH advertisement cleared, and stale proxy file preserved by digest. Authenticated API readback passed on both current addresses. |
| MemSearch | DEAD | 2026-12-14 | Engram and Stele for project recall | Owner retired MemSearch. The MCP is stopped, the gateway and server disabled, and Search uses Docstore. Existing Milvus data was preserved. |
| Family Court Console and standalone toolkit | DEAD | 2026-12-14 | [Legal Work Desk](https://legal.int.mitechconsult.com/) | The stopped console and retired connector are separate from the retained Advocatio application and source material. |
| OpenList Storage MCP backend | PIVOTED | 2026-12-14 | Filestash | [Storage Read and Write](receipts/2026-12-14-storage-filestash.md) use the existing native Filestash tools. |
| **Superindex** | DEAD | 2026-11-17 09:18 | Holdings (Unity-based) | Owner: "Kill the Super index. It needs to just go." Coolify app stopped, containers gone. Intake `temporal_worker.py` "superindex" queue has no live worker. Callers removed 2026-11-25 (Matt 14:22, "Remove all of it"): the Platform API search (`/v1/context/retrieve*`, `server/core/retrieval_*`), the Workbench `/api/retrieval/*`, `/api/intake` roots/tree/search/containers relays and `/api/datasets` relay, the Datasets screen, the Source Package browser, the Read search panel, the n8n `wf-read-retrieval` flow, and the `CONTEXT_RETRIEVAL_*`/`INTAKE_DISCOVERY_INDEX_URL` settings (deploy files and 14 Coolify entries on `propria-platform-api`). Commits 141fa408e (deletions), d99571d39, da62d172f, 860523f80. Coolify app `f12skzwshwp85b1k4lbgm0pp` deleted (Coolify 404 "Application not found", checked 2026-12-02; Matt approved 2026-12-02 11:23). |
| **DNS names browser., windmill., milvus.mitechconsult.com** | DEAD | 2026-12-02 | — | Owner "ok go and yes" 2026-12-02 02:12. Cloudflare A records `079d44bd7f0744b000464fd047e32e16` (browser, 40.160.5.19), `303d8418621b583c9a7bca8d7a41d844` (windmill, 51.81.83.191), `3ce9779420ce3798ec147350c2fa5ff3` (milvus, 51.81.83.191) deleted. No Traefik router or Coolify app used them (checked file routers, container labels, app/service FQDNs). Milvus itself stays the memsearch backing store (tailnet only, no public name). |
| **Walk process / as-live walks** | DEAD | 2026-11-17 | Tri-temporal system | Owner: "Get rid of references to the walk situation through the walk process or the walk steps... We have a Tri temporal system that will allow us to run agents. With or without hindsight, based on a query filter." |
| **Agno** | RETIRED | 2026-10-31 | — | Platform orchestration retired. Agent stack and settings in Git history only. |
| **AgentOS** | RETIRED | 2026-10-31 | — | Platform orchestration retired. |
| **Weaviate** | DEAD | 2026-11-24 08:46 | SurrealDB (vectors) | Owner: "weiviate is dead". Retired for platform 2026-11-09 but code and the Coolify app `data-weaviate-native-v1` were left running; app stopped 2026-11-24 (volume kept). Remove every client, setting and deploy file. Removed from Consignatio 2026-11-24 (bb8d1b0c5, 70efea60a, ac7c9fad7). Removed from Probata 2026-11-25: every Proffer publish/readback stage that wrote it (conversation chunks, AI content, context-first AI, documents) and the chunk backfill/removal workflows; the dead Superindex cycle workflow that published to it; the Python store/service/rechunk modules, the AI-chat projection outbox and `ingest.context-drain` tool, the Proffer/AI retrieval legs, semantica's vector projector config; `weaviate-client`; `deploy/data-weaviate*.yaml` and the weaviate-ui admin surface. Embeddings stay retained in the bundles; the NIM embedder reads the shared registry. Still to do outside Git: delete the stopped Coolify app `data-weaviate-native-v1` and its volume (owner), and remove its env keys from `propria-platform-api` and `proffer-worker`. |
| **Xplorer** | DEAD | 2026-11-24 08:46 | — | Owner: "xplorer is dead". `modules/Consignatio/Intake/xplorer-copilot-buildkit` and the Coolify app `intake-engine`; app stopped 2026-11-24 (volume kept). Remove the build kit and anything that imports it. |
| **`nvidia/nemotron-3-embed-1b`** | DEAD | 2026-11-23 | `nvidia/nemotron-3.5-embed-1b` | Retired by NVIDIA (HTTP 410). 3.5 reads vectors made with 3; no re-embed. The name lives in one shared definition, never as a literal. |
| **Neo4j** | DEAD | 2026-11-09 | SurrealDB graph | Graph database replaced by SurrealDB. Live code removed 2026-11-29 (f3a35a5c3). |
| **Portkey** | DEAD | 2026-11-29 | LiteLLM | Owner: "portkey is dead". |
| **Authentik** | DEAD | 2026-11-29 | Logto (`login.mitechconsult.com`) | Owner: "authentik is dead". |
| **Keycloak** | DEAD | 2026-11-29 | Logto (`login.mitechconsult.com`) | Owner: "keycloke dead". `id.int.mitechconsult.com` no longer resolves. |
| **Old Propria portal (homepage.int, progress.int)** | DEAD | 2026-11-30 | — | Owner 08:35: "yes remove those". Coolify app `propria-portal` (`tvnv932wjspjd6xj8uvb2r0f`), its Traefik routes, DNS records `homepage.int`, `homepage`, `progress.int` and the Logto app "Propria Portal" (`is8oufncmjkcby7r3en0j`) removed (TASK-293/298). |
| **oauth2-proxy / OAuth on `int.`** | DEAD | 2026-11-30 | tailnet-only@file | Owner model: `int.` names are tailnet-only with no OAuth. Coolify app `oauth2-proxy` (`aarflwqxkcgvkixy9lfzwsr9`) and the `oauth2-forwardauth` middlewares removed. Logto stays for `mcp.` and `login.` only. Still to remove in Coolify (delete was blocked): project shared variables `LOGTO_ISSUER_URL`, `OAUTH2_PROXY_CLIENT_ID`, `OAUTH2_PROXY_CLIENT_SECRET`. |
| **Infisical** | DEAD | 2026-11-29 | Coolify shared variables and secrets | Owner: "infiscal never set uo right agents never used tem might as well be dead". |
| **n8n** | DEAD | 2026-11-29 | — | Owner: "N8N is essentially dead." |
| **LibreChat** | DEAD | 2026-11-30 | — | Owner 20:33: "DELETE AND CLEAN ALL". Coolify apps `librechat` and `librechat-mongo` deleted; `librechat.int` and `librechat` Traefik routers and DNS records removed. |
| **llm-probe / llm-probe-ui** | DEAD | 2026-11-30 | — | Owner 20:33. Coolify apps `llm-probe` and `llm-probe-ui` deleted; `llmprobe.int`, `llm-probe`, `llm-probe-ui` routes and DNS removed. |
| **Infisical (app)** | REMOVED | 2026-11-30 | — | Coolify app `infisical` deleted; `infisical.int` and `infisical` DNS records removed (routes already gone 2026-11-30). |
| **Keycloak (app)** | REMOVED | 2026-11-30 | Logto | Coolify app `keycloak` deleted (owner 20:33). No Traefik or DNS entries remained. |
| **Weaviate (app)** | REMOVED | 2026-11-30 | SurrealDB (vectors) | Coolify app `data-weaviate-native-v1` deleted (owner 20:33); `weaviate` and `weaviate-ui` DNS records removed. |
| **crewai-semantica trial** | DEAD | 2026-11-30 | — | Owner 20:33. Coolify service `crewai-semantica-trial` deleted. |
| **Bare-id cell folders and `repaired/` folders** | REPLACED | 2026-12-03 | `<Label>__<ctr_id[:12]>` home folders; original kept beside repaired XML as `<name>.bak` | Matt 2026-12-03 02:06: "instead of doing. A repaired file. Make the old file. Appended with .bak". Cell folders named by bare id are replaced by the stored home folder; `POST /v1/cells/{cell_id}/home` moves legacy cells (ADR 2026-12-02-cells-are-surreal-buckets-on-b2.md, 2026-12-03 section). The `sms` cell was moved by hand 2026-12-03 (12:58), `chatgpt` through the route (14:12). |
| **LibreChat repo files (2026-12-02)** | REMOVED | 2026-12-02 | — | Deleted `deploy/librechat.yaml`, `librechat-mongo.yaml`, `tailscale/librechat-serve.hujson`, `deploy/docker/librechat/`, the two LibreChat-only tests, and the LibreChat entries in portal `services.yaml` (public, tailnet) and progress-board `surfaces.json`. |
| **analysis/raw old runs + sms_backup_* (2026-12-02)** | REMOVED | 2026-12-02 | — | Start fresh, Matt 16:38 N4/N5/N7: dropped `run_2642174d82e9*`, `run_5bf596951dde*`, `run_f6de6415ab96*` tables, `run` table and bucket `run_f6de6415ab96` in `analysis/raw`; `sms_backup_*` tables in `analysis/main`; `overleaf_probe_*` in `propria/platform` (N3); old runs' B2 attachments hidden (147 files). |
| **Unity Catalog message trials** | DEAD | 2026-11-30 | — | Owner 20:33. Coolify services `unity-casevault-message-trial`, `unity-catalog-message-trial`, `unity-real-message-trial` deleted. |
| **attu, databasement, edit (portal editor), fileflows, metabase routes** | REMOVED | 2026-11-30 | — | Owner 20:33. Traefik routers/services and DNS records (`.int` and short names, plus `portal-edit`) deleted. |
| **DNS records for dead systems** | REMOVED | 2026-11-30 | — | Owner 20:33 "DELETE AND CLEAN ALL". Cloudflare records deleted: `agentos` (30b1ac0f3fb685931564be560331ee19), `chat` (e6a528865c402a807d5c981114e2e08b), `n8n` (1b722fbdc1ea5c3026453b57822b0a44), `neo4j.int` (8054364582ab03f59f1dec46a6877685), `neo4j` (5689454d511ab5bd6a7aedeea9ebb1a4), `portkey.int` (0c79648b68ebb2bcdcd713567339517f), `portkey` (6c3e9c295969e289d6bf0a675785ae25). No router or Coolify app used them. |
| **Shared variables `LOGTO_ISSUER_URL`, `OAUTH2_PROXY_CLIENT_ID`, `OAUTH2_PROXY_CLIENT_SECRET`** | REMOVED | 2026-11-30 | — | Deleted from the Coolify Propria project (ids 36-38) with `DELETE /projects/{uuid}/envs/{id}`. |
| **Collapse to one platform API (TASK-299)** | DEAD | 2026-12-02 | Platform API (PRP-002 §1) | Matt 12:11-12:13 EST: "I WANT ALL THE EXTRA APPS KILLED IN 30 MIN" / "DEAD DELETED" / "ROUTES GONE" / "GO. FANOUT". Coolify apps deleted 12:13: `brain`, `workbench` (xjbuo6drbwjfby75lalk8bk7), `intake-engine`, `parser-activity-runtime`, `proffer-starter`, `tool-gateway`, `probata-tool-runtime`, `propria-mcp-runtime`, `propria-tool-runner`, and service `casebible-inventory-refresh`. Routes, DNS, ContextForge entries and deploy files removed; Workbench routes live on the platform API (`workbench.int` -> :9071). |
| **Brain (INITE Brain, `modules/forks/inite-brain`, `deploy/brain.yaml`)** | DEAD | 2026-12-02 | — | Matt 12:13: "DEAD DELETED". App deleted, fork and deploy files deleted. `pack-mapping.json` moved to `registry/pack-mapping.json`. Brain stages in the worker and Platform API code are removed in TASK-299 part C. |
| **tool-runner MCP hub (`modules/tool-runner`, tool-gateway, tool-runtime, mcp-runtime, `atomic-tools` ContextForge gateway, `tools` virtual server)** | DEAD | 2026-12-02 | — | Matt 12:16: "LEAVE IT DEAD WE WILL REBUILD IT LATER WHEN WE REFACTOR THE CUSTOM PLUG INS". Removed completely, nothing kept for a rebuild. MCP tools return only as generated from the one platform API OpenAPI (TASK-299 part C). |
| **workbench (standalone app), intake-engine, parser-activity-runtime, proffer-starter, proffer-starter-trial** | DEAD | 2026-12-02 | Platform API | Same order. Deploy files and Dockerfiles deleted. The Go starter code (`engine/temporal/cmd/starter`, `runtimeapi`) remains for TASK-299 part C to fold into platform API routes. |
| **Shortnames/DNS `tool-gateway.mitechconsult.com`, `workbench.mitechconsult.com`** | REMOVED | 2026-12-02 | — | Matt: "ROUTES GONE". Traefik routers removed; Cloudflare records `7561a5f238a3ba5ba7aaaefa7f709e13` and `2fe1276ef88c3fbadf3a0fb43a837cde` deleted. |
| **Metabase, NocoDB, Octopoda** | DEAD | 2026-12-02 | — | Matt 2026-12-02 16:55: dead. No Coolify app/service/DB existed (Metabase stack gone since 2026-11-04, routes/DNS 2026-11-30; NocoDB and Octopoda DNS never present). No containers on ovh-files, ovh1/ovh-app, ovh2, ionos. Deploy files `metabase.yaml`, `nocodb.yaml`, `octopoda.yaml`, `docker/octopoda/`, `host/metabase-pg-readonly-*.py`, portal Metabase tiles and `svc:metabase` registry entry removed. Left: PG role `metabase_ro` (live read-only catalog login used by workers; rename is a separate change) and leftover data dirs `/data/probata/volumes/nocodb` (2.9M) and `octopoda` (99M) on ovh-app. |
| **Renamed: reference (Surreal `reference/case`) -> knowledge_base** | RENAMED | 2026-12-02 | — | Matt 2026-12-02 16:55; merges into analysis/main later. |
| **Old 34-field normalized `message` table and its fields** | REMOVED | 2026-12-03 | One `message` table for every platform (ADR 2026-12-03-normalized-message-one-table) | Matt 03:39 EST: "the table its bad". Removed in 309a34a8f: fields box, copies, counterpart, counterpart_label, discovered_at, holder, mms_records, sms_records, occurred_at, occurred_native, projection_run, raw_run, recipient_name, recipient_person, sender_name, sender_person, sent_at, sent_native, tz_offset_min, tz_source; function `fn::sbr_box` (SBV box values no longer normalized). Matt 09:24 EST: "occurred at ... doesn't apply here" for messages. |
| **Old evidence-pipeline tables** | SUPERSEDED | 2026-10-08 | Context-first intake | Custody/hash/approval gates removed from context ingestion. Evidence admission is separate later phase. |
| **Sprint mode** | REMOVED | 2026-09-26 | — | Owner: "you're grounded — remove it entirely" |
| **D-159 step 3 (custody-first)** | SUPERSEDED | 2026-10-08 | Context-first | Hash-first ELT guidance and approval-before-context instructions superseded. |

## Pivoted

| Old Name | New Name | Date | Notes |
|----------|----------|------|-------|
| Superindex | **Holdings** | 2026-11-17 | "The Unity based search system. Will be called holding." New system, not a rename. |
| `uiw` | **`proffer`** | D-140 | Workflow engine rename |
| `artifact_*` tables | **`claim_candidate`** | ADR-0052 | "Artifact" = created WORKS (AI chats, generated documents). Fact-claims are `claim_candidate`. |

## Still Active (do not kill)

| System | Status |
|--------|--------|
| Tri-temporal system | ACTIVE — query filter with/without hindsight |
| Context-first intake | ACTIVE — no custody/hash/approval gate |
| Container Studio | ACTIVE — detectors, packages, containers |
| Go engine | ACTIVE — Temporal Activities orchestration |
| LiteLLM proxy | ACTIVE — model calls |
| SurrealDB | ACTIVE — data, vectors, graph, evidence |
| PostgreSQL 18 | ACTIVE — process journaling |
| Temporal | ACTIVE — durability |
| DuckDB | ACTIVE — bulk scans |
| CCC / CocoIndex Code | ACTIVE — local code indexes |
| Docstore | SUSPENDED as recall and republish target until it works (Matt 2026-12-02 11:13 EST: "just drop docstore as recall till it works"); service kept, not deleted. Recall: Engram, Stele, git history |

---

_Last updated: 2026-11-17. Source: owner rulings in sessions 874cc2e7, 294667b2, 2f281dcf._
