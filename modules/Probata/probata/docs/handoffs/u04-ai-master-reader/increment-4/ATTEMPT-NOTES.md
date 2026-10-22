# Verification attempts

Byline: Codex, 2026-10-21.

Attempt 1 matched all 20 transferred files and passed lint with zero errors/25 existing warnings. TypeScript then exposed the retained package editor dependency on newer metadata-table props, and the ReadPage return-type inference cycle. Ported the exact matching metadata-field-table from f3f92aef and added the explicit ReactElement return type. Attempt 2 covers the corrected 21-file source set. All original failed logs are preserved.

Attempt 2 passed lint and TypeScript/Vite build. Smoke failures were the missing committed u09-native-master fixture; the U09-only AiTopicResult UI test outside this port; the legacy decoded-reader test dependency map; and the old metadata title source assertion. Added the exact U09 fixture, retained the full upstream tests here, scoped this branch to the shared mapper tests, added throwing package-route stubs to the original-source reader regression, and ported the matching f3f92aef overlay assertion. No failing reader behavior was waived.
