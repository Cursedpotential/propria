# ai_chat provider

> _Byline: Claude Code · Opus 5.5 · 2026-11-04; package rule 2026-11-13_

AI-chat exports and transcripts (ChatGPT, Claude, Gemini, Perplexity, Qwen, Venice, unknown) as
**context-only** packages, never evidence (`identity.context_only = True`).

**Package rule (owner, 2026-11-13; `docs/decisions/2026-11-13-packages-originals-dedup.md`):**
a package is a unit of dependency. An export ZIP whose conversations share one
`conversations.json` and one set of files (ChatGPT) is **one** package, with its conversations as
entries inside it. Conversations are split later in processing, never at packaging.
STUB: the detector still emits one package per conversation until the fix lands (tracked in
`docs/URGENT-TODO.md`). The format is decided by content, never by folder or file name.

- Auto scans: a no-signature container is sniffed; when every member belongs to a conversation the
  container becomes `ai_chat` (home `containers/ai-chats/<platform>/`), otherwise it stays generic
  with an `ai_chats_in_mixed_folder` finding.
- Explicit scans: provider `ai_chat`, or the owner's selected-export route
  (`POST /api/reassemble/ai-chat`, `manual_ai.py`).
- Rules and sources: `detectors/ai_chat.py` docstring (ADR-0101). Tests: `tests/test_ai_chat_detector.py`.
