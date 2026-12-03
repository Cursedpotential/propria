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

Next, run the approved native-conversation split inside the existing LangChainGo workflow and publish one JSONL document per conversation under the Package. The DuckDB read verified the input. Tool wiring and JSONL publication are still open. See [Stele TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22) and Engram `conv_Xb3NqeKbtnE_zF5nZU3AJ`.
