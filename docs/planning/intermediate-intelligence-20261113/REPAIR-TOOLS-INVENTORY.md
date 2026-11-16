# Repair tools: inventory and wiring as Go-engine Activities

> _Byline: Claude Code · Opus 5.5 · 2026-11-16. Read-only inventory by an Explore subagent; nothing was run. Owner request 2026-11-16 10:33: "Make sure that all of the repair tools are available and callable as Activities." Owner rules applied: one engine, Go wraps other languages as child processes (09:32–09:33); tools in any language callable (10:35); no overlapping functionality, each capability built once as an engine feature (10:44)._

`P` = `modules/Probata/probata`, `E` = `P/modules/engine`.

## Already Go Activities (queue `proffer-desktop-v1`)

| Activity | Where | Repairs |
|---|---|---|
| `assess_source_repair_activity` | `E/activities/repair.go` | assessment; runs `repair.detect` and `repair.preview` as child steps of the worker through the in-process gateway (`RepairActivities.Inspect`, task steps) |
| `resolve_source_repair_activity` | `E/activities/repair.go:173` | picks the active retained object |
| `repair.find_other_version` | `E/activities/repair_find_other_version.go` | any file: a same-name larger or different-hash copy in the catalog |
| `repair.salvage_truncated_xml` | `E/activities/repair_salvage_xml.go` | truncated XML / SMS Backup XML, keeps whole records (streams) |
| `repair.lenient_decode` | `E/activities/repair_lenient_decode.go` | damaged SMS Backup XML to NDJSON threads (SBV decoder, streams) |
| `RepairPlanWorkflow` | `E/repairplan/`, `E/profferworker/repair.go` | orchestrates the three tools above (`repairplan.DefaultRegistry`) |

## Python tools to wire through the step runner (child processes)

Package `P/server/tools/repair/` (2,981 lines, documented). Since task steps (2026-11-16, on main, not deployed) each tool below is an Activity on the Go worker named by its tool id (`E/repairsteps`), run as a capped child step (`server/tools/repair/steps.py` calls the registry function the tool-runtime facade serves). The HTTP tool gateway still serves the operator atomic tools and `resolve_source_repair_activity`'s approved derived writes.

| Tool | Where | Repairs |
|---|---|---|
| `repair.capabilities`, `repair.detect`, `repair.preview` | `tools.py:39,51,64`, `detect.py` | engine list, format detection, dry-run report |
| `repair.write-derived` | `tools.py:96`, `quarantine.py:161` | writes the repaired derived copy |
| `repair.pdf-inspect`, `repair.pdf-derived` | `tools.py:121,137`, `pdf.py` | broken PDF xref/trailer/truncation (pikepdf, bundled libqpdf) |
| `repair.flag-damaged`, `repair.quarantine-plan`, `repair.quarantine-copy`, `repair.audit-verify` | `tools.py:156-210`, `quarantine.py` | damage ledger and quarantine copies |
| JSON repair | `json_repair_text.py:36` | malformed JSON (json-repair) |

Engines (`engines.py:61-135`): lxml-recover (XML), lxml-html, ijson + json-repair, ndjson per line, clevercsv, tiered PDF text (pypdf/pdfplumber/pytesseract), image OCR (pytesseract). Helpers: `encoding.py`, `cloud.py`.

Open: whether pikepdf, lxml, ijson and clevercsv are installed in the proffer-worker image (its apt layer has no qpdf, mutool, ffmpeg, pdftk, 7z or poppler; pikepdf needs no binary).

## Not format repair (left out)

`modules/Consignatio/casebible/tools/` one-shot custody and B2 fixers (`filename_repair.py`, `catalog_pointer_repair_20261011.*`, `restoration_*_repair_20261006.*`), `Intake/docs/repair_relocated_index.py`, the Workbench repair UI, and the progress-board job queue. No JavaScript/TypeScript file-repair tool exists; no external repair binary is used in code.

## Overlaps, reconciled (owner 2026-11-16 10:44 "we don't need overlapping functionality"; 10:45 "Fully reconcile that.")

How the two owner rules fit together: the 2026-10-02 rule "a collection of tools so that no matter what comes up, we have a tool for it" keeps **different tools for different needs** (different formats, approaches or models, chosen per workflow). The 2026-11-16 rule removes **the same capability built twice in our own code**. A capability is one engine feature; that feature may use several outside libraries as its engines. _Reconciliation by Claude; Matt may veto._

| Overlap | Same capability? | One feature | What happens to the others |
|---|---|---|---|
| Truncated XML: Go `repair.salvage_truncated_xml`, DuckDB `elt_xml_sanitize_v2.sql`, Python lxml-recover | Yes (repair damaged XML so whole records survive) | Go `repair.salvage_truncated_xml`: streams, already an Activity on the one engine | The DuckDB sanitizer's character rules (bare `&`, control bytes, surrogates, base64 lines) move into the Go feature; lxml-recover leaves the XML repair path |
| SMS Backup XML: Go `repair.lenient_decode` and the DuckDB sanitizer | Yes | Go `repair.lenient_decode` (SBV decoder) | Same move of the sanitizer rules; the DuckDB sanitizer is retired after its rules are ported and tested on the same damaged files |
| JSON: `json_repair_text.py` and `chunkers._json_repair_fallback` | Yes | `json_repair_text.py`, run as a step by the engine | The chunker calls that step instead of its own fallback |
| PDF readers (pypdf, pdfplumber, pdfium, poppler, mutool) | No (different readers for different PDFs; the bake-off kept options) | n/a | Kept as engines of the one PDF text feature |
| `repair.detect` / `repair.preview` (Python) and the Go assess/resolve Activities | Partly (both decide what to repair) | Go assess/resolve, calling the Python detect/preview as steps | The HTTP tool-gateway hop is removed |

## Wiring (task steps, Claude Code · Opus 5.5 · 2026-11-16; on main, not deployed)

1. **Done.** Each Python `repair.*` tool is one step (`python -m server.pystep <tool id>`) registered as an Activity under its tool id (`E/repairsteps`). A tool that reads a source takes `{"source_ref": <locator>, "args": {...}}`; `toolgateway.Gateway`, run in process, resolves the locator (`E/toolgateway/sources`, the gateway binary's own resolver, moved there so both use one), materializes a digest-verified scratch copy under `REPAIR_MATERIALIZE_DIR` (default `$DERIVE_SCRATCH_DIR/repair-materialize`) and removes it after. The quarantine plan and copy, the audit check and the engine list take their own payload. `assess_source_repair_activity` runs detect and preview this way.
2. **Done.** pikepdf 10.11.0, lxml 6.1.1, ijson 3.5.1, json-repair 0.62.0 and clevercsv 0.8.5 were already pinned in `requirements.txt`, which the proffer-worker image installs; `pystep --check` (run by the image build) now imports them, so a missing one fails the build.
3. **Write guard (NOTHING MOVES, Matt 11:22):** write-derived, pdf-derived, flag-damaged and quarantine-copy are registered but refuse with `RepairWriteDisabled` unless `REPAIR_STEP_WRITES_ENABLED=on`, which no deploy file sets. `resolve_source_repair_activity`'s approved derived writes still go through the HTTP gateway.
4. **Done.** The chunker's JSON fallback calls `json_repair_text.repair_json_text`, the one JSON repair.
5. **Not done:** the agent and `RepairPlanWorkflow` looking tools up by name in the step registry.
