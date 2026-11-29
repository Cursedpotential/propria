# Holdings Lane B Spacedrive handoff

- **DEAD** — SuperIndex, Agno, AgentOS, Weaviate and Neo4j remain retired for Holdings.
- **PIVOTED** — The retained pinned Spacedrive nightly reads the two scoped provider mounts through existing OpenList WebDAV and rclone. Native attachment and mounted serving have separate acceptance evidence. Holdings catalog reconciliation consumes the verified hashes across sources.
- **RULINGS** — TASK-67 is the existing Lane B assignment. TASK-24 remains with its owner. Lane B owns `deploy/spacedrive/` and its dated receipt. TASK-69 owns production release and gateway. The retained public fixture is read-only, and writes in this lane were confined to isolated VPS scratch.
- **UNCOMMITTED** — None for TASK-67. Existing VPS scratch retains the build and live readback evidence.
- **BLOCKED ON OWNER** — None for TASK-67. The scoped managed copy and receipt are verified below.

The objective is Spacedrive filesystem intelligence and reusable job operations inside the existing Holdings application. The shared plan is `docs/handoffs/HANDOFF-2026-11-28-holdings-development-plan.md` at `ab0137ebd`. The runtime and bounded verification instructions are in `deploy/spacedrive/README.md`.

## VPS evidence

- The two runtime artifacts matched their pinned checksums. The CLI reported `2.0.0-beta.1 (7c080dc2709a0c866f66f6475af2219aa0114234)`. Mounted source IDs survived daemon restart and the checked-in smoke verified full hashes for three members and actual HTTP 206 reads through the daemon on each provider. Body search returned the expected README path on both mounts. State measured 5.1 MiB and daemon RSS measured 92.7–116.6 MiB on the scoped run.
- Provider-native checks used existing managed runtime credentials. Drive refreshed successfully and returned the expected 256 archive bytes by exact file ID with version and head revision present. B2 listed three versions at the approved prefix and returned the same bytes by native version ID. Independent S3 listing and seek agreed. Spacedrive native S3 attachment accepted and tracked just the public prefix as source `01a221ba-8995-7c20-854e-3f496c7852fa`, with three records from `sources.list_records`. Its native viewer list returned zero and the stream query rejected the Cloud path. Source confirms both viewer paths reject that address type before the B2 backend reads it.
- The pinned daemon's loopback read-only bucket grant listed the B2 fixture and returned the exact 256 bytes immediately after credential restoration. The device detector removed the restored B2 volume 22.7 seconds after load, and subsequent grant reads failed. With the retention patch, B2 read-back passed after restart and at least 27 seconds of runtime. The same native grant returned HTTP 403 outside the prefix and HTTP 401 without a token.
- The exact upstream VPS checkout built both patches. The validation build used a temporary `sd-core` optimization override (`opt-level=1`, 16 codegen units) on the devbox to reduce build time. Binary SHA-256 was `5df6bcd7336c107016d38779f27f32d99b9849d435fccf5c8883978302989caa` for CLI and `5cc0a47e799c5c300081e18a59480d3fe8ea7bfa70b73712a1b7d1d4a8f3fba7` for daemon. The two retained production-candidate nightly artifacts have separate fingerprints in the runtime directory.
- The patched Drive daemon attached the default root despite a stale cached access token, and attached the explicit root using only refresh credentials. Both source IDs persisted after restart. Each native grant listed three fixture members and read the exact 256 archive bytes at offsets 4096–4351. One immediate restart hit a local database lock before a fresh launch succeeded with the same saved state.
- Spacedrive file copy plan predicted three file creates and two directories. Job `ea86ead6-fb92-4fa8-9b76-b1e3acf8c0fd` completed, preserving all three paths and full SHA-256 hashes. The journal captured the directory effect while independent readback supplied per-member evidence. Publisher-checksummed rclone v1.70.3 passed the throttled interruption and local replay. The first replay preserved the seed inode, the second preserved all three, and an immutable same-size conflict was rejected without changing bytes. The devbox stock v1.60.1 exposed the partial archive under its final name after interruption.
- Spacedrive pause/resume failed the same bounded package rule. Job `171cb155-fe75-4522-b181-b56d161e03bf` planned three files, acknowledged pause, and reported `completed` with zero destination members and an empty journal. Resume replied `success: false` with exit 0. TASK-69 received the negative receipt and the verified rclone fallback.
- Built-in duplicates returned zero for equivalent one-copy-per-source files. Three pairs matched full SHA-256 and size across providers. Lane A received all digests and can join them through registered canonical occurrences. The vendor sampled UUID is candidate evidence.

