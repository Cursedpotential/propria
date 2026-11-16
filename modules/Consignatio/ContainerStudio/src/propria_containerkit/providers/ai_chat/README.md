# ai_chat provider

> **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of the monorepo's `docs/OWNER-RULES.md`).**
> 1. **Never split a file**: one file is never cut into several packages or turned into many files.
> 2. **Dependent files stay with their file**: a package is a file plus the files and folders that depend on it.
>
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval.
> _(Rule block: Claude Code · Opus 5.5 · 2026-11-16, tasks S5 and S5b.)_

> _Byline: Claude Code · Opus 5.5 · 2026-11-04; owner assembly/whole-export corrections recorded by Codex · 2026-11-13._

AI-chat exports and transcripts (ChatGPT, Claude, Gemini, Perplexity, Qwen, Venice, unknown) as
**context-only** packages, never evidence (`identity.context_only = True`). The format is decided by
content, never by folder or file name.

**Collection rule (owner, 2026-11-13 23:21 EST): one working container for all AI
chats, organized by service, then account; each complete export is one package.**
See the current AI-chat assembly ruling in the monorepo's `docs/OWNER-RULES.md`.
Preserve account evidence and flag unresolved identities for review. Candidate
groupings from a detector are not separate created containers or physical homes.

**Package rule (owner, 2026-11-13; `docs/decisions/2026-11-13-packages-originals-dedup.md`):** a
package is a unit of dependency. Conversations are split later in processing (decoders, Chonkie),
never at packaging.

| Source | Packages |
|---|---|
| ChatGPT export ZIP (`conversations.json` with `chat.html`, `user.json`, images) | **one** package for the ZIP |
| Loose ChatGPT or Claude `conversations.json`, Claude export ZIP, Perplexity GDPR JSON | **one** package for the file |
| Loose transcript file (Markdown, text, HTML, a one-conversation JSON such as Gemini or AI Studio) | one package per file |
| Chat Memo text export | **one** package for the whole export file |

A shared-export package includes its whole source export (role `ai_chat_export`,
no internal record pointer), plus dependent external companions only when they
belong to that export. It does not add one member per conversation, JSON pointer,
archive entry or line range. ZIP contents stay together in the ZIP. Keep the
real-file signatures, bounded fingerprint reads and format/platform recognition.

Conversation decoding belongs to later processing. Archive/turn reader endpoints
do not define discovery membership or authorize splitting exports into packages.
The service/account folder layout is a reviewed assembly/placement responsibility;
this provider's recognition metadata does not itself create or move a container.

How a scan reaches it:
- Auto scans: a no-signature candidate group is sniffed. When every member is recognized as AI-chat material, the
  candidate becomes `ai_chat`. Its legacy platform `home` hint is discovery metadata, not the created collection's home. Otherwise it stays generic,
  with an `ai_chats_in_mixed_folder` finding.
- Explicit scans: provider `ai_chat`, or the owner's selected-export route
  (`POST /api/reassemble/ai-chat`, `manual_ai.py`, which gives one package per selected export).
- Rules and sources: the `detectors/ai_chat.py` docstring (ADR-0101). Tests: `tests/test_ai_chat_detector.py`.
