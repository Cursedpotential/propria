# SurrealDB Studio delivery status — 2026-10-30

By Codex, Studio delivery subagent. Evidence checked on 2026-10-30. This receipt records a failed delivery target and the actual supported distribution findings; it does not claim a working Studio server portal.

## Latest owner correction — 2026-10-30

The owner subsequently authorized leaving Studio installed in Kasm while downloading the Windows desktop edition, and requested retirement of the old Surrealist container plus repair of devbox login. This supersedes the earlier rejection of retaining the Kasm installation below. The parent owns Surrealist retirement; this subagent did not stop or remove that service.

**Retirement readback:** the parent stopped existing Coolify service `jxh28zhi8i1o94wcznpvhjbn`; this subagent independently read back its status as `exited`. Its configuration/files remain preserved. The obsolete Homepage Surrealist tile was removed in commit `61fa757620fd6f9160eb02d5b0bf258dbe9afd9c`, deployed through existing portal application `tvnv932wjspjd6xj8uvb2r0f` in deployment `1hkwpey8mnicpdevo5bxhjko`. Both portal containers are healthy, their configuration bytes match the commit, and actual Kasm Chrome DOM readback finds zero Surrealist links. See the linked access receipt for full deployment evidence.

Kasm Studio remains installed at 1.11.0, but a working application screen is **not verified**. Retrying with an explicit browser subprocess path and with the inherited sandbox override absent produced the same `/opt/SurrealDB` exec failure. An unprivileged user-namespace check failed (`write failed /proc/self/uid_map: Operation not permitted`), so the namespace-sandbox alternative was not launched. No `--no-sandbox` workaround or container security change was made. All attempted Studio processes exited.

See [DEVBOX-ACCESS-20261030.md](DEVBOX-ACCESS-20261030.md) for the separate access findings. Installed software, HTTP access, WebSocket access and a usable desktop/application are distinct acceptance states.

## Earlier owner target and result (retained history)

The owner wants **Docker-hosted SurrealDB Studio as a server portal**, using the existing admin service. A desktop installation in Kasm does not satisfy that request. The parent explicitly stopped the desktop approach when the owner clarified this. No further desktop launch workaround was attempted after that instruction.

**Current result: Studio is not deployed as the requested server portal.** No official supported Studio Docker image or self-hosted web distribution was verified. Do not rename the old Surrealist portal and report that as Studio.

## Earlier deployed service (before the retirement above)

- Coolify service: `jxh28zhi8i1o94wcznpvhjbn` on `ovh-files`.
- Compose service: `surrealist`; configured image: `surrealdb/surrealist:latest`.
- Tailnet binding: `100.91.190.107:8095:8080`.
- Existing portal: <https://surrealist.tilapia-skilift.ts.net>.
- Parent's current HTTP readback from port 8095 returned `<title>Surrealist</title>`. This is the old product, not a verified Studio deployment.
- The service, routing, databases and containers were not changed during this subtask.

## Official distribution evidence

1. [Official Studio introduction and FAQ](https://surrealdb.com/blog/introducing-surrealdb-studio) describes the hosted web app and desktop distributions, requires a SurrealDB account for Studio, and says an alternative experience focused on self-hosted use is being worked on. Connecting Studio to a self-hosted **database** is different from self-hosting the **Studio application**.
2. [Official Studio page](https://surrealdb.com/studio) links the web app and offers macOS, Windows and Linux desktop downloads. Its server-rendered release metadata was `latestVersion: 1.11.0` in this check.
3. [Official Surrealist repository](https://github.com/surrealdb/surrealist) identifies Surrealist as superseded and keeps the repository for historical reference and maintenance. It does not establish a Studio Docker upgrade path.
4. [Official Docker Hub organization](https://hub.docker.com/u/surrealdb/) and the live namespace listing API returned five repositories: `surrealdb`, `discord-bot`, `surrealist`, `surrealmcp`, `surrealdb-enterprise`. The listing had no next page and no Studio repository. This supports **no official image found**, not a universal claim that no private or future distribution exists.

Do not invent `surrealdb/studio`, Dockerize a desktop application as a substitute, expose private databases publicly, or replace the user's self-hosted requirement with an external account workflow without agreement. A supported Studio self-host release/artifact remains the blocker for the requested direct image replacement.

## Wrong-target desktop installation retained for accountability

Before the owner correction reached this subagent, Studio was installed inside the already existing Kasm container. This was the wrong delivery target.

- Existing container: `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`; architecture `x86_64`.
- Official artifact derived from the Studio website's download component: <https://download.surrealdb.com/studio/v1.11.0/surrealdb-studio_1.11.0_amd64.deb>.
- Installer: `/home/kasm-user/Downloads/surrealdb-studio_1.11.0_amd64.deb`.
- Size: `109701792` bytes.
- SHA-256: `40ec46e4311bb95986ace699bbb66e7c59c79d79fd09b83965bcd710c09e7a4f` (locally computed; not claimed to be a separately signed vendor checksum).
- Package readback: `surrealdb-studio 1.11.0 install ok installed`.
- Apt outcome: one package installed, zero upgraded, zero removed; no autoremove performed.
- Installed application: `/opt/SurrealDB Studio/surrealdb-studio`; launcher `/usr/bin/surrealdb-studio`; desktop entry `/usr/share/applications/surrealdb-studio.desktop`.
- First launch on Kasm display `:1` exited `-5`: packaged Chromium sandbox helper was root-owned mode `0755` and required `4755`.
- Helper mode was corrected to `4755` as named by the application's error. Second launch exited `133` with `LaunchProcess: failed to execvp: /opt/SurrealDB` and a zygote initialization failure. No `--no-sandbox` workaround was used.
- Both launch attempts terminated. Neither produced a working Studio screen, database connection or graph. Launch log: `/home/kasm-user/.local/state/propria/studio-launch.log`.
- Package and installer remain preserved; no uninstall or deletion was attempted after the owner correction. The unsuccessful launch attempts requested a loopback-only debugging port, `127.0.0.1:9338`; no successful listener or user-facing screen was verified.

No new container, cloud account, database, migration, data write, credential, host restart or server-portal deployment was created by this subtask.
