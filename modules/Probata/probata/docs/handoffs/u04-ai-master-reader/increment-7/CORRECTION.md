# Read routing uses actual components — 23 October 2026

Owner correction: no stubs. The two ReadPage VM tests that replaced AiContextPackageWorkspace, CategoryLanding, HumanContextPreview, ContextPackageWorkspace, DecodedSourceViewer and other children have been removed from decoded-reader.contract.test.mjs. They are replaced by a real browser integration invoked from the same suite when READER_ROUTING_BROWSER points to the authorized VPS Chromium.

reader-routing.stories.tsx mounts the real ReadPage, TanStack router and query client, theme and actual child components. It does not replace fetch, React hooks, module imports or child viewers. reader-routing.browser.mjs serves synthetic records through an isolated local HTTP server; the unmodified production clients issue actual HTTP GET requests. This tests component and client integration without using or changing canonical case data, and does not claim a deployed backend test.

Coverage: category listing to package to original native human viewer; direct native human handle with real UUID validation; unchanged full-package link; real SBV conversation content; decoded source with spaces/plus signs and correct back-link; real next/previous HTTP page reads and replacement of prior message text; no AI package surface for human routes; no non-GET requests. Both 390px and 1440px are exercised.

This correction replaces the two component-substituted route checks, not the unrelated older bounded unit tests for paging/cancellation in the same file. Production reader logic is unchanged from the already verified route restoration. The new integration test must run on the VPS; it is intentionally skipped on ordinary browser-free smoke runs unless READER_ROUTING_BROWSER is supplied. It is never run on Windows.

Docstore related-update read returned 403 Forbidden. No bypass was attempted; hosted handoff/indexing are unverified.

Byline: Codex · GPT-6 · 2026-10-23.

Verification: lint zero errors/25 existing warnings; TypeScript/Vite and Storybook pass. The initial full smoke run was 301 total, 292 pass, one failure, eight skips: the new browser test activated Conversation before it rendered. After waiting for that actual control, the focused suite passes all six tests with no skips, including actual browser navigation at both widths. All 479 tested source files match independently and local source has no drift. Phone native-viewer and desktop decoded-viewer screenshots were visually inspected. The full suite was not repeated after the harness-only timing fix; both attempts remain preserved.
