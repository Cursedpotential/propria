# S02 — Native AI Context return and reopening

Baseline: approved workspace-system 1.0.0-rc.1. Scope: additive source-selection binding required by the existing AI reader return journey. No card names, design values or workflow responsibilities change.

## Task and contract

A human opens a retained native ChatGPT conversation in `/read`, changes mode or selected conversation/branch/node, returns to all cards, and reopens Context without losing that exact selection. Native generation IDs are not legacy `ContextSelection` versions or AI MasterPin identities.

The native owner supplies `parseNativeChatGPTLocation`, `nativeChatGPTHref` and the `NativeChatGPTSelection` type from `src/lib/native-chatgpt-location.ts`. The reader owner supplies the `/read` host. The native viewer is the existing `NativeChatGPTViewer({selection,onSelectionChange})` exported by `src/components/intake/native-chatgpt-panel.tsx`. Reuse this complete viewer rather than copying its branch, source, original/ingested comparison or node behavior.

## Presentation and states

The twelve-card shell is unchanged. A valid native selection supplies an honest ChatGPT/context identity and exact unit/member/generation pins; conversation position and branch/node appear only when supplied. Compact cards remain read-only. Counts, source filename, original locator, metadata, catalog/index status and completion of unrelated processing are not inferred from these pins.

Context opens the native viewer with the exact selection; changing its selection serializes the same pins into the workspace URL and preserves the validated return destination. Back to all cards retains them. Explicit malformed or incomplete native parameters show a selection error and cannot fall through to human messaging, legacy source metadata or another native generation. Native selection takes precedence over residual legacy parameters.

## Ownership and validation

This chat owns changes only in workspace page/state/summary and its navigation tests. Native parser/viewer, `/read` host, Sources freshness and backend files remain with their current owners. Preserve all concurrent edits. Do not dispatch processing or create data for a UI proof.

Validate parser/viewer reuse, invalid-native fail-closed behavior, precedence over residual legacy pins, generation identity across open/back and conversation/branch/node/mode preservation. Run TypeScript, focused lint and standard smoke. Use an exact existing native generation only if available through its current API for remote browser proof; otherwise label that proof outstanding. Reuse approved tokens and final S01 geometry. This binding is not a claim that first-class Search, knowledge preview or catalog publication is complete.

## Local implementation record

Implemented in workspace page/state/summary and the standard smoke navigation test. The viewer is reused directly. Native source-session identity comprises unit/member/generation; conversation position, branch, node and view changes retain that session. Validated native links discard conflicting legacy coordinates on navigation. Invalid native selection blocks legacy queries and handlers and presents an explicit source-choice recovery action.

The twelve workspace navigation tests cover legacy and native precedence, exact position serialization, return preservation, invalid pins and generation-based session identity. TypeScript and focused ESLint passed. At the worker's final check the full shared smoke suite had 279 tests: 271 passed, zero failed, eight environment-gated skips. Later root visual-copy and focus corrections are included in the candidate checks recorded in S01/QA. The owner authorized scoped VPS verification at 15:35 EST on November 5; browser results must identify the exact source candidate separately from deployment acceptance. No new data was created for this slice.

The reader owner supplied an exact already-retained generation and message-node receipt for the planned browser case, recorded in the coordination acceptance document (lines 80–95 at handoff). Its explicit empty branch means **all mapping nodes**, not an inferred current branch. This real source can prove exact-turn reopening but has no multi-child branch coverage. Capture only the necessary controls and state by framing the screenshot above conversation bodies; do not mask, rewrite or replace source content or identifying details. Keep source identities intact in private receipts. Actual original and readable content may be compared in memory without logging the body.

Static-preview navigation against the older live API does not certify the new independent ingested-reader endpoint or server-side generation enforcement. Those checks require the combined API deployment and a live readback of the same retained source. The browser receipt must distinguish compatibility/navigation proof from that post-deployment gate. No new processing dispatch or export is required.

## Combined visual correction

The checksum-verified `b2054686295603350c27b694140a69ef1e892ed8` preview passed all 77 browser assertions, including the exact retained native turn, all three modes, refresh, overview reopening, original Sources return, and malformed-pin isolation. Actual image inspection still found unreadable inactive mode labels, missing embedded-reader inset/spacing, and the direct `/read` entry's legacy application frame. Behavioral assertions did not clear those visual defects.

The combined `203eb99231d9c4488dfa3e46dd5f8cbdc1ddfd91` candidate includes native mode contrast (`e0863f95a`), the scoped workspace embedding adapter (`0b0f9f919`), and direct native-entry reuse of the approved Workspace Context host (`203eb9923`). The reader uses the existing `workspaceHref` serializer and replace-navigation pattern; exact native coordinates, explicit empty branch, return destination and invalid selection remain under the existing contract. No duplicate native host remains. Focused TypeScript/lint, token contracts and route checks passed for their owning changes. Combined browser results must be recorded in `design-qa.md` before treating the corrections as visually verified.
