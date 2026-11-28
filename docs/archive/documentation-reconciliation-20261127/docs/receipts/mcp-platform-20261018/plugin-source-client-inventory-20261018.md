# Plugin source and client inventory — October 18, 2026

This read-only inventory covers source paths, manifests, client registrations, installed caches and selected local processes. The companion JSON contains the complete 253-skill source-path/hash index and sanitized endpoint declarations. It excludes credentials, headers, environment values and private prose. No installation, synchronization, commit hook or live case operation was run. A separately authorized containment step moved copied local-only content into quarantine, described below.

## Canonical source

The owned marketplace is `E:/AI_Workspace/plugins/.claude-plugin/marketplace.json`, listing 30 plugins. Most source folders are `E:/AI_Workspace/plugins/plugins/<plugin>/`. Memsearch resolves to `E:/AI_Workspace/plugins/forks/memsearch/plugins/claude-code/`. Memsearch and claude-never-forgets are independent Git repositories, deliberately excluded from the outer repository.

The inventory found 30 Claude manifests, 12 Codex manifest overrides, 253 first-level skills, 123 commands and 25 agents. All 253 skills carry name and description front matter; all 123 commands have descriptions; all 25 agents have names and descriptions. The existing checker and synchronization scripts cover Claude Code and Codex. No Gemini extension manifests were found among these 30 owned plugins.

## Registration and installed version differences

Claude registers propria-plugins as a local directory source at `E:/AI_Workspace/plugins`. Codex currently registers it as a Git source at `https://github.com/Cursedpotential/propria-plugins.git`. This differs from the README and checker assumptions of a local Codex registration.

Claude has 18 owned plugins enabled and 24 registered own-plugin installation records. Codex has 15 owned plugins enabled and 16 own-plugin cache directories. A configuration flag, a cache folder and successful live execution are separate facts.

Case Bible source and the registered Claude install are version 0.6.7; the Codex cached manifest is 0.6.6. Search source and the registered Claude install are 1.2.3; the Codex cache directory is 1.2.2 and has no Claude or Codex plugin manifest. That Search folder is incomplete or stale; it is not proof of the currently executing version.

## Duplicate sources and runtime instances

`C:/Users/matts/.claude/local-plugins/` still exists as a physical old repository. Its casebible-local marketplace has 25 entries and 24 manifest trees duplicating owned plugin names. Current Claude propria registration points to E:, not this old tree. Examples of old versions are Family 3.2.0 versus canonical 3.3.0, Coolify 1.0.0 versus 1.4.1, and Docstore 0.8.4 versus 0.9.1.

Folders under `.claude/plugins/cache/` and `.codex/plugins/cache/` are client installations. Their presence does not establish another authoritative source or a second hosted service. Some registered Claude installs retain the legacy casebible-local folder name.

A bounded process snapshot found nine claude-context Node instances, all parented by codex.exe and referencing the canonical E: plugin tree. This establishes multiple local stdio instances, not nine different source versions. No process was stopped.

## Client formats

- **Claude Code:** the shared source supplies manifests, skills, commands, agents, hooks and selected local or hosted MCP declarations.
- **Codex:** the same primary source uses 12 explicit manifest overrides. Several Codex MCP files deliberately omit servers supplied by global connectors.
- **Gemini:** eight separate installed extension manifests and 39 standalone skills were found, plus four global MCP declarations. No dedicated Gemini extension version of the 30 owned plugins was found.
- **ChatGPT:** official format validation and hosted-domain connection checks belong to the parent task. Sharing an MCP endpoint does not itself transfer every local plugin skill, command or agent to another client.

Standalone first-level skill counts are Claude 151, Codex 6, `.agents` 25 and Gemini 39. None matched the 253 canonical owned skill files byte for byte after newline normalization. This does not establish that similarly named skills have different behavior.

## Discovery metadata

Required name and description metadata is present. Optional metadata is uneven: 80 skills have a metadata block, 23 have tags, eight have compatibility, and one has an explicit top-level triggers field. The repository does not supply a uniform four-client capability/support/export matrix.

Its existing static rules report 130 skill name/folder warnings, mostly reflecting namespacing; 99 potential command migration blockers under its Codex rules, including 84 Think commands; 10 long skill bodies; and five agent metadata advisory findings. These are rule findings, not proof that current hosts skipped 99 commands. No required-metadata errors or descriptions over 1,024 characters were found.

## Hosting source map

These are inspected build/source definitions; they do not establish live service health or deployed version:

