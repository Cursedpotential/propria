# ADR: File tools run in their own general Linux environment; tools are callable independently; nothing hardwired

Date: 2026-12-03. Status: accepted (Matt, 2026-12-03 16:07-16:26 EST). Settled further at 16:27-16:30 EST (section at the end). Not built: the tools environment, the Go router and any tool choice. Lint and repair exist as a first step in the platform API (commits 4a1acb96c and aabaf577a). They are expected to move into the tools environment.

## Decision
1. **Own environment.** The file tools get their own deployment, the one place where a second worker is allowed. It is a general Linux environment in which anything can be installed. It is not a Go, Rust or Python worker. A Go router sits in front of it. Each tool can be called independently.
2. **Tools are not locked in.** For a given file or case, run a few small tools quickly, decide which is best for that case, and keep the others callable for the next task.
3. **Lossy repair is acceptable** because the original is always kept as the reference. A repaired copy may be worked from, provided the original can be recovered.
4. **Lint and repair run on demand**, not automatically at package creation.

## Framing
Matt, 16:26: "FROM THE BEGING THIS WAS A MODULE TOOLBOX FOR PROCCING DATA". This records his statement of what the system has been from the start: a modular toolbox for processing data. It is not expanded here.

## Matt's words (EST, verbatim)
- 15:51 (on repair) "we demonstrated it worked and yesterdaty it was called... but we want it on demand. should we lint the files qujickly before runnuing or on package creation even"
- 16:07 "well while were at grab the plub in fot json jsonl csv html might as well grab a md formatteer maybe also markdownit or something to go md-html and back and pretty sure thats the main file types we are dealing with, or get the surreal lsp and sql"
- 16:08 "we did have a tolbox at point" / "idk wgere it went"
- 16:19 (on the 2026-12-02 removal of the tool hub) "yes i was frustrated lol and there was an explosion of container creep.. I was in tear it all fucking down and then. Whatever ends up broken well fix it. mood I wasn't particularly fond of that deployment anyways."
- 16:22 "I will want these to be able to be called independently."
- 16:22 "So this is the one place where I'm going to say if you want to create a 2nd worker. You can."
- 16:22 "Just make it a. Don't make it like a worker per se. Negative environment. Alpine fucking container with a. Actual Linux base. That way. It's not a Go worker or a Rust worker, a Python worker. It's an environment in which anything can be installed."
- 16:22 "With a go router."
- 16:22 link only: https://github.com/danielgtaylor/huma/blob/main/README.md (named as the router; not confirmed as a decision)
- 16:23 "Try different repair tools so if we get a different result, but that is also why we're keeping the original. We can work from the fucking lossy one, as long as I have the original reference back to."
- 16:25 "Like I said, we might. There will always be one offs or something that's different. One particular variation of the file is better served or repaired with 1 tool, or better parsed with one tool or better OCR, D with one tool. But then if you switch over to it, different format of that or different dialect or whatever, it might get a completely different result. So to lock yourself into a particular tool. When they're small, cheap and easy. This doesn't make sense. Run a couple really quick. Decide on the best one for that particular use case. We know which one is best, but we also have others to call on for the next task because the next task when we do like an XML, that's for. Something else? I don't know what else it would be used for, but if it's something else. It might give a completely different result."
- 16:26 "NOTHING SHOULD BE FUCKING HARDWIRED"
- 16:26 "FROM THE BEGING THIS WAS A MODULE TOOLBOX FOR PROCCING DATA"

## Current state (facts, not decisions)
- Lint: `POST` and `GET /v1/sms/sources/{id}/lint` (strict lxml read). Both SMS backups pass: November 9,841 records in 31 s; October 9,263 in 26 s. The result is stored in `.PACK/lint.json`.
- Repair: `POST /v1/sms/sources/{id}/repair`. The original is kept as `<name>.bak`, the repaired XML takes the original name, and the result is stored in `.PACK/repair.json`. Tested only on a small broken sample, where a bare `&` was dropped. Never run on a real file.
- Open, not decided: the exact worker-to-environment RPC mechanism, and whether lint and repair move into the environment (they stay in the platform API until it is live). Settled since, see the 16:27-16:30 section: base image Debian slim, Huma as the outside router, no HTTP inside the platform. Open work is tracked in Stele, not here.

