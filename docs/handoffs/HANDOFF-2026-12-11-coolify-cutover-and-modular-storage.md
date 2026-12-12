# Handoff — Linode Core Coolify Cutover, Modular Primary Storage, Order 0 502/503 Fixes, and Geo Bounds

Date: 2026-12-11 · Stele `TASK-296`, `TASK-308` · Engram `conv_7POX_j0YGopcjGMd3vBeZ`

## Where the task stands
**The core services and endpoint repairs below were verified live under Coolify on `linode-propria` (`100.124.0.81`).** The modular storage code was deployed. Activation of the Google Drive primary profile and the live Studio → SMS run remain open. See the [approved cutover plan](../planning/2026-12-11-primary-storage-cutover-plan.md) and the [current SMS cutover handoff](../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-12-12-sms-drive-cutover.md).

## What changed (commits on `origin/main`)
- `70e7e7e51`: Modularized primary & upload storage configuration (`PROPRIA_PRIMARY_STORAGE_*`, `PROPRIA_UPLOAD_STORAGE_*`) across Consignatio (`propria_containerkit`, `casebible_index`), Probata Python (`server/`, `workbench/api/`), and Probata Go engine (`objectstores/primary.go`, `acquisition/gdrive.go`, etc.); added direct in-process Google Drive v3 adapters; fixed `/api/analysis/projections` 502 (direct SurrealDB read) and Chats Cell `/overview` 503.
- `f07872693`: Added Geo query safety bounds (`PROPRIA_GEO_MAX_WINDOW_DAYS=366`, `PROPRIA_GEO_QUERY_TIMEOUT_SECONDS=30`) in `modules/Probata/probata/server/geo/__init__.py` and 90-day initial UI default (`initialWindowScope()`) in `workbench/web`.
- `c6e753a63`, `a141d6417`, `c68d61e7c`, `8eb63cbba`: Converted Linode manifests (`surreal-analysis.yaml`, `platform-api.yaml`, `proffer-worker.yaml`) to clean YAML with `pull_policy: never` and self-contained multi-stage overlay Dockerfiles + `.dockerignore` files over the verified local Linode images (`platform-api:sbv-groups-6fa179d27` and `platform-proffer-worker:linode-20261209-litellm`).

## Live Coolify Deployments & Verification (`linode-propria`, server `snqgfjkhypwrseewksjhlava`)
- **`propria-surreal-analysis-linode`** (`d0tfov5frmtpr3crebcdcngo`, deploy `0upexdyr4xw64tgi81f3gytk`): `running:healthy`, 256 MiB SurrealKV block cache + `SURREAL_MEMORY_THRESHOLD=1400MiB` active.
- **`propria-platform-api-linode`** (`oltuvcuurvahvbzjfgfwwa92`, deploy `nfdttm9dl35ebl5rzbfi449t`): `running:healthy`.
  - `GET http://100.124.0.81:8000/health` & `https://workbench.tilapia-skilift.ts.net/health` → `200`
  - `GET /api/analysis/projections` → `200` (zero 502)
  - `GET /api/intermediate/containers/ctr_56ebca1a778f35a9e63535228745c944/overview` → `200` (zero 503)
  - `GET /api/geo/sources/6df477c7.../visits`: 7-year span → `400` (`366-day safety limit`, zero SurrealDB OOM/restart); 90-day span → `200`
  - `GET /v1/sms/tables` → `200` (`6fa179d27` SMS work preserved)
- **`propria-proffer-worker-linode`** (`jsup1hdwzsylhdipu9ikkhzu`, deploy `wgdngwp1lq3mddv8t73hs2ie`): `running`, connected to Temporal `default`/`proffer-desktop-v1` (30 formats, 69 steps, `platform_schema_setup_activity` exit 0 against `ws://surreal-analysis:8000/rpc|analysis/main`).
- Deleted 3 unused duplicate empty Coolify app records (`itbd1thvlzgpf7gyrs5qw7uz`, `pidldmb1wvkjtfhhis2idtgt`, `mrlswuep0ioo5uqdy72erjyh`) and cleaned up `/data/probata/volumes/devbox/home/agy-storage-20261211`.

## Remaining credential note
- Linode Object Storage (`linode`/`main`, `us-ord-10.linodeobjects.com`) is wired for `PROPRIA_UPLOAD_STORAGE_SCHEME=linode`.
- Dropping a fresh non-Testing Google Cloud OAuth client JSON into `/data/probata/secrets/gdrive/oauth.json` on `100.124.0.81` enables flipping `PROPRIA_PRIMARY_STORAGE_SCHEME=gdrive` for direct writes.

## Next step
1. **Phase 2:** Replicate Coolify `4.8.0-rc.1` controller + `svc:coolify` VIP (`100.106.13.247`) from `ion-control` to Hetzner (`5.222.78.62`, server `179740440`) and adopt remaining unmanaged Linode workloads as Coolify apps before Ionos goes offline.
2. **Phase 3:** Deploy private CoreDNS (`int.mitechconsult.com` as Coolify apps on Linode & Hetzner) + Tailscale Split DNS, migrate Logto + upgrade cloud DCR (`1.46.0-dcr-r4`), unify all 16 active ContextForge `<service>.mcp.mitechconsult.com/mcp` endpoints, and clean up Cloudflare public DNS.
3. **Queued after infra cutover:** `TASK-296` (LangChainGo durable agents wrapped by Temporal, Container Studio in-process Go library, unified OpenAPI + Go `tsnet` gateway, `mcp-go` code-mode tools, V2 WebMCP-ready) and Distributed Tool Server ([2026-12-03-file-tools-environment.md](file:///E:/AI_Workspace/Projects/Propria/docs/decisions/2026-12-03-file-tools-environment.md)).
