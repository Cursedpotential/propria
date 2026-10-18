# Propria Workbench — contact diagnosis and rebuild handoff

As of 15 October 2026. Read-only investigation and planning; no product/code/deployment, registry association, evidence decision, processing or Surreal write performed. Preserve the existing tools and components. The owner wants the user-facing workspace rebuilt around bulk intake, review of everything taken in, individual/group metadata edits, complete extracted-package review, plain-English validation, and selection for Surreal analysis.

## Verified contact break

The retained Temporal `contacts_import_workflow` runs in namespace `default` are `contacts-import-20261002-dry1` (failed) and `contacts-import-20261002-dry2` (completed). Dry2 input, result and all seven receipts explicitly say `dry_run: true`. Parsed 6,944 contact records / 511 proposed people; “created: 511” and 1,184 aliases are simulated counts, rolled back. Discovery was partial: 4,121 archive candidates, 371 listed, 29 unreadable, 3,721 beyond cap, 2 held clusters. Do not report a saved import from this receipt.

One real contact, pseudonym Contact A: retained vCard source hashes match fetch records; the name and phone occur in the same card (index7). Parsed `people.json` item16 preserves one candidate name/phone and three source refs; artifact SHA256 `8cd05a04c1a772fd6a84b10fa8c6a1ed88e1dea4afdce489240d47edce069e1e` matches the parse receipt. Live platform registry: no alias for that number, no contact-run identity changes, no aliases marked from contacts, two people total. Current 2,157 message-participant +34 call-party occurrences remain unlinked. Live API returns Contact A as `no_person`, no candidate/name/entity, Seen2191 but Messages0/Calls0. Browser `/unknown-numbers` first row opens blank naming sheet. Source peek opens existing communication references. No save submitted.

Therefore the verified break is parsed/dry-run output → committed registry association. The parser preserved this candidate. Source inspection shows the no-person reader branch hardcodes zero breakdowns and no candidates. Correct counts/unknown values and expose retained candidate provenance; do not ask the owner to retype it.

Historical cause: Claude source `C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria/4bc6e3dd-fa66-420d-b384-8cb3be023a95.jsonl`, lines19375/19400: owner asks for linked placeholders and catalog-discovered contacts. Lines21002/21443 explicitly describe dry runs/no writes. Line22705 (Oct3 13:22UTC) says “Dry run passed; held until the filing fix lands.” The device-holder filing fix, contacts application, Extract/Send to Surreal and dedupe were held. Verify that dependency's current state; old handoff is not authority to resume canonical writes.

## Prior audit and historical requirements

The Oct14 live browser audit has25 screenshots/45click steps: completed import→409 mode-receipt block; alternate reader shows repeated records; analysis projections404; phone Sources has unusable panes; source preview is buried; search lacks useful same-name paths; navigation/state terminology fragmented. Root cause of repeated messages is still unproven; never deduplicate by body alone. New screenshot35 adds the contact sheet with private phone/list redacted.

Historical search Aug31–Oct15 used existing Search/Smart Explorer/recall,123 active+7 archived local Codex logs,3,901 recent Claude files, accessible ChatGPT lists and targeted primary reads.31 complaint families are indexed HIST-01–31. They cover complete journey, derive-then-correct, bulk, complete package, source-aware views, metadata, ownership/contact identity, meaningful verification, routing repair, Surreal, graphs, failure state, retry/checkpoints, duplicates/dates, server search, originals/media, large files, mobile, grouping, images/sidecars/mixed packages, real controls, donor reuse, unnecessary gates, configurable steps, no substitute demos, UI-framework inquiry, media screen, stale guidance.

Coverage is bounded:477 topic-locator hits are not477 complaints or all conversations read. Older active ChatGPT entries, opaque/truncated replies and unreviewed candidates remain gaps. Docstore search adapter failed and memsearch timed out; neither proves missing content. Imported Claude chats and branches can duplicate origin. No full reindex performed.

## Preserve/reuse and execute by group

Source inspection found existing batch dispatch/receipts, file correction overlays, SBV/media readers, package grid/editor/source locators, entity/event corrections and validation, plus conversation extract/send to Surreal (200thread/16extractor caps). Frontend source at worktree `extracted-package-web-20261012` commit `f3f92aeff`; complementary backend `backend-package-review-20261012` at `5ccd35c25`. Exact live revision remains unpinned. Native/legacy package correction contracts differ and must retain valid adapters. Native acceptance is held in inspected backend; canonical analysis commit is separate from evidence promotion.

G0: reconcile release/active branches and truthful state; fix409/404; trace record identity/generations.
G1: verify device/source-owner routing dependency; prepare exact contact/affected-set plan, expose candidates, accurate counts and scoped identity operations.
G2: persistent collection/source identity, server search, grouping, exact cross-page selection.
G3: complete source-specific review workspace, original/result/support, entities/edges, responsive single-pane phone view.
G4: typed individual/bulk corrections around existing writers, revision checks, partial receipts and reopen/readback.
G5: real action controls using existing independent tools/Temporal; preflight, bounded batching, model choices, checkpoints/retry.
G6: exact reviewed selection manifest adapting current Surreal workflow; preview inputs, graph/readback counts/source links; separate evidence promotion.
G7: complaint acceptance ledger, donor pins, current documentation and exact-release VPS browser proof.

Owner donor requirements are real: Sep14 shadcn-block reference demands reuse; SBV/Glide are integrated in inspected source, RAGFlow shape adopted. Supplied `serogee/FB-Messages-Archive-Explorer` remains deferred in Oct12 handoff; adapt actual viewing functions. Turbopuffer GUI/Weavit are inspection references, not new backend choices. Timeline dependencies alone are not delivered UI. Sanity/Directus discussion is an inquiry, not stack-replacement approval.

## Deliverables and closure

Local outputs under `E:/AI_Workspace/2026-10-14/referenced-chatgpt-conversation-this-is-an/outputs/`:
- `Workbench-rebuild-and-repair-plan-2026-10-15.md`
- `historical-complaint-ledger-2026-08-31--2026-10-15.md`
- `contact-pipeline-diagnosis-2026-10-15.md`
- `contact-temporal-receipts-2026-10-15.json`, `contact-a-trace-2026-10-15.json`, `contact-a-api-2026-10-15.json`
- original `Probata-live-browser-audit-2026-10-14.md`, gallery/click log, plus screenshot35.

This supplements prior governed handoffs `document:061xcn6akij4w16dl9km` and `document:3yk4ccb21o992ofdzs3g`; it does not supersede their dated audit records. No row is closed as fixed. Closure requires complaint→implementation→deployed revision→representative browser journey→relevant durable receipt/readback. Keep ordinary context separate from formal evidence; use authorized controlled content for write acceptance. The user's Windows desktop browser prohibition remains; use VPS/CI. No reinstalls, reboots, destructive cleanup or new graph writer.
