# D106 RAGFlow source review and adoption

Pinned repository: https://github.com/infiniflow/ragflow/tree/bcbfc676f32168aa16ee9f25231231d31d70b69c
License: Apache-2.0, read from that revision; no root NOTICE file exists in its complete Git tree.

Adopted actual TxtPreviewer, decodeBlobText and the Markdown preview cancellation pattern. The original files, complete license, SHA256 provenance and modified implementations are under web/src/platform-ui/donors/ragflow. AiMasterReader imports the adapted viewer for retained text assets through readAssetBytes; the complete-work story supplies synthetic Blob bytes through that runtime path. This is source reuse, not just an interaction reference.

Specific boundaries:

- The full DocumentPreview dispatcher brings document/PDF/spreadsheet/audio/video viewers and their coordinate contracts. SBV continues to own communications media; importing the dispatcher would duplicate those implementations without a portable asset transport.
- hooks.ts useGetDocumentUrl constructs RAGFlow documents/{documentId}/preview or pipeline downloadFile URLs from dataset/agent routing, and useFetchDocument supplies RAGFlow authorization. These are not our retained master/generation/asset references. We adapt the text viewer to an injected authorized byte reader instead of inventing such a URL.
- hooks.ts useHighlightText produces HTML from text-pattern/page coordinates. It cannot establish a generation-bound unit/block/codepoint match. U09 resolveMasterSource remains the exact-match authority.
- The donor text viewer interprets arbitrary JSON containing nonzero code plus message as a service failure. A retained tool-result JSON file may legitimately contain those fields, so file contents are preserved verbatim; read errors come from the transport callback.
- The upstream decoder guesses GBK after strict UTF-8 fails. This adaptation requires a known encoding for that fallback and preserves BOM handling; no source bytes are rewritten.

Inspected source hashes:

- `web/src/components/document-preview/index.tsx`: 28e39ec18d7087cb4ca1d9ce17596f40fac23ab422898240124c49117ea58d57
- `web/src/components/document-preview/hooks.ts`: 5076271933ce05d6459e456f4c0a63a5ccfa64f97953c38fc9ffafedca9f36af
- `web/src/components/document-preview/document-header.tsx`: 0c6195913c7219d7af7bc675ae239f6a974d14d2f71223e8fc93f247893f6185

The independent source/chunk/result application assembly and production deployment remain open. This increment adopts the compatible complete-text viewer, not the RAGFlow backend or all donor surfaces.
