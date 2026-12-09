# Linode Holdings and remote workers — December 9, 2026

## Current service and data authority

Holdings, the existing native Codex/A2A bridge, and headless OpenCode now run on Linode. The source Holdings app is stopped. Source native Codex, OpenCode supervisor, and OpenCode socket units are stopped and disabled so the retained source state cannot restart as an independent writer.

| Service | Current endpoint | Deployment |
| --- | --- | --- |
| Holdings catalog / extraction API | `http://holdings:9495` on the shared Docker network | `propria-holdings-holdings-1` |
| Holdings native provider API | `http://holdings-provider-broker:8314` | `propria-holdings-holdings-provider-broker-1` |
| Holdings unified WebDAV | `http://holdings-provider-broker:8316` | Same provider broker |
| Native Codex MCP | `http://100.124.0.81:8787/mcp` | `propria-remote-codex.service` |
| Unified A2A | `http://100.124.0.81:8787/a2a/` | Same native bridge |
| Native Codex/OpenCode A2A profiles | `/a2a/codex`, `/a2a/opencode` | Same native bridge |
| Existing private OpenCode API | `http://100.124.0.81:4096` | Existing socket proxy into the devbox |
| OpenCode process | Devbox loopback `127.0.0.1:4096` | Existing devbox, native host supervisor |

Port 8316 is the broker's separate WebDAV interface. It must not be changed to the native provider API port 8314. Both were verified using their actual protocols.

The [Holdings manifest](../../modules/Probata/probata/deploy/linode/holdings.yaml) retains two existing application components and their original images. [Remote worker deployment](../../modules/Probata/probata/deploy/linode/remote-worker/README.md) records native units, overrides, pinned Python dependencies, and the existing devbox module. No additional worker container or public chat route was introduced.

## Current Holdings data

The source app `6xjiaoeqy5czdag6dkltdixr` was stopped before final copies; its containers were absent at 17:57:51 UTC. The final `holdings_ducklake` PostgreSQL snapshot was made at 18:00:53 UTC and restored with exit zero to the existing shared PostgreSQL cluster, preserving its role and password.

| Snapshot detail | Value |
| --- | --- |
| Dump bytes | 923,879 |
| SHA-256 | `1701ab806947e9f52a438565785f1fd2dd83bd720ae146d1971509dbd5d1fbee` |
| Target database | `probata-db:5432/holdings_ducklake` |
| Existing catalog role | `holdings_canary_reader_20261128` |
| Existing metadata schema | `holdings_task69_canary_20261128` |

The DSN's host alone changed from the old source address to `probata-db`. Its other fields are retained privately. The catalog index, current data references, resolver bindings, provider configuration, root grants, and credentials were preserved.

The final server-to-server transfer completed at 18:03:16 UTC. A checksum dry run found zero remaining file differences across 29,600 checked entries.

| Preserved source path | Bytes |
| --- | ---: |
| `/data/probata/volumes/duckdb-elt` | 1,594,081,002 |
| `/data/probata/config/holdings/resolver` | 527 |
| `/data/probata/config/holdings-provider-broker` | 11,180 |
| `/data/probata/secrets/holdings` | 7,295,954 |
| `/data/probata/secrets/duckdb-elt` | 64 |
| `/data/probata/exchange` | 673,681,993 |
| `/opt/remote-codex-mcp` initial source copy | 51,743,751 |

The source desktop-broker mount directory was empty and was retained as an empty directory. No missing desktop mount was represented as restored storage.

Exact source image IDs were transferred and retained:

- Holdings: `sha256:9c9d295eb0a5afb447d8c780469b14af4885dbf24a1768f9f9112846be4dd77f`.
- Provider broker: `sha256:e9e9e6f8c9c1807ea62fdfaad63bddf168c75a5b02f3b81f10120be477a57a2e`.

The application runs as its original UID 10001. Initial catalog checks exposed unreadable credential files because target ownership/mode differed from the source. The original DSN mode `0440` and group 10001 were restored. The already identical shared B2 credential retained its bytes and received the source ownership `10001:10001` and mode `0511`. The catalog then opened successfully. Credentials remain outside Git.

## Actual Holdings and worker checks

| Check | Result |
| --- | --- |
| Holdings container health | Healthy |
| Unauthenticated catalog search | HTTP 401 |
| Existing gateway credential, real name search | HTTP 200, one existing observation |
| Existing gateway credential, metadata for that observation | HTTP 200 |
| Existing owner-gateway credential, real search and metadata | Both HTTP 200 |
| Provider API without its bearer | HTTP 401 |
| WebDAV without credentials | HTTP 401 |
| WebDAV with the existing Basic credential, depth-zero PROPFIND | HTTP 207, XML response |
| Native MCP initialize and tools/list | HTTP 200, nine tools |
| Native `codex_health` | Identified `propria-devbox-devbox-1` |
| A2A agent card | Advertises the Linode native address |
| A2A without bearer / with original bearer | HTTP 401 / HTTP 200 |
| OpenCode loopback and private socket, without credentials | HTTP 401 |
| OpenCode loopback and private socket, original Basic credential | HTTP 200, healthy, version 1.19.5 |

A real authenticated Workbench request was also verified through the deployed Holdings client: HTTP 200 and one existing occurrence. Its reported catalog coverage remains partial; the migration did not manufacture additional source coverage. Existing subject restrictions were preserved.

