# Bulk AI chat Package import

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c

- **DEAD** — Brain retirement is in [DEAD-PIVOTED](../DEAD-PIVOTED.md).
- **PIVOTED** — Bulk exports split by native conversation or thread. Workbench redesign is a separate task.
- **RULINGS** — [Official bulk AI chat exports](../decisions/2026-12-02-bulk-ai-chat-conversation-documents.md). The [Package API contract](../specifications/platform-api-spec.md) specifies verified placement readback.
- **UNCOMMITTED** — None in this lane.
- **BLOCKED ON OWNER** — None. Coordinate the JSONL workflow with the owner of [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22).

Studio created the `chats` Cell `ctr_e2f13a3a82cc1fcbf0826f29ad7835c5` and imported the exact selected Claude ZIP through its normal selection and approval API. Enumeration `5b62f5bede44347416b51524d6d0e7ba` is complete with one file. Membership revision 2 lists `claude_20260530` (`pkg_08fd9c73021de2285c3a192031fed5d5`). Workflow `placement_e3c2a4725c3be56b19c8b83d278c4aa0` completed with receipt `58028b54ffae3cb4307368499e48caf1`.

The native Cell bucket returned the ZIP (23,762,634 bytes), `.PACK/package.yaml`, and `.PACK/manifest.json`. Studio's move hid the old name. The original B2 version is still readable and has the same SHA-256 as the placed ZIP, `8fd4fa4e4304035b7d8e0e3779b8d312adafbcd770b7543d0ee6663bfe72cd6c`. The exact source version is in the Package membership and the exact destination version is in the placement publication. DuckDB read the placed export without disk staging and counted 203 conversations and 3,525 turns.

`97e72d78b` deployed the Case Vault prefix mapping on the API and worker. `1419c7305` deployed Package receipt readback on the API. `GET /v1/packages/pkg_08fd9c73021de2285c3a192031fed5d5` returned `placed`, `written`, one verified member and both metadata paths. The pre-existing `chatgpt` Package detail remained readable.

## Conversation documents and created works

`a52c2a9d1` wired `split_chat_export` and `recover_chat_works` to separate activities through the existing LangChainGo agent tool workflow. `c25033ed7` preserves the original source coordinate and handles the export's ID-less native artifact results. Both commits deployed to the existing Proffer worker through Coolify; deploys `ycbk6ndqrgxbrs8uo35o59gn` and `viu8zzjpzxxvbtajijtqurn5`.

Split workflow `agent-tool-split_chat_export_activity-75fd2a270bb063f3` completed. It wrote `claude_20260530/conversations/` and `.PACK/conversations.json`. Native Cell bucket readback verified each payload, and a separate B2 listing matched all 203 file sizes to the manifest. The manifest contains 3,525 turns against the placed source version.

Recovery workflow `agent-tool-recover_chat_works_activity-75fd2a270bb063f3` completed. The live `.PACK/created-works.json` reports 22 works and 44 revisions, including 37 confirmed results and seven recoverable exported drafts without confirmation. One native call returned an error and 17 could not be reconstructed. The native conversations preserve those calls. An independent B2 listing matched the complete set of 44 revision files against the manifest.

## Created-work catalog

At Matt's request, the configured NVIDIA Nemotron 3.5 Lightning route cataloged every recovered revision. The live Workbench API returned 44 titles, categories and summaries in `.PACK/created-works-catalog.json` and 44 rows in `created-works-index.md` at the Package root. Each entry matches a source path and SHA-256 in the original work manifest. The verified category counts are 24 code/data, 14 legal documents, three research/reference and three timelines. A review refined the generic labels and removed unsupported filing language from three draft summaries. The catalog carries that review separately from the model route and source pins.

Next, bind these manifested documents to the existing verified-generation and Reference-work publication contracts, then wire the separate routing and grounded typed extraction passes. The registered LangExtract adapter expects exact source turns, a versioned recipe and configured LiteLLM model route. See [Stele TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22) and Engram `conv_Xb3NqeKbtnE_zF5nZU3AJ`.