## Resume

The exact build and native readback logs are `build-combined.log`, `native-attach-result.log`, `native-drive-final.log` and `native-b2-final.log` in `/tmp/holdings-task67` on the existing ovh-files devbox. Retain the recorded pinned mounted route for the first canary. The final section records the managed provider-target run, PostgreSQL publication and exact B2 readback.

Engram handoff `conv_mNXKPY9mnJuIu8bot3xXe`. [Stele TASK-67](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-67) · [Integration TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69)

## November 28 follow-up

The owner approved `b2://salem-data/holdings-task67-transfer-canary/` for the three retained public package members. The approval permits copying with no overwrite or source deletion. On ovh-files, a native B2 version listing found zero versions at the approved destination. Exact source-version GETs independently verified the three SHA-256 hashes and all 19,454,693 bytes. The private VPS plan is `/tmp/holdings-task67/approved-transfer-plan.yPPRjkxh.json` with SHA-256 `a955c8f542d27f302aaf4d45fe34b482599a1ae4d339b5f12b11d024bb7bf366`.

The deployed Proffer starter and worker use `SourceCorpus/` on `proffer-desktop-v1` and have no readable placement database credential. `OrdinarySourcePlacementWorkflow` takes an existing processing-placement operation ID and validates its destination against that configured root. Container Studio's `ContainerPlacementWorkflow` uses a registered container home, hides the old source names and relocates membership. Toolkit preservation accepts local toolkit ZIP archives into its fixed recovery root. The inspected workflows cannot execute the approved isolated Holdings copy in their current contracts.

## TASK-67 live acceptance

The owner authorized the scoped copy-only operation on the existing worker.

Managed B2 and Drive browsing and exact-version range streaming passed on hosted Workbench (broker commit a5c381759; managed read handoff a7334ce2, Docstore document:ppa1rs1yja4y40ohf873). Worker commit 2481635fbed664ea94331032776a7d17e74c49e0 built on ovh-files and deployed through Coolify job 6o7qwatdjarhsulne5jaq8le. Existing Temporal queue proffer-desktop-v1 completed holdings-task67-copy-canary-v1, run 01a22348-cdd4-741d-aa43-8c03127e5bfb. Exact B2 readback after repeated submission verified three unchanged source versions, one version per destination path, zero delete markers and matching full SHA-256 for all 19,454,693 bytes. The PostgreSQL intake.holdings_transfer_publication JSONB equaled the Temporal result, with one receipt and three durable write attempts. Scope is the owner-approved three public fixture files at b2://salem-data/holdings-task67-transfer-canary/. Engram conv_mNXKPY9mnJuIu8bot3xXe.

| Relative path | Bytes | SHA-256 | B2 destination version |
|---|---:|---|---|
| `SHA256SUMS` | 177 | `5ba49bd15d8e2ab42818b2ddf142f93c33d954b96ccab4382d153b8e9e438d0a` | `4_z114e88e7f165bde198f00913_f112f130d6cec4382_d20261128_m175144_c004_v0402027_t0057_u01795888304575` |
| `docs/README.md` | 14854 | `9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79` | `4_z114e88e7f165bde198f00913_f1008ca6a461a6a2e_d20261128_m175146_c004_v0402038_t0022_u01795888306035` |
| `sd-server-linux-x86_64.tar.gz` | 19439662 | `1faa857b474f1f41d6a77b1a0f530b88d2e2ea674a7e400aea2371534c811ef6` | `4_z114e88e7f165bde198f00913_f10095a60fee91728_d20261128_m175148_c004_v0402023_t0003_u01795888308270` |

Hosted Workbench browsed nested folders on B2 and Drive. Exact-version full reads matched all 14,854 README bytes on both providers. HTTP 206 range reads matched independent provider reads for 256 bytes. An invalid observation returned 404 and an unsatisfiable range returned 416.

The worker reuses the placement provider. It locks each pinned destination key, checks version history and records a durable single-attempt claim before writing. Publication requires exact-version SHA-256 verification for every member. The B2 destination was empty before the run. After duplicate submission it held one version per path and zero delete markers. The source version IDs and hashes matched the pre-run plan.

Spacedrive's native pause/resume remains unsuitable for this package operation based on the negative test above. TASK-69 retains broader release and entitlement ownership. TASK-67 has no remaining owner blocker.