## Settled 2026-12-03 16:27-16:30 EST (Matt, session d48de57f-b4b9-4152-98d4-b5b71453647b)

Matt confirmed these answers in chat. They settle the items that were open above.

1. **The tools environment doubles as an MCP server.** Its API is exposed on the tailnet through tsnet. ContextForge converts that API into MCP, so agents get the tools as available tools.
2. **Base image: Debian slim.** This supersedes the Alpine wording in the 16:22 words above.
3. **No HTTP inside the platform.** Between the platform and the tools environment the link is RPC or a Unix pipe. Matt's last word on the tailnet question was "LIKELY JUST BE ON THE DOCKER NET" (16:30): the platform's worker reaches the tools environment over the Docker network on the same host. The word is "likely", so treat the placement as his expectation until verified (see Not verified).
4. **Huma is the Go router for the outside (HTTP/OpenAPI) face.** Matt answered "yep" (16:30) to whether github.com/danielgtaylor/huma is the router.
5. **Today's lint and repair routes stay in the platform API** (commits 4a1acb96c and aabaf577a) until the tools environment is live.

### Matt's words (EST, verbatim, in order)
- 16:27 "YES BECAUSE LIKE I SAID THIS IS GONNA DOOUBLE AS A MCP SERVER SO THEY BECOME AGENT AVAILABKLE TOOLS"
- 16:27 "TIE IN TSNET"
- 16:28 "MAKES IT EASY TO EXPOSE THE API TP CF CF CONVERTS THE API TO MCP"
- 16:28 "DEBISAN SLIM"
- 16:29 "IN PLATFORM DONT USE HTTP"
- 16:29 "USE RPC OR UNIX PIPE"
- 16:29 "DOES IT EVEN NEED TO CROSS THE TAIL NET?"
- 16:30 "LIKELY JUST BE ON THE DOCKER NET"
- 16:30 "THEY CAN STAY TILL THIS GOES LIVE"
- 16:30 "yep"
- 16:31 (his statement of what this is for) "cause this was always supppsed to be the heart of the system A big ass toolbox. To cover anything we might need to do. With an execution space. And curated workflows to handle. General tasks."

### Assistant's additions (not Matt's words)
- Inside the container: Unix pipes between the Go router and the tools.
- Worker to router: RPC, with gRPC suggested.
- "CF" in 16:28 read as ContextForge, the gateway already running as Coolify app `exec-contextforge`.
- The tools environment placed on ovh-files beside the worker.
- The existing tag:docker tsnet key at `~/.secrets/tsnet-authkey` used for the tailnet face.
- Lint and repair become worker steps when they move into the environment.

### Not verified
- Which Docker network the worker is on under Coolify, and whether a second app can join it.
- How ContextForge registers a new API.
- Which server ContextForge runs on.

Status: nothing of the tools environment is built.

## Settled 2026-12-03 16:33-16:37 EST (Matt, session d48de57f-b4b9-4152-98d4-b5b71453647b)

Matt's answers on where the toolbox lives and how tools are found. Nothing below is built yet. This section narrows Decision 1 above: the environment is built by growing the existing `mcp-runtime`, not as a separate deployment.

