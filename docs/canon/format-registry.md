# Format and schema registry

> **DRAFT — awaiting Matt's approval; not in force.** Nothing reads the registry yet.
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_
>
> **In force today:** the rule only. **[owner 2026-11-15 15:44]** "Formats should be swappable or editable. Schema should be easily swappable or added. Detectors and templates and extractors and parsers should all share the same schemas and templates and things." Today each layer keeps its own list (plan GOTCHAS A-7, A-8; reviews A §3–5, A2).

## What exists today (four lists, no shared source)

| Layer | Where | Names |
|---|---|---|
| Container Studio detectors (S0/S1) | `ContainerStudio/.../detectors/*.py` | AI chats only: `chatgpt_native_json`, `claude_conversations_json`, …; messaging packages carry no format id |
| Go detection and routes (S0/S2) | `engine/sourceformat/`, `engine/packageprocess/routes.go` | `chatgpt_official_json`, `claude_ai_export_json`, … plus `*_v1` signature ids |
| DuckDB templates (S2) | `engine/postgres/elt_*`, exported to `deploy/duckdb-elt/templates.json` | template keys; `routes_test.go` already checks routes against them |
| SBV parsers (S2) | `forks/sbv/internal/importer.go`; facade `pkg/parseonly/parseonly.go` | hyphenated ids, mapped by the facade to the Go ids |
| Extractors (S3/S4) | Brain packs, `server/analysis/intermediate/` | no format id; they read normalized rows |

## The proposal [Claude·new unless marked]

1. **One data file**, `format-registry.yaml` (draft next to this file), one row per format: canonical id, source kind, signature ids, route, template key, row schema, aliases by layer, status.
2. **Canonical id = the Go id.** SBV's facade already treats them as canonical; Container Studio's AI-chat names become `aliases.container_studio` and are retired from storage once readers move.
3. **Every package records the registry id of each member** at S1, so S2 no longer re-detects names (bytes still decide; a mismatch is flagged, not silently overridden).
4. **Row schemas live in the registry, by reference.** Each format names the normalized row schema it must emit (`message_row_v1`, `document_block_v1`, …). One schema file per row shape, used by templates, SBV adapters and extractors alike. The field names come from `vocabulary.md` and `code-conventions.md` (`sender`, `recipients`, `occurred_at`, …), which removes today's five spellings (`source_role`, `sender`, `sender_label`, `ts_ms`, `raw_timestamp`; review A finding A9).
5. **Readers, not copies.** Go `routeTable`, `templates.json` keys, the SBV facade map and Container Studio's format strings are generated from or checked against the registry; none is hand-kept beside it.

## Where the in-force registry lives (Matt picks one)

| Option | Path | Note |
|---|---|---|
| **A (default)** | `docs/canon/format-registry.yaml`, read by code at build/test time | One place with the rest of the canon; code embeds a checked copy |
| B | `modules/Probata/probata/modules/engine/registry/formats.yaml` | Next to the Go engine, which owns routing; Container Studio reads it from there |
| C | A SurrealDB table in `propria.platform` | Editable at run time; needs a JSON copy in B2 (JSON-first) and a seed file anyway |

## Open

- The row schemas themselves (no list is approved).
- `unmapped_container_studio` in the YAML: Gemini, Perplexity and generic-AI formats have no Go id.
- No `call_log` source kind: `callsbackuprestore_xml` is `human_messaging` (review A, A6).
- The admission-status vocabulary in `sourceformat/admission.go` (`excluded_credentials`, …) looks like a gate the 2026-10-08 context-first rule forbids; whether it still runs is not checked (review A, A4).
