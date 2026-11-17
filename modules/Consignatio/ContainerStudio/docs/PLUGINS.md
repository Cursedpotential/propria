# Provider plugin SDK — v1.0

## Registration

Built-in providers are individually manifest-backed at `src/propria_containerkit/providers/<provider>/plugin.json`. Each declares `api_version`, `name`, `version`, `module`, `class_name`, `package_kinds`, `source_indexes`, `record_strategy`, and `rules_global_by_default:false`. `PluginRegistry` validates the contract and loads only built-ins by default.

External providers must expose a `container_studio.providers` Python entry point and a validated `PluginManifest`. Loading outside Python code is **manual and allowlisted** via `PluginRegistry.load_external(["provider_name"])`; the CLI does not auto-import arbitrary external packages. Detector rule drafts are not approved simply because a plugin is installed.

Provider minimum Python contract:

```python
class MyProviderDetector:
    name = 'my_provider'
    version = '1.0.0'
    capabilities = {'package_kinds': ['human_conversation'], 'auto_rules': False}

    def detect(self, container, reader):
        # Read-only. No writes, no originals moved. Evidence + confidence required.
        return packages, unresolved_findings
```

A provider can enumerate original files, inspect safe ZIP headers, extract expected references from source indexes, identify account candidates, propose candidate packages of whole files along dependency boundaries, emit ambiguity and scoped missing-link results, and propose cross-representation relationships. It never proposes a ZIP member pointer or a JSON record pointer as a package member, never hides an archive part, merges separate accounts by name, or creates hardcoded global rules without approval.

`container-studio new-provider my_provider --output /external/path` creates an **inert, unregistered** template to be implemented and reviewed. The SDK shape may expand with explicit `probe`, `identity_signals`, `expected_refs`, and `compare` methods in a later API version; do not pretend they are active in the v1.0 Python Protocol.

## Built-ins

| Provider module | Implemented recognizer | Primary references | Package kinds |
|---|---|---|---|
| `generic_phone_messages` | One package per E.164 number set with its named folder and attachments (names; ZIP central directory confirmed, never listed; TXT never read) | `+number.zip`, `.txt`, `.pdf`, `+number - Contact/` | `human_conversation` |
| `facebook_meta` | One package per thread folder with its JSON, HTML and media; one per activity folder (shallowest folder holding a file), loose root file or ZIP; media-only folders flagged; names only | `messages/inbox/thread`, `archived_threads` | `human_conversation`, `unresolved` |
| `snapchat` | One package per file or folder with its dependents: each `json/` and `html/` file (`chat_history.json` is one), an HTML page with its same-named subpage folder, `memories/` and other folders whole; account username from a bounded `account.json` prefix; index coverage findings (counts only) | `account.json`, `chat_history.json`, `html/*`, `memories/memories.html` | `human_conversation`, `snap_activity`, `media_collection`, `unresolved` |
| `google_takeout` | Parts of one Takeout stitched into one candidate container; each ZIP part one whole package with its products named as metadata; an extracted tree gives one package per product folder; export index checked | `takeout-*.zip`, `archive_browser.html` | `service_collection`, `unresolved` |
| `sms_backup` | One package per backup file with the `attachments/` folder beside it (no `.derived/`, Matt 2026-11-17); backups sharing one `attachments/` folder are ONE package with it (informational `shared_attachments_folder` note); first bytes only | `sms-*.xml`, `calls-*.xml` | `human_conversation`, `call_log` |
| `generic_unknown` | Honest fallback without inventing classifications | unmatched inventory | none |

**Every provider follows the HARD RULES (Matt, 2026-11-16 02:05; `docs/OWNER-RULES.md`):** 1) never split a file: one
file is never cut into several packages or turned into many files; 2) dependent files stay with their file: a package
is a file plus the files and folders that depend on it. What a detector recommends (Matt, 02:06): "one conversation
thread or one directory or one zip ... one set of interconnected dependent files of a singular ... topic or discussion
or person." A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval. A
provider that cuts a file into packages, or separates a file from the folders that depend on it, is refused in review.
Package kinds must be ones the platform store accepts (`schema/platform_store.surql`). _(Claude Code · Opus 5.5 ·
2026-11-16, tasks S5 and S5b.)_

### Planned plugin modules (not implemented)

Instagram, WhatsApp, SMS/MMS, ChatGPT/Claude export, Perplexity, video archives and arbitrary user-generated detectors. Each future module must have test fixtures, source-specific indexing and member contract, approved rule scope, and no source mutation.

## Detector Studio lifecycle

1. **Propose** a scoped detector from positive and negative examples (`container-studio rule --positive ... --negative ... --provider ...`).
2. **Test** the candidate against known negative examples and provider-specific structural fixtures.
3. **Review** group/identity impacts; no silent worldwide rule.
4. **Approve** with operator and stated scope (`--approve-actor ... --approve-reason ...`).
5. **Apply** explicitly to a selected catalog/discovery run. Persistent external policy registry and reclassification UI are **not implemented** in v0.1; the CLI prints approved draft but does not globally install it.

This last distinction is important: do not assume an approved draft currently changes all source folders. Manual selection must always override automatic suggestions.
