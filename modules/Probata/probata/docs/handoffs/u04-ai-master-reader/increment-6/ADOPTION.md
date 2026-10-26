# U04 RAGFlow chunk/result inspection — 23 October 2026

Base: 57965da2bd6da460b42f011add7a1bd315f9e530. Existing reader commits survive main; the shared resolver was preserved in 37990e7fac21428ab162763f1106612a4d318f0c. Its exact export remains resolveNativeContribution(Pick<AiMasterPackage, "manifest" | "units">, MasterSourceRef), returning mapping, representation and value. SHA256 ebe6ba1e02cfa0a792e2f606f2df9cf6f3ccaf4696e7ce29ba18f5ef6c28ed9e.

Actual donor: infiniflow/ragflow bcbfc676f32168aa16ee9f25231231d31d70b69c, Apache-2.0. The functional web/src/pages/dataflow-result/chunker.tsx and components/chunk-card/index.tsx are retained verbatim under donors/ragflow/upstream with exact hashes in UPSTREAM.json. The separate pages/chunk/chunked-result-panel.tsx is a fixed demo list and was not adopted. The existing Apache license remains beside the adaptation.

chunk-results.tsx adapts the functional donor's ChunkCard, selected chunk callback, card loop, and full/ellipse display. The application imports it from ContextPackageWorkspace as its Results view, using actual loaded package items, exact selected ID and existing guarded router selection. Current source opening, editor, opaque-cursor paging, failures/retry and generation-scoped master host remain in place. Full literal content is default; preview changes presentation only. Expandable records retain all supplied stage/result/receipt and source/version/native locator fields without inferred identifiers. Identical labels with different IDs remain separate cards. Existing editing/retry controls remain with their owners; RAGFlow's dataset auth, activation/deletion writers, fixed demo list and HTML injection are excluded from this read-only adaptation.

The saved increment-5 browser assertion selected dom:document (parsed_html_dom) but expected rendered_text. Runtime values were correct. The browser story/assertion now select the fixture's exact dom:role/0 rendered contribution; shared resolver code is unchanged. A scoped native-source harness allows reproducing that check independently. Failed attempt logs remain retained on the VPS.

Consolidation comparison: 23 of 28 prior saved files matched; five differing paths are recorded in CONSOLIDATION-READBACK.json. That old receipt predates the JSX lint fix. No old file recovery occurred. Current package retry guards, U09 mapper and tests remain consolidated source. Source/test checks must use this new complete web snapshot, not the old 230-test result.

U03 parent relay b3e29996d / cf3c5c8fd records prepared-only split/forward-undo and optional asset occurrence parent_ref. This increment does not publish/recompose masters or claim generation-history integration. Existing exact master pins remain unchanged; whole occurrence records retain extra fields in details.

Docstore related_updates(U04) returned HTTP 502 twice during this continuation. Local receipts are authoritative for this increment until a governed write/readback can succeed; no indexing claim is made.

Byline: Codex · GPT-6 · 2026-10-23.

Consolidated smoke found an additional real route loss: src/app/read/page.tsx lacked CategoryLanding, HumanContextPreview/resource and selected-package original rendering that were present at f3f92aeff1d0ea323fd09cd751903365a27ce926. Those branches are minimally restored alongside AI resolution, using the existing optional useOperatingMode accessor. No peer route was replaced. The regression loader now supplies the AI import and existing mode accessor.
