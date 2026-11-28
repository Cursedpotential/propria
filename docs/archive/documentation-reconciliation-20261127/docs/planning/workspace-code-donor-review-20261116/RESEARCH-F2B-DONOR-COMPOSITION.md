# F2B donor composition and exact source links

Research `/root/historical_inspiration`; persisted by Codex · GPT-6.1 Sol · 2026-11-16. Source-only; no edits/tests/deployment. Backend writer evidence closes the earlier caution about package_id vs canonical unit_id for this path; that correction was saved/read back in donor Engram27–28. Service masked some identifiers in27; repository manifests retain exact pin authority.

Paths below are under `modules/Probata/probata/modules/workbench/web/src/`.

|Existing implementation|Actual behavior|Reuse boundary|
|---|---|---|
|platform-ui/donors/ragflow/chunk-results.tsx17–40,exportedChunkCard|ContextPackageItem,selected,clickChunkCard,textMode;label/kind/ID/revision,selectedstate,literaltextblocks,completeJSONreceipt|Preserveselection/identity/receipt/tokens;customcontentrendererbypassestextextraction|
|same48–65,ChunkResults|items,selectedId,onSelect;localfull/previewmodeandloop;hostownspaging/reads/selection/writes|Proposedlistwithhostownedselectedchunkandpackage-owneddraft|
|app/datasets/chunks.tsx23–40,ChunksView|Dataset/documentselection,initialchunk/gen/revisionpins,boundedpages,pinnedselection,loaded-onlysearch/sourcecomparison|Reuseinteractionpattern,notremoveddatasettransport|
|same44–58,module-localChunkCard/Editor|Source/editactions,full/collapsedtext,keywords,gen-pinnedoverlays,frozendatasetrevision,add/enable/remove|Historicalreference;notexportedP2decisioncomponents|
|app/datasets/source-pane.tsx10–53|Originalpreview,cancellation/staleprotection,typedcoordinates,exacttextcomparisonbeforehighlight|Wholecanonicalturnlinksmeetcurrentneedwithoutdatasetfetchesorsubstringhighlights|

lib/datasets-client.ts1–5 says /api/datasets was removed;datasets/page.tsx delegates to UnitWorkspacePage. Never wire P2 to those historical mutations.

Minimal safe Propria adaptation: optional renderContent(item):ReactNode and textLabel passed from ChunkResults to ChunkCard. Existing callers retain defaults. Custom content replaces packageTextBlocks entirely; no metadata fallback as text. Hide Full text/Preview unless renderer actually implements them. Override heading/content-region labels while preserving existing separate defaults for text callers. Keep recorded JSON/source refs/selectedstate/onSelect.

This matters because packageTextBlocks recursively treats description,summary,statement,snippet and text-like fields as prose. Raw plan metadata must not be presented as chunk text. Plan contains actualgeometry,speakers,roles,dates and explicitturnordinals,notturntext.

Composition: existing Proposed/Completed entry state; ReviewReadingSurface/SourceHeader/StatusChip; extended actual ChunkResults list; selected pane using existing source-reference/comparison patterns and native Input/Button. Package-owned draft/retry behavior follows F1. Read-contract owner separately defines which edits work; no unsupported control inferred from a donor.

Source links use retainedReaderHref with exact canonicalunit(package_id by verifiedwriter),occurrence/version/generation,turnordinal andconversation. It opens the whole source turn; it does not assert substring highlighting. Original/per-record-original helpers remain in context-reader-client104–118. No numeric interval/timestamp ordering/UTF16 slicing is needed.

Keep both provenance layers: adaptedChunkResults RAGFlowbcbfc676f32168aa16ee9f25231231d31d70b69c and adjacent UPSTREAM.json/LICENSE; datasetschunks94369fc289e61be2f7e43bd0c65862269207d9c4 and donor-provenance.json/LICENSE.ragflow. Optional metadata slot is a new Propria adaptation, not upstream behavior.

CCC semantic search attempted first and refused its safety-active automatic restart; guard was left intact. Bounded Git/source reads then supplied these findings. Historical memory helped locate manifests; conclusions above were verified in current source, not inferred from that memory.
