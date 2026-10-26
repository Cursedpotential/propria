# Imported human Results continuation

Codex, GPT-6, 2026-10-24. This additive UI increment follows native-package commit
`2872296cbb69fb4fc47aad4ee031318080a59075`. Existing live Imported human messages
are available independently of native package processing. The native package path
retains its existing truth and guards; this continuation adds no processing.

ReadConversation retains its current MessageBubble default and message query.
For returned SMS/Facebook sources, Results uses the same loaded pages through the
existing RAGFlow ChunkResults component. The `message_view=results` URL and actual
`around` record ID preserve selection on reopen. Existing older-page loading and
the authoritative response source-ID/mismatched-URL explanation remain in place.

The adapter retains the complete supplied message DTO. Source version, normalized
generation and ordinal come only from message.attribution. Missing coordinates
stay null. Record IDs describe Imported normalized records, not native provider
pointers. Hashes, revision numbers and review state are not fabricated. Original
conversation links preserve actual source/thread/message IDs and clear Results.

No API, SQL, grants, dependencies, provider, authentication or processing changes.
The source contract was independently mapped by the parent's release auditor.
Focused tests are `web/smoke/imported-message-results.contract.test.mjs` and
`web/smoke/imported-message-results.browser.mjs`. The latter renders the production
application against synthetic HTTP and checks default chat, loaded-page Results,
keyboard selection, exact supplied pins, reopen and original-message navigation
at 390 and 1440 pixels. Exact committed-archive build/test/browser receipts are
kept under the matching unique VPS release snapshot directory. Source test proof
is separate from the parent-owned publication/deployment/live acceptance gates.
