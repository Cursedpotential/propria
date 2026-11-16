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

A provider can enumerate original files, inspect safe ZIP headers, extract expected references from source indexes, identify account candidates, propose package members (full files, ZIP member pointers, JSON group pointers), emit ambiguity and scoped missing-link results, and propose cross-representation relationships. It must never hide an archive part, merge separate accounts by name, or create hardcoded global rules without approval.

`container-studio new-provider my_provider --output /external/path` creates an **inert, unregistered** template to be implemented and reviewed. The SDK shape may expand with explicit `probe`, `identity_signals`, `expected_refs`, and `compare` methods in a later API version; do not pretend they are active in the v1.0 Python Protocol.

## Built-ins

| Provider module | Implemented recognizer | Primary references | Package kinds |
|---|---|---|---|
| `generic_phone_messages` | One whole package per E.164 number set (names; ZIP central directory confirmed, never listed; TXT never read) | `+number.zip`, `.txt`, `.pdf`, `+number - Contact/` | `human_conversation` |
| `facebook_meta` | One whole package per export; thread folders counted from names; media-only folders flagged | `messages/inbox/thread`, `archived_threads` | `human_conversation`, `export_collection` |
| `snapchat` | One whole package per export; sections from paths; account username from a bounded `account.json` prefix; index coverage findings | `account.json`, `chat_history.json`, `html/*`, `memories/memories.html` | `human_conversation`, `export_collection` |
| `google_takeout` | One whole package per export across all parts; products named as metadata; export index checked | `takeout-*.zip`, `archive_browser.html` | `service_collection` |
| `sms_backup` | One whole package per backup file with its `<xml>.derived/`; first bytes only | `sms-*.xml`, `calls-*.xml` | `human_conversation`, `call_log` |

**Every provider follows the HARD RULE (Matt, 2026-11-16; `docs/OWNER-RULES.md`):** detect, fingerprint, recommend a
package, stop. Never split a file, extract members or store normalized messages, parsed text or chunks; one source
file or export is one package. A new provider that emits per-thread, per-section or per-record packages is refused in
review. _(Claude Code · Opus 5.5 · 2026-11-16, task S5.)_
| `generic_unknown` | Honest fallback without inventing classifications | unmatched inventory | none |

### Planned plugin modules (not implemented)

Instagram, WhatsApp, SMS/MMS, ChatGPT/Claude export, Perplexity, video archives and arbitrary user-generated detectors. Each future module must have test fixtures, source-specific indexing and member contract, approved rule scope, and no source mutation.

## Detector Studio lifecycle

1. **Propose** a scoped detector from positive and negative examples (`container-studio rule --positive ... --negative ... --provider ...`).
2. **Test** the candidate against known negative examples and provider-specific structural fixtures.
3. **Review** group/identity impacts; no silent worldwide rule.
4. **Approve** with operator and stated scope (`--approve-actor ... --approve-reason ...`).
5. **Apply** explicitly to a selected catalog/discovery run. Persistent external policy registry and reclassification UI are **not implemented** in v0.1; the CLI prints approved draft but does not globally install it.

This last distinction is important: do not assume an approved draft currently changes all source folders. Manual selection must always override automatic suggestions.
