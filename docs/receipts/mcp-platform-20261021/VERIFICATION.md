# Focused MCP correction verification — 21 October 2026

Owner contract: smaller separately selectable hosted plugins, progressive discovery,
complete native capabilities, and fuller upfront exposure for Memsearch/Search,
Docstore and Family Court. The original large Propria connection is a working
fallback while focused installations are accepted. Think is the scoped restructuring
project. Family Court retains the existing mobile app, shared data and reference library.

## Deployed gateway

Source commit `5985ab2bfc5cf49c1afef9a5d26a80fe69724c1a`, gateway version `0.2.4`.
Coolify deployment `0a6izxszrmtvwyi3qdgp8s61` finished; the new container was healthy.
Authenticated initialize calls to the root and Docstore routes returned version 0.2.4.

The gateway no longer requires extra confirmation fields for ordinary native VIP
calls, progressive execute calls or the human runner. Optional caller-supplied replay
IDs and automatic duplicate-submit suppression remain. An explicit read helper is
still available; it does not turn the execute or native routes into read-only tools.
Generated write operations are no longer described as destructive simply because they
write. Existing authentication, native permissions and input schemas remain in place.

Validation: 54 backend tests passed, plus the runner's UI interaction checks. A real
Docstore flag update succeeded without gateway confirmation fields; independent
readback verified revision 2 and the exact owner-contract body. The receipt explicitly
reports `indexing_triggered: false`; this does not prove semantic indexing or delivery
to other memory stores.

## Complete live discovery audit

The final post-deployment audit completed without errors for all eight domains.
Every discovered tool was inspected. Original registered schemas, output schemas and
annotations matched, with zero mismatches. There are 346 unique discoverable native
tools/processes; domain memberships total 348 because two tools appear in more than
one domain. Every original non-launcher fallback tool has a focused replacement.

| Domain | Tools upfront, including helpers | Discoverable native tools/processes |
| --- | ---: | ---: |
| Admin | 5 | 43 |
| Storage | 5 | 28 |
| Platform | 5 | 13 |
| n8n | 5 | 54 |
| Docstore | 64 | 59 |
| Search/Memsearch | 24 | 19 |
| Family Court | 36 | 31 |
| Think | 5 | 101 |

Representative native reads passed in every domain. Family Court exposes 243 MCP
resources and two prompts. Its original 36 skills, seven commands and nine agents
remain; discovery adds one generated domain skill. All 157 private library source
units matched their preserved hashes. Admin helper descriptions identify Coolify,
Docker and Tailscale. The human runner remains independent of package selection.

The legacy fallback currently exposes the exact original 130 tool names. Its
associations were restored from 61 to 130 while preserving concurrent additions,
native definitions, auth, resources/prompts and other servers' configurations.

## Memsearch follow-up

Fresh tests passed for status (including embedding), search, expand and recall both
through the connected Memsearch server and through `https://mcp.mitechconsult.com/search/mcp`.
The hosted server is 1.0.3, using `0.4.19+propria8` and collection
`agent_session_memory_nemotron3` (12,462 rows at verification). No extra confirmation
arguments were supplied.

Capture had a separate real failure: the configured
`nvidia/nemotron-3-super-120b-a12b` summarizer returned HTTP 404; the configured Gemini
backup returned HTTP 503. The shared NVIDIA summary-provider model was changed to
the verified `nvidia/nemotron-3.5-lightning-30b-a3b`, using the same endpoint and
credential reference. The old local config was retained in `.memsearch/_backup/`.
The actual `memsearch summarize --plugin codex` command successfully summarized a
synthetic transcript. Embedding configuration and the memory collection were unchanged.

An empty `_health/state.json` also caused the health hook to crash. The canonical
Memsearch plugin now reads damaged state without aborting, rebuilds diagnostic counts
from existing journals, and writes state atomically. Four regression tests passed.
Version `0.4.18-local.17` was installed for Claude and Codex; the health script hashes
match the canonical source. A subsequent live health check passed embeddings,
summarization, Milvus, the installed fork build and indexing (271/271 files).

## Remaining acceptance and recovery

- Earlier "summary unavailable" journal entries have not been regenerated. Existing
  journals and transcript anchors remain. The synthetic summary check does not prove
  a new natural Stop-hook event has completed the capture-to-search journey.
- Memsearch's Git marketplace source was repaired in propria-plugins PR 6, merged as
  `a653f7c7d66929dcefa5c7706ad19fdb034ebdbf`. It now fetches the canonical fork's
  `plugins/claude-code` subdirectory directly. The ordinary
  `codex plugin add memsearch@propria-plugins --json` command installed version
  `0.4.18-local.17` successfully without a local source override. Four source-resolution
  regression tests passed. The full marketplace refresh separately reported a missing
  `plugins/claude-never-forgets` source; this receipt does not claim all marketplace
  packages are installable.
- Fresh ChatGPT, Claude, Gemini and Codex installation/sign-in sessions and the signed-in
  human Run-button journey were not completed. The runner reached the existing
  Authentik sign-in form. Discovery/schema parity is not proof of every native write.
- No destructive backend calls or court submissions were run as availability tests.

Local JSON receipts in this directory retain the fallback restoration, full live
catalog audit, focused Memsearch checks and actual Docstore write/readback.
