# Claude release and real-flow research

Research `/root/claude_release_audit`, explicit model `gpt-6.2-sol`; preserved by Codex on 2026-11-22. Repository, Engram and Coolify reads only. No edits, deployments, restarts, DDL or data writes. Runtime observations by root are recorded separately in the dated receipt.

## Source and release reconciliation

Initial audits saw `16e2679c3` / `09c2c563c` ahead of origin and active dirty S5 registration/SBV paths. Integrated `a675f306d` committed those paths and matched origin/main before the live build. The initial incomplete-registration observation is superseded for that source, not for the running worker.

| Source | Result |
|---|---|
| `f5523625a` | Analysis-backed Timeline and Claims read route, bounded pages, source pins |
| `8c4713975` | Brain S3c/S4 bounded Python steps, exact run/documents, submitted-to-native source mapping and held-batch readback |
| `ca91619ec`, `16e2679c3` | Owner-kept S5 claim/event projection, source-hash and review-revision protections |
| `ebe287bdc`, `09c2c563c` | P3 review and publication status/result links |
| `d36ba92ed`, `a675f306d` | Selected SBV mapper, S5/selection workflow registration, journal/routes, scoped worker settings and Phase 4 file 06 |

The prior e7f05c997 handoff assigns Codex frontend wiring, Claude backend/deploys. Current Engram intermediate topic 167–179 was read in full. Owner “Deploy both” (22 November 18:02) was followed by “Rename first” (18:07); the App Planning Claude session owns rename/coordinated API-worker deployment. The 3201 worker deployment was cancelled before swap. Do not revive its old commit as the current release authority.

## Control-plane snapshot during this audit

| Service/app | Observed release |
|---|---|
| Platform API `rz41wqhpjfh1rj796ixvjhfs` | `sotkb9tr9uswh8cpdubg7xkd` in progress at a675f306d, started 23 November 04:27:32 UTC; root later verified finished 04:35:46 UTC |
| Proffer worker `d24bb9eoo47qtw9eq1xc6u64` | Last finished `lsa55whijdqzaanj95fmqvvf`, bf135c00c; later hkprfdlw7r8l6x5ry4yhsf5m failed and dc4tgqwqrfa2oqzjzewx8kxq cancelled |
| Brain `gqvp41flx6eri9ltcvdbu32o` | Last finished mv7la8sz4x2uhe7hxwidzswc, 6647eda36 |
| Tool Runtime `e1mshujml6bv8ldtoe8n7je0` | Last finished vth6hrovnvhlzzforxlxcari, 323387f67 |

App health is distinct from feature acceptance. The successful worker/Brain history predates this Claims pipeline. The integrated source and a completed API release do not prove S3c/S4/S5 execute on the worker.

## Existing real journey and safe tooling

Use existing ovh-files devbox 6a54ca90b877, app pd3xc78ahqkfswq12bpfqgy1, native Chrome and mounted machine identity. The default audit.sh launches a test run; do not run it for a read-only check. Existing workflow.mjs supplies bounded Chrome/CDP/network patterns, with four explicit read-POST exceptions. Root used a task-specific direct deployed GET-only audit, without proxy response substitutions or a parallel service stack.

The adopted ChatGPT package is `pkg_b0acbecdf0d6dcf6ec5f3edd`, container `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`. Its earlier reader receipt reported generation 875974539a31a8978ff6d7e43dabf14b688aef80a94d2c37fcca808c671f1290 and 225 retained records. Those counts remain dated until independently read. The current overview supplies exact unit/occurrence/version/generation pins; do not fabricate another source or P3 batch.

Processing accepts `/processing?package=...&workflow=...&file=...&batch=...&container=...`. The earlier E1 workflow `package-process-2137f48560d364450e16f532916eebb00259420b4727d42265a5c93102402421` was last reported at P1, file fd4a30eb8d612a81ff6c74d1d. Read actual pending state first. Only an actual P3 batch key permits the held-batch read; no such ID was found in the scoped historical receipts/Engram.

After release, read actual `/api/timeline` claims/events and undated kinds and the corresponding Workspace screens. Distinguish SPA fall-through, routed 503, valid empty page and populated source-linked output. The Analysis reader needs its own `ANALYSIS_SURREAL_URL/USER/PASSWORD(_FILE)` scoped to analysis/main. exec.yaml has no explicit declarations but has optional env_file, so runtime must settle presence. Worker legacy similarly named variables point elsewhere; its new writer has separate PACKAGE_ANALYSIS_SURREAL_* settings.

## Schema and authorization boundaries

Phase 4 now has six parse-validated files, not the initial five. The agent matched all six local SHA-256 values to README; file 06 defines analysis_processing_run and knowledge_snapshot. Its parsing is not live DDL application. The last recorded metadata snapshot had zero analysis/main tables, no reference namespace and no ai_chat_record; those were not rechecked live by this agent. Exact applying identity, recovery point, scoped runtime access and specific copy approvals remain pending in that receipt. The dated recovery run is 20261120T071500Z. No schema, credentials or data permissions should be inferred from API registration or source commits.

The proposed check order is retained context/source → actual pending/Processing → actual held decision if present → Claims/Timeline → exact source reopening and packet revision comparison. Root's independent live result, source hashes and blocked acceptance are in `docs/receipts/2026-11-22-claims-intermediate-products.md`.
