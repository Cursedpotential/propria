# ai_chat provider

> _Byline: Claude Code · Opus 5.5 · 2026-11-04; one package per shared export 2026-11-13_

AI-chat exports and transcripts (ChatGPT, Claude, Gemini, Perplexity, Qwen, Venice, unknown) as
**context-only** packages, never evidence (`identity.context_only = True`). The format is decided by
content, never by folder or file name.

**Package rule (owner, 2026-11-13; `docs/decisions/2026-11-13-packages-originals-dedup.md`):** a
package is a unit of dependency. Conversations are split later in processing (decoders, Chonkie),
never at packaging.

| Source | Packages |
|---|---|
| ChatGPT export ZIP (`conversations.json` with `chat.html`, `user.json`, images) | **one** package for the ZIP |
| Loose ChatGPT or Claude `conversations.json`, Claude export ZIP, Perplexity GDPR JSON | **one** package for the file |
| Loose transcript file (Markdown, text, HTML, a one-conversation JSON such as Gemini or AI Studio) | one package per file |
| Chat Memo text export | one `lines:a-b` package per conversation (not yet brought under the rule) |

A shared-export package lists the export file first (role `ai_chat_export`, no record pointer),
then one `ai_chat_transcript` member per conversation. Each of those members carries its record
pointer (`zip:/conversations.json#json:/[n]`, `json:/[n]`, `json:/conversations/[n]`) and the
conversation's title, native ID and creation time. `identity.conversation_count` says how many there are.

- `GET /api/packages/{id}/tree` lists each conversation as an entry (`conversations.json#json:/[n]`,
  with its title). `archives=true` also lists every other file in the ZIP.
- `GET /api/packages/{id}/preview?path=<zip>&entry=conversations.json%23json:/[n]` opens one conversation.
- `GET /api/documents/packages/{id}/turns?record_pointer=<pointer>` decodes one conversation. The
  turn IDs are UUIDv5 of the source URI plus the export-absolute JSON Pointer, so turn → package →
  container → original file holds. Without `record_pointer`, a package with several conversations
  answers 422 `record_pointer_required` and lists the pointers.

How a scan reaches it:
- Auto scans: a no-signature container is sniffed. When every member belongs to a conversation, the
  container becomes `ai_chat` (home `containers/ai-chats/<platform>/`). Otherwise it stays generic,
  with an `ai_chats_in_mixed_folder` finding.
- Explicit scans: provider `ai_chat`, or the owner's selected-export route
  (`POST /api/reassemble/ai-chat`, `manual_ai.py`, which gives one package per selected export).
- Rules and sources: the `detectors/ai_chat.py` docstring (ADR-0101). Tests: `tests/test_ai_chat_detector.py`.