1. **Grow `mcp-runtime`, with tweaks.** Stele TASK-301. Code: `modules/Probata/probata/modules/engine/cmd/mcp-runtime/`. Image: `deploy/docker/mcp-runtime/Dockerfile`. Coolify app `mcp-runtime`, uuid 8o8h2iovumfh766cnewuzazw. Tailnet node `mcp-runtime`. Matt, 16:37, asked whether to grow it or build a separate environment: "seems lkike that one will work with tweaks"
2. **Tools describe themselves; the router finds them.** A hand-edited list of servers is not the end state. Matt, 16:34 (quoting the assistant's line "Nothing hardwired: Yes in spirit: servers are listed in a config file, not in code."): "-- I imagine there's a better way. I mean. At the very least we could docker exec into it."
3. **A general "run a command in the environment" capability is itself a tool.** Used programmatically; Matt does not want to type into a container. Matt, 16:35: "I mean, yeah, that's fine. I don't want to actually go in and docker exec and actually type the shit out. Programmatic is great. And to be honest, that should in itself be a tool."

### Matt's words (EST, verbatim, in order)
- 16:33 "This is very likely going to be. Some MCP server runtime." and "our new custom"
- 16:34 (quoting the assistant's line "Nothing hardwired: Yes in spirit: servers are listed in a config file, not in code.") "-- I imagine there's a better way. I mean. At the very least we could docker exec into it."
- 16:35 "I mean, yeah, that's fine. I don't want to actually go in and docker exec and actually type the shit out. Programmatic is great. And to be honest, that should in itself be a tool."
- 16:37 (asked whether to grow the existing `mcp-runtime` into the toolbox or build a separate environment) "seems lkike that one will work with tweaks"

### Current state of `mcp-runtime` (facts read 2026-12-03 from its handoff, README and Dockerfile)
- Go program of 216 lines on tsnet with the tag:docker key.
- Image `node:22-bookworm-slim` with the Go binary, Node (npx) and uv (uvx).
- Servers are listed in `/srv/mcp/servers.json`, added by editing that file and restarting.
- Three ContextForge gateways and virtual server `custom-runtime` with 30 tools.
- Runs on ovh-app. The engine module is on Go 1.26.6, which meets Huma's requirement.

### Tweaks needed against the rulings above (not built)
- Run plain tools, not only full MCP servers.
- Self-describing tools, discovered by the router instead of read from the servers.json list.
- The inside door over the Docker network, by RPC or pipe. No HTTP inside the platform.
- It sits on ovh-app while the worker and data are on ovh-files. Placement to be checked against the 16:30 "likely just be on the docker net" word.
- No Huma / OpenAPI face yet.
- No system tools (DuckDB, OCR libraries) installed.

### Assistant's additions (not Matt's words)
- Each tool in its own folder with a small description.
- Every run is recorded.
- "install" and "list" are also tools.
- The run capability is reachable only on the tailnet and the Docker network.

## Settled 2026-12-03 16:37-16:45 EST (Matt, session d48de57f-b4b9-4152-98d4-b5b71453647b)

Matt's answers on how the toolbox runs untrusted work and whether that work keeps state. Nothing below is built yet.

1. **What we deploy is self-hosted. Free outside APIs are used (cost).** This corrects an earlier assistant statement that cloud modes such as docstrange's free tier were ruled out. They are allowed.
2. **The toolbox sandbox is stateless.** Each untrusted run gets one input, a clean temporary folder and time and memory limits. It cannot see keys or other case files, and it is wiped afterward. No sandbox product (Daytona, E2B, Runloop) is adopted now. Runloop is hosted-only and is out.
3. **An agent can have a persistent workspace.** A workspace is a named folder on the toolbox's persistent storage that a run can attach read-write. Everything else about the run is still thrown away.

### Matt's words (EST, verbatim, in order)
- 16:37 "agent runtime also?" (asked whether the toolbox is also where agents run. The assistant answered that the agent's loop lives elsewhere and the toolbox is where its work is executed. Matt did not object and moved on.)
- 16:38 "have an agent do it do not do it your self sonnet if it can handle ut" (the build is delegated to a Sonnet agent)
- 16:38 "so we need a sanbox"
- 16:39 "ill find one"
- 16:40 "never proiperly deployed" / "part of the kasm debacle" (about the September sandbox image: never properly deployed, part of the Kasm attempt. Nothing to bring back.)
- 16:42 a picture naming Daytona, E2B and Runloop, with "???"
- 16:43 "any thinfg we do will be self hosted"
- 16:43 "but do we nee stateful?"
- 16:44 "we use free apis"
- 16:44 "Don't lecture me, I know, but I'm fucking broke."
- 16:44 "idk what do we need"
- 16:45 "give the agenrt a persistant workspace?"
- 16:45 "ok" (to the assistant's design below)

### Assistant's additions (not Matt's words)
- The jail inside the container: bubblewrap or nsjail. A small separate container is the fallback if a jail cannot run under Coolify's defaults. Not verified.
- Named tools are trusted. Only the general run tool is sandboxed.
- Workspace create, list and remove are tools.
- A size limit per workspace.
- The run log names the workspace.

### Not verified
- Whether bubblewrap or nsjail runs under Coolify's default settings.

### Status
Nothing in this section is built. A Sonnet agent is building the first toolbox version on `mcp-runtime`: tool discovery, Huma routes, and the lint, repair and run tools. Code and tests only, no deploy. Its run tool is unsandboxed, so it stays off the live deployment until the sandbox exists.

## Settled 2026-12-03 16:58-17:06 EST: final placement; REPLACES the earlier placement notes (Matt, session d48de57f-b4b9-4152-98d4-b5b71453647b)

This section replaces the placement notes in the earlier sections of this ADR: the worker on the same Docker network, the toolbox on ovh-app (16:33-16:37 section, "Tweaks needed"), and the toolbox moved to ovh-files beside the worker (16:27-16:30 assistant addition). Those notes are superseded. Where this section is silent, the earlier sections still stand.

### Final layout
1. **Two identical toolbox copies.** One copy of the same image with the same tools runs on ovh-app for spiky, short runs. A second copy runs on ovh-files for heavy, long runs beside the data. Each copy has its own tsnet node.
2. **The worker stays separate.** The worker stays on ovh-files with its own tsnet node and its own sandbox. It calls the toolbox over RPC on the tailnet. The runtime has an RPC route as well as the HTTP/OpenAPI face. The idea of putting the tool execution inside the worker is dropped.
3. **Copies stay identical without rebuilds or manual copying.** Matt does not want to rebuild the image to add tools (17:04 "I don't like that whole rebuild idea anyways in general") and does not want manual copying (17:04 "I don't like that idea").
4. **Outside face.** Both copies advertise one shared tailnet service name. ContextForge is pointed at that one name and reads the API description there. Tailscale sends each call to a copy that is up, so failover lives in the tailnet. The workstation's MCP client points at ContextForge.

### Matt's words (EST, verbatim, in order)
- 16:58 "no put the worker on apps only way it can use the docker network" then "\hold on\"
- 16:59 "why 2??? oh the agent worker!!"
- 17:00 "ok so worker can call the tools leave Him on files if something's gonna need to be an extended use of. Resources it's better on files. Apps is better for spiky things because it's lower on resources. So. Runtime on apps, worker on files and worker will just have to use the API or RPC, whatever it can use the fastest available transit that it can use."
- 17:00 "Both get their own TS net."
- 17:01 "Well, make sure that there's an RPC route there too. But is there no way to like? Extend that execution over to the other side."
- 17:02 "Do we just hijack the agent worker? Instance or container to kind of. Steal a little bit of space and tool execution room from it."
- 17:03 "And both TS not and context forge have designs and shapes for failover or high availability so."
- 17:04 "OK do we rebuild the worker? Or do we build it in a way where it just projects what is on the other server somehow? Like a clone automatic clone thing? Or do we do it manually? I don't like that idea."
- 17:04 "I still have to give the worker a sandbox too. So like, I don't like that whole rebuild idea anyways in general."
- 17:04 "Didn't the worker just needs to stay separate? We'll give him his sandbox and he can live elsewhere. That way these stay cloned and identical copies of each other, I guess."
- 17:05 "Now as far as externally. For calling it as an MCP tools from you know here from the workstation. How is that going to function? Where is it gonna point?"
- 17:05 "Well, I know that where is context forge gonna look for it at?"
- 17:06 (answering the assistant's Option A: both toolbox copies advertise the same tailnet service name; ContextForge is given that one name and reads the API description there; Tailscale sends each call to a copy that is up; failover lives in the tailnet) "I like it."

### Assistant's additions (not Matt's words)
- Tools are synced from the repo on start and on rescan.
- Per-tool dependencies install themselves onto a persistent volume (uv, npx, standalone binaries, a folder-based environment manager), so the image is a thin fixed base.
- Where a run executes is chosen by tool description, caller request or input size.
- The service name "toolbox".

### Not verified
- Whether a tsnet program can advertise a shared tailnet service itself.
- How ContextForge registers an OpenAPI-described API.
- Whether a sandbox jail (bubblewrap or nsjail) runs inside a container under Coolify's defaults.
- Whether the worker already has its own tsnet node.

### Status
The first toolbox code is committed (c59932918: discovery by folder, Huma routes, run log, xml-lint, xml-repair and run tools). It is NOT deployed. Nothing else of this layout is built.

## Settled 2026-12-25 15:06-15:15 EST: Ubuntu-lite tool & agent runtime with Workbench storage mounts and cross-host workspace bind mount

### Matt's words (EST, verbatim, in order)
- 15:06 `"we should have a bind mount on all thopse machines for adding fiiles like thar but wyd"`
- 15:06 `"we already had a dev env on the vps"`
- 15:12 `"we will need if we dont have one a tool and agent runtime ubuntu lite ccontainer with all the same storage mounts as tge workbench where this work can be executed "`
- 15:12 `"and the the tools will also be called able as mcp tools"`
- 15:15 `"/karpathy-guidelines /agent-development "`

### Requirements settled (extends KNOW-321 and TASK-301)
1. **Ubuntu-lite tool and agent runtime container with Workbench storage mounts.** One Ubuntu-lite runtime container must carry the same storage mounts as the Workbench (`propria-platform-api` / `propria-proffer-worker`: `/srv/storage`, `/mnt/cell-vault`, `/data/probata/volumes/{workbench,ingest,ingest-staging,proffer}`, `/data/probata/run/studio`) so verification, extraction, and data-processing work executes directly inside that environment against identical paths.
2. **Tools exposed as MCP tools.** Every tool in that runtime must also be exposed and callable as MCP tools.
3. **Cross-host workspace bind mount.** All relevant VPS hosts and the runtime container need a shared bind mount for adding/syncing files directly rather than ad-hoc tarball copies.

### Observed live baseline (2026-12-25 on `linode-propria`)
- `cayf8krsx95d2qbzbvzhtnih-mcp-runtime-1` (`node:22-bookworm-slim`, Coolify `8o8h2iovumfh766cnewuzazw`) currently mounts only `/data/probata/volumes/mcp-runtime -> /srv/mcp`, `servers.json`, `tsnet-authkey`, and `gdrive/oauth.json`. It has neither an Ubuntu-lite runtime base nor Workbench storage mounts.
- `propria-devbox-linode-devbox-1` (`propria-devbox-linode:adoption-b38fe75e8844`) is the legacy Kasm devbox (`/root`, `/tmp`, `/home/kasm-user`, `/mnt/cell-vault` RO), lacking Workbench storage mounts and MCP serving.
- Host `/mnt/holdings-desktop-broker` (`//100.65.61.2/platform-workspace`) is mounted only on `linode-propria`, not inside either container and not on the Hetzner nodes.
- Status: not built yet (tracked for confirmation before execution).
