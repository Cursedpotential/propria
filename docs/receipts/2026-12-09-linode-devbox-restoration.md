# Minimal Linode devbox restoration — 2026-12-09

The existing headless devbox is running with restored CLI configuration, credentials, session history and remote-worker state. Historical work is preserved in private object storage. The canonical `/home/kasm-user/work/Propria` checkout was not included in the restoration selection.

## Live runtime

| Item | Restored state |
|---|---|
| Container | `propria-devbox-devbox-1` |
| Image | `sha256:b21d71a2edc0aea99f7ff9eea342ef53a6bfdfb95dee801ef90a01f0bc92c46e` |
| Existing image used as base | `sha256:76a6ef53fe00077530bf351dc621e8858ff52c98cf3a64edfc9a5994dc71f4fb` |
| Persistent home | `/data/probata/volumes/devbox/home` → `/home/kasm-user` |
| Persistent root worker state | `/data/probata/volumes/devbox/root` → `/root` |
| Container limits | Two CPUs; 3 GiB memory |
| Default process user | UID/GID 1000 |
| CLI versions verified | Codex 0.175.0; Claude Code 2.1.337; standalone OpenCode 1.19.6 |
| Existing headless OpenCode worker | Exact restored 1.19.5 runtime |

The existing image was extended with `iproute2`, `socat` and the worker's required `/usr/bin/node` and `/usr/bin/codex` compatibility links. Installed main CLI versions were retained. The public Dockerfile includes these dependencies for subsequent builds.

The root worker retained its original outer `CAP_SYS_ADMIN` and `apparmor:unconfined` settings for creating namespaces. The container is not privileged. Both live read-only and workspace-write selftests passed: UID 1000, zero effective and bounding capabilities inside the job, `NoNewPrivs=1`, seccomp mode 2, isolated network, and enforced workspace mount permissions.

No desktop/VNC or chat frontend was added. Native bridge/OpenCode supervision and the separately delegated NIM relay are recorded in their own receipts.

## Persistent state and checks

The cold selection contained 1,758,233,275 logical bytes; rsync transferred 1,543,841,374 bytes. It included Claude/Codex configuration and histories, agent configuration, existing SSH material, selected application settings, OpenCode worker configuration and exact runtime, the default agent workspace, and the root worker launcher/state. The small shared CLI helper was subsequently restored as well.

The existing target Go telemetry file was preserved on collision. A stale Unix control socket was skipped. Source npm/plugin caches, Linuxbrew, dependency trees and rebuildable environment directories were not copied into the running home.

Checks on the restored target established:

- Critical credential/configuration files and the three root worker helpers initially matched source bytes.
- All six Codex SQLite databases returned `PRAGMA quick_check = ok`.
- The `codex-litellm`, `claude-litellm` and `opencode-litellm` wrappers execute successfully.
- The default `agent-sandbox` matched all 112 source tree entries before nine worker session markers were rebound to the new filesystem identity. Original markers were retained.
- Fourteen other worker objects keep their original workspace identities. Their histories are preserved; they are not silently redirected to the current canonical checkout.

### Provider addresses

Existing provider addresses were moved from the OVH compatibility bridge to `http://litellm:4000/v1` on the existing `probata` network. The changes cover the OpenCode worker configuration, main/LiteLLM Codex profiles, shared CLI helper and root model proxy. Keys, models and isolation behavior were preserved.

An authenticated, non-generating `/v1/models` request from the devbox returned HTTP 200 with 802 model identifiers and both configured free Ultra/Super models present. After the exact OpenCode supervisor restart, its authenticated live configuration reported the same local endpoint and unchanged Ultra model.

The four existing CLI ContextForge URLs now use `http://contextforge:4444/servers/<original-UUID>/mcp`, preserving paths, headers and tool selection. The source profiles `contextforge-propria`, `contextforge-search`, `contextforge-storage` and `memsearch` were all disabled and remain disabled. Their configured `CF_MCP_CLIENT_TOKEN` was absent from the original container environment and selected source settings. An unauthenticated initialize probe returned 401; this is not reported as a regression of an enabled client. No token, role or replacement caller identity was created.

## Historical work and off-host recovery

Completed **2026-12-09 19:05:23 UTC** in the existing private Chicago `main` bucket:

`backups/propria/linode-20261209/devbox-recovery-20261209T184129Z/`

The filtered source inventory contains **1,617,500 entries and 68,112,695,497 regular-file bytes**. Additional embedded package-manager caches accounted for 230,255 removed inventory entries and 11,118,141,214 bytes. The full exclusion list is preserved in `inventory-summary.json`.

| Payload | Bytes | SHA-256 |
|---|---:|---|
| `historical-workspaces.tar.zst` | 23,441,321,971 | `f67cd6ea9af559873c9539fe5f9e9cae0cbbf278e541d6d796fb39cb03057d36` |
| `historical-inventory.jsonl.zst` | 20,979,279 | `412956fd0934130ba254d70bff993a97e702a7fc6d61c29eb4081cb6f5830246` |
| `cli-and-worker-state.tar.zst` | 628,697,061 | `6439462636f6b6b6d02ae3c33641df75235220900de19d19959453d23cf4ea00` |
| `git-recovery.tar.zst` | 294,888,064 | `a307e82176e265402e7f12ed5bf0b72f09f42b4f5adb3f64204d87d39fe7ebed` |
| `inventory-summary.json` | 26,228 | `d826f6a21bf3f81ebc45244942ace21f8e02beeaea08ef5fe34fb3cb0f56f2d5` |

Total payload: **24,385,912,603 bytes**, plus the manifest. Manifest SHA-256:

`ea3ac26cb954929dc04c09548919d0bfb39f0e414d867896323c68a49fff2cad`

The historical tar stream went directly from OVH to private Chicago storage through bounded buffers on Linode. No large local recovery archive or hundreds of active checkouts were created. Tar preserved actual source paths, ownership, ACLs, extended attributes, symlinks and real hardlinks; separate files were not merged by content.

Most historical work directories were exported trees without Git metadata. The two actual work repositories each had one local commit. Their branch/commit inventory, binary staged/unstaged patches, untracked-file listings and bounded bundles were saved in `git-recovery.tar.zst`.

Every payload was read back in full and checked for exact size and SHA-256. Private upload ACLs were requested, the bucket ACL was owner-only, no bucket policy was present, and anonymous HEAD requests returned 403. E3 does not implement `GetObjectAcl`; the manifests state that limitation explicitly. A final prefix-scoped check found zero incomplete multipart uploads and required no deletion.

The source devbox was stopped at **18:19:04.512343379 UTC**, after the native bridge reported no queued or running work. It remained stopped throughout capture. Source originals, the filtered-out caches and the old container are preserved. Its Coolify auto-deploy setting was already false, with the existing `never-auto-deploy-devbox` watch path.

## Recovery records

A small recovery index is available in the target home at `/home/kasm-user/recovery/ovh-20261209/`. Recover selected historical work into a new directory; the current canonical checkout remains authoritative.

Private operational evidence is under:

- `/data/probata/migration-20261209/devbox/`
- `/data/probata/migration-20261209/devbox-recovery-backup/`

Public implementation: `deploy/linode/devbox.yaml`, `devbox.Dockerfile`, `backup-devbox-recovery.py`, and the existing remote-worker proxy/OpenCode configuration.
