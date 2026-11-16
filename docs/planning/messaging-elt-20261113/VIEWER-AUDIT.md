# SBV frontend port and current message-reader readiness

Question: Matt, 2026-11-14 00:17 EST. The intended reuse was SBV backend/parser logic in the Go engine and SBV frontend as the message viewer, keeping its conversation shape and incorporating suitable Facebook/iMessage donors.

## Answer supported by source

**The frontend was ported. It was not only a backend import. Complete current messaging acceptance is not established.**

| Upstream source in `modules/forks/sbv/frontend/src/components` | Workbench port under `web/src/components/sbv` | Preserved behavior / scope |
|---|---|---|
| `MessageThread.jsx` | `message-bubble.tsx` | Incoming/outgoing alignment, bubbles, group sender labels, timestamps, highlighted messages, expandable text and attachment slots. Explicit source attribution in header. |
| `MessageThread.jsx` | `message-thread-view.tsx` | Conversation mode, chronological paging, scroll handling and media toggle. This older port explicitly omits some upstream print/PDF and bidirectional offset-window behavior. |
| `ConversationList.jsx` | `conversation-list.tsx` | Contact/name/number display, last-message summary, dates, count and keyboard/shareable navigation. |
| `LazyMedia.jsx` | `attachment-preview.tsx` | Image/video/audio and metadata fallback through Propria media routes; original SBV axios/backend routes are adapted. |
| Media grid/carousel and vCard components | `media-only-grid.tsx`, `media-only-carousel.tsx`, `vcard-preview.tsx` | Retained donor behaviors with platform data/visual tokens. Presence is not a live format-parity proof. |

The source fork and frontend remain in the monorepo. The Workbench consumes adapted React/TypeScript components, not a separately running SBV frontend. No separate donor server is required to reuse those components.

## Current consumption

Older `components/read/read-conversation.tsx`, `read/unit-workspace.tsx` and `read/record-inspection.tsx` import `MessageBubble`. The older unit workspace still has PostgreSQL wording and `imported-client.ts` routes; this is not the whole current reader architecture.

The newer `components/context/context-message-reader.tsx` imports `MessageBubbleContent` directly (line 6) and renders native records with it (around line 324). Its client uses `/api/context-reader`, with exact unit/occurrence/version/generation pins and bounded ordinal pages. The workspace's Messages/Context/document surfaces route a selected canonical source to this reader in `app/unit-workspace/page.tsx`. It has Conversation/Table views, search within loaded records, pagination, native record inspection, original/normalized/twin inspection and attachment rendering hooks.

`NativeRecordBubble` derives direction from explicit retained direction or SBV SMS type; unknown direction remains unknown. `NativeAttachment` displays a real authorized canonical attachment URL or the retained locator/status. Those hooks do not establish that every parser emits the needed URL, participant perspective or format-specific metadata.

`SourceMessagePreview` also reuses the SBV bubble/conversation-list shape for explicitly selected original SMS backups before processing. That read-preview is not evidence of database ingestion, normalization or complete attachments.

## Current donor register versus code

`docs/DONORS.md:27` says the SBV viewer is already ported and real on old PG data but needs SurrealDB repointing. The current canonical ContextMessageReader is more advanced than that description. Therefore the register alone understates current source integration; it still does not prove live human-message acceptance. Do not edit the shared donor register around concurrent work without an evidence-backed owner increment.

The planned `FB-Messages-Archive-Explorer` donor (`messengerExport` services / `attachmentReferenceIndex`) is explicitly marked **not in repo** at `DONORS.md:28`. Messenger parser support is separate from adoption of that frontend donor. Current iMessage-specific workflow routes also have parser gaps listed in README. No full Facebook/iMessage donor integration is claimed.

## Live inspection

An independent tab in the existing VPS browser loaded the deployed `/read`: HTTP 200, heading **Context review**, no render exceptions/alerts, zero message bubbles, and **No ingested category placements are available. Open Sources to inspect source placement.** The response loaded the message-bubble and conversation-list assets successfully. This confirms a served frontend, not a populated conversation.

The first workspace probe used an unrecognized `section=context` parameter and therefore showed the overview; it is not evidence of the expanded reader. Source inspection established current URLs use `view=messages` / `view=context`; a follow-up uses this task's own VPS browser/profile after the shared browser closed. Final route receipt is retained under `/home/kasm-user/work/messaging-elt-01a1d85b/viewer/receipt.json`. No other chat's tab/profile was modified; no case source was selected or processed.

Final authenticated browser check passed for the actual `/workspace?view=messages` and `/workspace?view=context` URLs: both rendered their correct module heading (Messages / Context Reader), with no alerts or browser exceptions. Messages reported no source selected; no bubbles were present because no human source/generation was selected. This verifies the deployed module entry points and empty-state rendering, not populated-message or attachment correctness. The task-owned VPS browser was closed by the verifier. The initial startup-port race and the closed shared-browser port were corrected; neither attempt was counted as a successful module check.

## Remaining acceptance

1. A real adopted human-message generation opens in Messages with the intended SBV list/thread/inspector proportions and current dark tokens.
2. Sent/received and group participants remain correct when switching between source observations of the same canonical message; dedup does not erase source perspective.
3. Images/audio/video/vCards and missing attachments resolve through the authorized source-linked B2 routes.
4. Paging, selected-message deep links, reload/Back and original-message return preserve position and exact source/version/generation.
5. Facebook/iMessage-specific adaptations preserve native structure and donor capabilities; compare the actual source donor side by side before design acceptance. Printing/export and other omitted upstream features remain explicit open scope.

No UI product code was changed. Backend/parser port, frontend port, canonical-reader integration, deployment, actual populated rendering and owner design acceptance remain separate states.