The main Holdings query limit remains 1 GB, with its original 3 GiB container ceiling. The provider broker retains its 128 MiB ceiling. An observed idle snapshot after real reads showed about 434 MiB for Holdings, 85.8 MiB for the broker, and 315.1 MiB for the existing devbox. These are observations, not guaranteed peak usage.

## Preserved native task and devbox state

The source native worker had zero queued/running tasks when frozen. Its final state copy completed at 18:17:44 UTC with 21 completed and 15 failed historical tasks; all 36 records and the existing bearer files were retained. The source Python 3.14 virtual environment was not reused on the target Python 3.12 runtime. A new venv uses the exact 29 source package pins, including MCP 1.30.0.

The restored devbox contains the existing worker helpers, OpenCode 1.19.5, CLI configuration/auth/session selections, and preserved unique work. Its existing read-only and workspace-write isolation selftests passed: UID 1000, no effective/bounding capabilities, NoNewPrivs enabled, seccomp enabled, isolated network, and enforced mount permissions.

The restored default `agent-sandbox` matched all 112 source entries. Nine existing worker objects were rebound only to that verified workspace's new device/inode identity. The other 14 historical objects retain their old desktop/worktree identities. Original markers remain in private recovery copies.

A non-generating request with the original worker credential returned HTTP 200 from LiteLLM's models endpoint, listed 802 models, and included the configured ultra model. The OpenCode and shared Codex keys matched. The restored OpenCode, Codex profiles, and root worker proxy were then retargeted to the local shared-network endpoint `http://litellm:4000/v1`, preserving keys and model selections. A second authenticated models read returned HTTP 200 with 802 models and both configured ultra/super routes. After confirming zero active native tasks and zero busy OpenCode sessions, only `propria-opencode-worker.service` was restarted. Its live authenticated configuration returned HTTP 200 and the new local provider URL; health remained true on version 1.19.5. These workers no longer depend on the OVH compatibility bridge. No model generation was performed.

## Scoped ContextForge changes

The current registry retained 26 gateways, 17 virtual servers, 202 tools, and 217 server/tool associations.

At 18:29:16 UTC, the ten existing Holdings tool URL fields changed from `http://100.91.190.107:9495/` to `http://holdings:9495/`. At 18:30:08 UTC, the existing native worker gateway, nine tool URL fields, and three A2A endpoint fields changed from `100.91.190.107:8787` to `100.124.0.81:8787`.

Both transactions required exact old URL predicates and expected counts, then compared every non-URL field before committing. IDs, encrypted credentials, grants, associations, and other configuration were unchanged.

| Live ContextForge check | Result |
| --- | --- |
| Holdings read virtual server | 13 listed tools; `holdings-search` returned HTTP 200 with a real catalog observation |
| Agent-workers virtual server | 12 listed tools; native health returned HTTP 200 and identified the Linode devbox |
| Verification session logout | HTTP 200 |

The native administrator credential listed zero tools in the Holdings Personal virtual server. Its visibility and authorization were left intact. The backend's existing owner-gateway credential was independently verified; an owner-scoped virtual-server session was not substituted or fabricated.

ContextForge is authoritative on Linode. Its private names work. Public MCP DNS remains pending the separately rejected approval step; none of these backend changes bypasses that boundary.

## Separate LiteLLM agent registry

The effective running LiteLLM database was verified as `probata-db:5432/litellm_admin`. It contained one registered agent, `devbox-worker`, ID `d23b2ec8-9122-4b08-9f6f-f53446040558`.

At 18:43:35 UTC, only `agent_card_params.url` changed from `http://100.91.190.107:8787/a2a/` to `http://100.124.0.81:8787/a2a/`. The transaction required the exact ID, name, and old URL and verified equality of every other agent field. Model, key, identity, encrypted authentication, and access configuration were preserved.

The running authenticated LiteLLM management API returned HTTP 200 and the new native URL afterward. No LiteLLM restore, process restart, or inference test was performed.

## Dawarich identity check

A read-only comparison against the current source Logto found 14 applications and no match for Dawarich's configured OIDC client ID. Dawarich's one existing user's provider UID does not match either Logto user, although one email matches. An issuer-only change therefore cannot preserve the current identity binding. No account, identity link, credential, or issuer was changed.

## Operational incident and recovery evidence

Installing `python3.12-venv` upgraded six host Python dependencies. Ubuntu `needrestart` automatically invoked a restart of the active Casebible restoration and current-core backup units at 18:18:51–52 UTC. Their owners were notified immediately after the cause was established. No Docker containers were restarted by that package operation.

The exact captured log is `/data/probata/migration-20261209/holdings-remote-mcp/python-venv-install.log`. The core/storage restoration records own the final status of those jobs. Further package operations during active migration jobs require invocation-scoped list-only restart handling and explicit coordination of any necessary restart.

Private transfer, registry, identity, and rollback receipts are under `/data/probata/migration-20261209/holdings-remote-mcp/`. Relevant records include `transfer-receipt.json`, `holdings-registry-retarget.json`, `remote-registry-retarget.json`, `litellm-agent-retarget-receipt.json`, and `dawarich-logto-readonly-check.json`. Full private environment files, bearer material, database connection strings, and source state backups are outside Git.
