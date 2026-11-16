# Repair tools: inventory and wiring as Go-engine Activities

> _Byline: Claude Code · Opus 5.5 · 2026-11-16. Read-only inventory by an Explore subagent; nothing was run. Owner request 2026-11-16 10:33: "Make sure that all of the repair tools are available and callable as Activities." Owner rules applied: one engine, Go wraps other languages as child processes (09:32–09:33); tools in any language callable (10:35); no overlapping functionality, each capability built once as an engine feature (10:44)._

`P` = `modules/Probata/probata`, `E` = `P/modules/engine`.

## Already Go Activities (queue `proffer-desktop-v1`)

| Activity | Where | Repairs |
|---|---|---|
| `assess_source_repair_activity` | `E/activities/repair.go:102` | assessment; calls the Python tool gateway (`repair.detect`, `repair.preview`) over HTTP |
| `resolve_source_repair_activity` | `E/activities/repair.go:173` | picks the active retained object |
| `repair.find_other_version` | `E/activities/repair_find_other_version.go` | any file: a same-name larger or different-hash copy in the catalog |
| `repair.salvage_truncated_xml` | `E/activities/repair_salvage_xml.go` | truncated XML / SMS Backup XML, keeps whole records (streams) |
| `repair.lenient_decode` | `E/activities/repair_lenient_decode.go` | damaged SMS Backup XML to NDJSON threads (SBV decoder, streams) |
| `RepairPlanWorkflow` | `E/repairplan/`, `E/profferworker/repair.go` | orchestrates the three tools above (`repairplan.DefaultRegistry`) |

## Python tools to wire through the step runner (child processes)

Package `P/server/tools/repair/` (2,981 lines, documented). Today reached only through the HTTP tool gateway, not as Activities.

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

## Wiring plan (after the generic step runner lands)

1. Each Python `repair.*` tool becomes one step definition run by the generic child-process runner (`python -I -m` into `server.tools.repair.tools`), registered as an Activity on the Go engine; `assess_source_repair_activity` then calls the steps directly instead of the HTTP gateway.
2. Check and pin the Python repair dependencies in the proffer-worker image.
3. The agent and `RepairPlanWorkflow` look tools up by name in the step registry.