- **Coolify MCP:** `plugins/coolify-write/scripts/server.py` and its Dockerfile; comments identify coolify-mcp on ovh-app.
- **Family MCP and mobile:** `plugins/family-court-toolkit/mcp-app/src/server.ts` and `web.ts`; Dockerfile.cloud describes a synced runtime subset in the Propria deployment tree.
- **Memsearch:** `forks/memsearch/plugins/claude-code/mcp/server.py`; its Dockerfile builds from the private fork and identifies memsearch-mcp on ovh-files.
- **Search:** `plugins/search/mcp_server.py` and its local stdio declarations.

Skills-only plugins do not become individually hosted services because they appear in a marketplace. Remote health, deployed versions, trial versus production apps and ContextForge upstream identities are separate live checks owned by the parent.

## Publication boundary and containment

Family `content/` has 375 local files and `docs/` has eight; neither has any Git-tracked files. Source `.gitignore` lines 34–38 and README line 54 describe those folders as local only.

The earlier generated 230-unit Family bundle included 157 files from that ignored content subtree: three policy files, 134 toolkit resources and 20 tool instruction resources. Private case files, drafts, council material and the source corpus were excluded, but that did not establish permission to publish the remaining ignored content.

The parent authorized containment. Those 157 copied files were moved intact from the parent worktree into `E:/AI_Workspace/Projects/Propria/to_be_deleted/20261018-family-library-publication-copies/content/`. Every quarantined hash was verified. The other 73 copied units are Git-tracked in the canonical source and match its committed content after newline normalization; their hashes were also verified. Canonical originals were untouched.

The generator now requires an explicit private asset destination outside Git, labels manifest entries public or private, and refuses private content inside the public bundle. Parent integration owns manifest regeneration, runtime delivery and staging. This containment lane made no commit, push or history rewrite; earlier history remains preserved. Only the owner deletes quarantine.

## Complete owned source list

| Plugin | Version | Skills | Commands | Agents | Codex override |
|---|---|---:|---:|---:|---|
| case-bible | 0.6.7 | 22 | 10 | 1 | shared Claude manifest |
| claude-never-forgets | 1.0.2 | 1 | 4 | 0 | shared Claude manifest |
| graphrag | 0.2.0 | 7 | 3 | 0 | shared Claude manifest |
| migration-passes | 0.5.0 | 0 | 10 | 9 | shared Claude manifest |
| sequential-react-ship | 1.0.0 | 8 | 0 | 1 | shared Claude manifest |
| coolify-write | 1.4.1 | 1 | 0 | 0 | yes |
| michigan-construction-project | 0.2.0 | 1 | 0 | 2 | yes |
| family-court-toolkit | 3.3.0 | 36 | 7 | 9 | yes |
| crewai | 1.1.0 | 5 | 0 | 0 | shared Claude manifest |
| tanstack | 1.1.0 | 12 | 0 | 0 | shared Claude manifest |
| llm-probes | 1.2.1 | 6 | 0 | 0 | shared Claude manifest |
| portkey | 1.1.0 | 4 | 0 | 0 | shared Claude manifest |
| mental-health | 1.1.1 | 4 | 0 | 0 | shared Claude manifest |
| cf | 1.1.0 | 12 | 2 | 0 | shared Claude manifest |
| codebase | 1.1.0 | 7 | 0 | 0 | shared Claude manifest |
| finance | 1.1.0 | 14 | 0 | 0 | shared Claude manifest |
| ops | 1.1.1 | 20 | 0 | 0 | shared Claude manifest |
| n8n | 1.1.0 | 4 | 0 | 0 | shared Claude manifest |
| law | 1.1.0 | 19 | 0 | 0 | shared Claude manifest |
| think | 2.0.1 | 10 | 84 | 0 | yes |
| memsearch | 0.4.18-local.16 | 3 | 0 | 0 | yes |
| propria-docstore | 0.9.1 | 25 | 0 | 3 | yes |
| scout | 2.0.1 | 1 | 0 | 0 | shared Claude manifest |
| claude-reflect | 1.5.0-propria.2 | 0 | 3 | 0 | shared Claude manifest |
| search | 1.2.3 | 2 | 0 | 0 | yes |
| app-planning-handoff | 1.1.0 | 6 | 0 | 0 | yes |
| platform-engineering-skills | 0.1.0 | 8 | 0 | 0 | yes |
| semantica-skill-router | 1.0.1 | 1 | 0 | 0 | yes |
| surrealdb | 1.0.0 | 13 | 0 | 0 | yes |
| propria-toolbox | 0.1.0 | 1 | 0 | 0 | yes |
