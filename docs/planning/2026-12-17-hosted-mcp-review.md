# Hosted MCP review · 17 December 2026

[Unified Thinking](https://chatgpt.com/mcp-app/asdk_app_6b188c6cfa408191868fa21da3b78c3c/think-private-upstream-graph-open) → Memory → **MCP apps · deliverables, gaps and acceptance · 17 Dec**. Use **Load older nodes** to see the root if the view first shows 50 nodes. Search for a product or “Verification”. The verified graph has 60 records, 66 links and no isolated nodes. It includes the command guide as a source document and a memory successfully recalled with its source link. The graph keeps the original finding, the proposed change and the test separate. The newer ChatGPT records revise provisional results. Access requires the existing account.

The review covers the ten active products. Seafile is paused. Holdings and the runtime demos are outside this list. Previously installed extras remain on the account. Each product received a ChatGPT check. Depth varies, especially for writes and file processing.

## Evidence and remaining work

### 1. Unified Thinking

One existing app for decisions, commands, saved runs, graph edits, evidence and export.

**Observed before the check** — 3.1.0 has 30 default methods, 22 operations plus three front doors. Both Codex paths saw the same graph. Refresh on an open graph missed a new run until reload.

**Approach** — Preserve the workflow and graph app. Expose discovery, execution and graph open. Load skills on demand and offer explicit workflow commands. Refresh catalog and selected graph together.

**Acceptance test** — Open an old run, create and resume a new one, edit a node with evidence, search, refresh, export and read it from Memory through the same app.

**Verified scope** — In ChatGPT, v3.1.1 has one visible Think skill and the original connection. A new editor record changed 44 nodes to 45. Refresh, an independent search and a linked read found that entry. The decision run resumed as complete and its permanent export reopened with 11 entries and 11 links.

**Basis** — Propria e6b123011 · modules/think/code_mode.go, graph_app.go, ui/src/bridge.ts

### 2. SurrealDB

Keep the working three-tool database and graph application as the reference.

**Observed before the check** — 33 hosted skill results, including the five specialist roles. Live query confirmed analysis/main. Multiple similarly named gateway URLs are not interchangeable.

**Approach** — Preserve the original app and exact target selector. Reuse ranked skill lookup, inline examples and scoped execution.

**Acceptance test** — Verify a reversible edit in the mesh UI with a fresh read through the same connector and check each authorized target separately.

**Verified scope** — ChatGPT loaded Propria Analysis in Network layout with four nodes and three links. Selecting a tag loaded Edit node from analysis/main. No existing analysis record was changed. Unverified here are a UI save and coverage of every database.

**Basis** — SurrealDB 2.3.0 · Engram conv_CRJq2Qz8UeQI5djY9zIEM

### 3. ContextForge

One hosted operator workspace including skills, documentation, settings and server management.

**Observed before the check** — Two client registrations had identical 22 IDs. Only one ChatGPT installation. Eight guides retrieved, both skill pages checked and 167 files matched after newline normalization.

**Approach** — Keep the ChatGPT connection and serve instructions through search and execute. Retire the duplicate Codex binding and avoid local skill copies.

**Acceptance test** — In a fresh client see one connector and three tools. Find code-mode guidance, load it and list actual gateway connections.

**Verified scope** — The pinned ChatGPT app inspected Agent Workers and opened the mcp-spec guide in Skills. The two duplicate paths were client registrations. A fresh Codex session has not been inspected. Existing sessions can retain cached tool lists.

**Basis** — ContextForge hosted server.py · private app and Codex config comparison

### 4. Coolify

One administration app for read-only native inspection and explicit CLI or API actions.

**Observed before the check** — 98 model tools are registered despite hosted CLI guidance and execute. Instructions and the saved connection use different URL formats.

**Approach** — Group the native and CLI operations behind one searchable catalog. Separate read and action permissions. Preserve the existing controller and keys.

**Acceptance test** — Look up a real deployment through CLI and API, compare its commit and perform only a separately authorized change with readback.

**Verified scope** — Hosted CLI and API returned running:healthy for the identical application. Deployment idnwjvy3qbes1jczsv7gf3uo returned finished. The 98-tool catalog still needs conversion with native read parity. ChatGPT independently returned running:healthy for both reads after the reader rollout.

**Basis** — Live Coolify CLI skill and connected tool inventory

### 5. Court Filing System

One document picker with selectable previews, field inspection and form preparation.

**Observed before the check** — Two installed entries share the title. One holds the connection. Motion search returned 79 forms, not proof of selection or filling.

**Approach** — Keep one identity and pair the working picker with the relevant skills. Verify which package carries each feature before retirement.

**Acceptance test** — Find a real form, select it, preview its fields and read back a prepared draft without filing.

**Verified scope** — The connected app found MC01, inspected 51 fields and returned page one of a two-page PDF with matching SHA-256 8864df3544b4bfab5c2b88754aa9af53daaa9a062a4845ed0245ffc40e52f484. In ChatGPT, the picker showed six matches, accepted the Summons selection and rendered a 952 × 1232 page image, page 1 of 2. No draft was created or filed.

**Basis** — ChatGPT Settings and court search response

### 6. Docstore

Search, open and cite an exact document through one hosted connection.

**Observed before the check** — Six tools dispatch 60 operations. The picker advertises a thread entrypoint. A stand-alone global launcher was not verified.

**Approach** — Keep scoped retrieval and the picker. Unify discovery and execution only if the existing preview and exact source link survive.

**Acceptance test** — Open a search result and confirm the displayed version and citation agree with its source.

**Verified scope** — Search and get agreed on the document ID, title and path for propria/docs/planning/2026-11-04-cloud-session-access-option-c.md. In ChatGPT, the prefilled picker returned six results after Search. Selecting the matching title showed the same path, record ID and preview. Add reference was visible and left unused.

**Basis** — Docstore 0.8.1 capabilities

### 7. Agent Workers

Delegate and monitor a hosted task through a single ChatGPT connection.

**Observed before the check** — The gateway returned 12 operations and a running devbox. No matching installed ChatGPT app was present.

**Approach** — Expose job commands and status in one workspace. Keep start and reply distinct from read-only polling and preserve the existing bridge.

**Acceptance test** — Submit a real bounded read-only task, poll to completion, reopen and match the result and task ID in ChatGPT.

**Verified scope** — Added the missing ChatGPT connection through named Logto OAuth. The workspace reported a ready bridge. The hosted apply operation submitted read-only task 692ff0b7-1614-4730-9c42-2016e4891891 and ChatGPT read back completed with Node v22.23.5 and Python 3.12.3.

**Basis** — Agent Workers hosted codex-health and client inventory

### 8. People Discovery

Private source review, ingestion, notes and a document reader.

**Observed before the check** — Watch data and four source records passed. The separate reader passed a gateway check. The full reader workflow still needs UI verification.

**Approach** — Keep documents in app-only metadata. Prefer direct access to the document reader over a generic operations panel.

**Acceptance test** — Open an imported version, select a page and verify original identity without exposing raw contents in chat.

**Verified scope** — ChatGPT reproduced the reader launch failure. The generic code panel returned a text acknowledgement. The gateway filtered app-only operation names from discovery. After deployment 1794a3a, ChatGPT opened the original private reader, listed four source versions and displayed page 1 of 1 for an existing source. Download original, Save note, revision selection and export controls were visible. No private text was copied into this report.

**Basis** — propria-plugins 4ccac124 · discovery workspace

### 9. File Toolkit

Inspect, convert, extract and repair files through one app.

**Observed before the check** — Inspection and derivation catalog loaded. A catalog read did not demonstrate conversion.

**Approach** — Surface file selection, inspection, output and verification as commands. Leave schemas behind search.

**Acceptance test** — Verify a real non-sensitive input, transformation and output readback, preserving the source digest.

**Verified scope** — The ChatGPT app showed eight operations and the repair catalog. Inspection requires a staged input name. Derivation requires its verified digest and explicit approval. No private file was transformed.

**Basis** — File Toolkit repair_catalog live ChatGPT result

### 10. Drive Triage

Inventory and organize authorized Google Drive roots.

**Observed before the check** — One account was listed. Enumeration did not prove nested reads or current grants.

**Approach** — Identify account and root, read-only listing and preview first. Keep an explicit change path.

**Acceptance test** — List a nested folder and verify one file by provider ID and version. No broad move test.

**Verified scope** — ChatGPT listed one connected account. The index reported zero files and complete=false. Nested file identity and organization could not be verified from that index. No files moved.

**Basis** — Drive Triage list_accounts live ChatGPT result

## How the compact app works

The supplied agent-codemode-main.zip has SHA-256 `31d635c7eaa91db390bb991bf5a657357434ad85cbfe7378b67dd07c75a5e0c3`. Its registry discovers and calls operations, its meta-tool provider searches and executes, and its executor isolates programs. Those boundaries informed this review. The [Cloudflare implementation](https://developers.cloudflare.com/agents/api-reference/codemode/), [FastMCP transform](https://gofastmcp.com/servers/transforms/code-mode) and [Anthropic example](https://www.anthropic.com/engineering/code-execution-with-mcp) also separate discovery from execution. The UI launcher remains directly callable so ChatGPT can render the resource. A nested tool returning text cannot launch an interactive app on its own.

Thinking publishes **graph_open**, **think_code_search** and **think_code_execute**. Search can return a matching schema or dispatch an individual read. Execute can dispatch an operation or run a bounded JavaScript program with variables. The gateway may prefix names for routing. The 22 operations include graph creation, linking, revision, export, memory, source documents, corpus access, steps, checkpoints and resume. The independent server retains compatible operations. ContextForge maps only the three public tools to this client.

The original ChatGPT plugin ID and connection were retained. One published skill routes requests such as **Think graph**, **Think sequential**, **Think tree**, **Think ReAct**, **Think methods**, **Think resume**, **Think memory** and **Think export**. The other five guides are byte-identical references. [MCP prompts](https://modelcontextprotocol.io/specification/2026-07-28/server/prompts) permit different client interfaces. These are chat instructions. Native slash-command registration has not been demonstrated.

## Protocol and host support

The [2026-07-28 core change log](https://modelcontextprotocol.io/specification/2026-07-28/changelog) describes stateless requests, server/discover, negotiated per-request capabilities, resultType, subscriptions and multi-round-trip input. The gateway checks used the compatible 2025-11-25 initialization path. This does not certify the newer protocol. Capture actual discovery, version, result shape and client behavior on each route before claiming support.

| [Official extension stage](https://modelcontextprotocol.io/extensions/overview) | Use in this fleet | Evidence or fallback |
| --- | --- | --- |
| Stable MCP Apps | Interactive workspaces and pickers | Open the associated resource directly. Call tools in the same app scope. |
| Stable OAuth client credentials and enterprise-managed authorization | Machine and enterprise deployments | Personal ChatGPT authorization was tested separately. No grant expansion for these options. |
| Beta Skills over MCP | Selectively load workflows and files | ContextForge served two pages of four guides. Use catalog search and guide retrieval for clients without discovery. |
| Beta Tasks and Events | Long running jobs and progress | Worker job IDs and explicit polling worked. Native Tasks and Events subscriptions remain unverified. |
| Beta Server Cards | Identify servers before connecting | A JSON health or name response alone does not establish conformance. |
| Experimental interceptors and variants | Validate changes and choose a Surreal workspace profile | Verify the actual negotiated wire methods, authorization and profile effect before relying on either. |
| Experimental extended annotations | Describe effects and trust boundaries | Keep real checks server-side. A read-only label alone is insufficient. |
| Experimental file uploads and filesystems | Handle staged files and scoped browsing | Preserve source identities and explicit writes. The File Toolkit catalog did not establish upload support. |

The [client matrix](https://modelcontextprotocol.io/extensions/client-matrix) lists partial ChatGPT skills support and webhook events. The [OpenAI reference](https://developers.openai.com/plugins/reference) describes model and app visibility, resources, display modes, and host context. Global entrypoints were exercised for the graph and operator apps. Thread entrypoints were exercised for Court and Docstore. Stable deep links, file handlers, structured settings, theme and locale behavior, fullscreen and picture-in-picture still require per-product checks. A sidebar entry, client pin, plugin identity and virtual server are separate objects. This review does not certify Claude, Gemini or every fresh Codex session.

## Recovery and scope

- [Thinking UI change](https://github.com/Cursedpotential/propria/commit/2d203092bfddd7825f4f31b1781816ada647a348) preserves the original decision workflow. The bound HTML digest begins `66f496025b01`. The prior UI and virtual tool membership were recorded before the change.
- [Worker integration](https://github.com/Cursedpotential/propria-plugins/commit/c1d0f5ed6622e4f84cd78c2e1dbc9ae96d7ecd1b) and [named route](https://github.com/Cursedpotential/propria/commit/7f0556c92920dd4c38d756f1fedc530c2ff25323) retain the existing devbox.
- [People Discovery launcher](https://github.com/Cursedpotential/propria-plugins/commit/1794a3a224ae34a69d69a57271aaf5677193f63a) was deployed through Coolify. This adapter matches the existing reader call in the upstream HTML. If the upstream changes that call, retest reader navigation and trusted tool scope. Restore the previous Git pin through Coolify if necessary. The standalone graph implementation remains with TASK-332.
- The map ID is `0de8084df98e493ea6d475390df89594`. The completed run ID is `2e43b01446194886a9698fc89cd1e64d`. Its hosted export is `6095ab5475c6d596a800dfdbb19b41d04bd18b077be9619fc891828fac008eda`. The run and exported snapshot each contained 11 entries and 11 edges.
