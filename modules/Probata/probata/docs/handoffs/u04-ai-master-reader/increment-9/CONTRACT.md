# U04 selected B2 document adapter — 24 October 2026

Byline: Codex · GPT-6. Base eb70bf75b2b4fbdb6d13569ca4d81647541677ad. Parent owns release; U01 Go, U09 Python processing/search, native Intake Rust separately owned.

The existing Sources Process control now sends one selected .txt/.md/.markdown through DocumentContextEntry and the typed document source route. It uses the same title/kind/attribution controls, server workflow/status, complete-reader links and recovery as paste/upload. Explicit AI-chat export selection continues on its distinct AI route. Selections containing multiple documents are explicitly refused in this bounded increment; none silently fall through to legacy parsing.

Before initial submission, getProfferSourceVersion uses the existing POST /api/proffer/source-version metadata-only HEAD seam with allowlisted root ID, relative key, exact source_ref, expected size/ETag and any existing provider pin. The client checks returned source/size/version; an expected historical provider pin must match exactly. The resolved request and stable key are retained before starting the workflow, so a failed start/reload/repeat neither repins latest nor duplicates an accepted request. No Intake logical version or artifact UUID is substituted. A current listing may resolve current provider identity without catalog migration. A historical selection without a native provider pin still requires its separately owned resolver; this implementation does not pretend an index ID establishes one.

Automatic body inspection is disabled for these selected documents. The metadata HEAD and typed start are the only new operations. Source body text, evidence promotion, placement approval and hash requirements are absent from dispatch. Full retained text is fetched only by the explicit document reader. Dev remains blocked before version lookup/start.

Only tab-local metadata/references are persisted; source bodies are not. Browser persistence and workflow references are not formal evidence or a catalog migration. Unsupported/deleted/changed/forbidden/unpinned results remain visible and dispatch no workflow. Original object paths and provider versions are preserved.

The browser fixture exercises actual Sources/Read components and clients against isolated synthetic HTTP records. Its Unicode selected object and unrelated listed sentinel are not real case sources. Native Intake catalog/mounted selection, production B2 authorization, actual Go/Temporal processing, matching worker assembly and search acceptance remain separate integration gates.

Docstore related retrieval403 remains unresolved; local receipts do not prove hosted delivery/indexing. No publication, real body read, case mutation or paid processing occurred.

The reader also exposes Search this document using the current authenticated workflow and returned source-version/body references. U09 owns the destination SearchView and complete search→result→source-return acceptance. Original source_workflow_id is never substituted for the authenticated current workflow in navigation.

Existing unit tests for folders, SMS/AI/legacy processing and disabled-state predicates now explicitly supply the new non-document selection state (false/null). No new component or function substitutes were introduced, and their assertions remain intact. The actual selected-document browser journey is the integration proof for this new branch.
