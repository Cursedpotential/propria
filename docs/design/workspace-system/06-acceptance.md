---
status: proposed-for-owner-approval
version: 1.0.0-rc.1
---

# Acceptance and change control

The owner's November 5, 13:47 EST instruction is the approval gate: finish the design system, present the concrete package, and obtain approval before starting UI work. This gate comes from the owner, not an inferred plugin policy.

## Design approval

The review unit is the versioned package and its manifest digest. Record approval with actor, time, exact version/hash, scope and any exceptions. Keep proposal status until that happens. The package's design completion, its indexing, application implementation, tests, integration, deployment and owner acceptance are distinct states.

Approval of the baseline permits the first bounded implementation slice. Before each later slice, prepare the brief below. Material departures in names, card responsibilities, workflow, source/evidence semantics, donor capability or visual direction return to the owner for discussion. Routine pixel calibration within approved tokens and tolerances does not need a fresh approval conversation.

## Required slice brief

1. User task and current workflow contract, exact source/revision and return journey.
2. PNG region or approved component pattern, target dimensions and proposed expanded arrangement.
3. Exact donor files/revision, capability checklist, retained behavior, adaptations and notices.
4. Compact/expanded plus loading, empty, partial, stale, error and conflict states.
5. Every action mapped to an actual command/readback; readiness gaps and what is intentionally absent.
6. A reviewable visual/state description before edits, changed file boundary, test plan and acceptance result.

Template:

```text
Slice / baseline version:
Owner task:
Selected source + current API contract:
Visual reference and donor components:
Retained capabilities / adaptations:
States + navigation/draft restoration:
Commands + receipts + failure behavior:
Files owned / concurrent changes to preserve:
Validation and screenshot cases:
Approval required for any deviation:
```

## Visual gates

| ID | Pass condition |
|---|---|
| V01 | Open the original PNG and exact latest screenshot. Compare at 1672 × 941, equal zoom and equivalent selected-source state. Record viewport, browser, app SHA and source scope. |
| V02 | Neutral canvas/panels, subdued decorative edges, blue accents, type hierarchy and left alignment match foundations; no inherited warm-paper, indigo or blue-gray theme. |
| V03 | At reference scale, sidebar 182 px ±4, header 54 px ±4, main inset 22 px ±4 and first card row y=140 ±4; text/zoom exceptions are documented rather than clipped. |
| V04 | Distinct thumbnail/control/pill/bubble/circle shapes; meaningful card-specific content; no universal centered placeholder or fake metrics. |
| V05 | Twelve-card proposal and new domain summaries are checked against the approved package after approval; original nine-card pixel placement is not falsely demanded for added domains. |
| V06 | Selected, hover, focus, disabled, loading and error appearances are inspected. Focus boundaries remain clear even though decorative edges are quiet. |
| V07 | Verify 1440, 1280 and narrow/zoomed desktop layouts. Text and controls remain available; no overlapping nested scrollbars or forced tiny text. |

Screenshot differences are reviewed semantically as well as by image comparison. Font rasterization may differ; new blue-gray surfaces, moved controls, wrong hierarchy and missing content are not dismissed as anti-aliasing. No arbitrary image-diff score alone constitutes approval. Use real authorized data for workflow proof; a clearly labeled visual specimen can support component styling but cannot prove runtime integration.

## Interaction and data gates

| ID | Required proof |
|---|---|
| I01 | Each card opens its named module and returns to the same source, overview position and focus. Browser Back/Forward/deep links preserve valid state. |
| I02 | Condensed surfaces cannot edit, accept, move, retry or launch processing. Read-only navigation is clearly distinguishable. |
| I03 | Whole-row focus, checkbox selection, staged membership and accepted membership remain independent; placement is separate and never implicit. |
| I04 | Proposed knowledge output is from the real engine; validation binds exact inputs; changing inputs invalidates it; Completed is retained output with readback and source spans. |
| I05 | Messages and AI Context use distinct native readers. AI hits open exact turns in full context. Created-work reference status preserves AI origin and revisions. |
| I06 | Search opens indexed/pre-intake and processed hits, discloses live-discovery coverage, and carries an unprocessed item through intake to retained results without losing the query. |
| I07 | An uncataloged/unindexed-item case is actually tested through a supported storage connector; an indexed `/filesystem/search` response cannot pass this case. |
| I08 | Geo counts distinguish points/paths/visits and page versus total; map/table source return works. Media transcript search opens an exact timestamp with derived revision identified. |
| I09 | Every metric has unit, scope, revision/as-of and completeness; unknown/empty/failed/stale states are distinct. Every source link resolves to the intended record/span/version. |
| I10 | Drafts survive supported navigation/refresh, conflict is visible, source changes cannot apply an old draft to a new record, and stale completions are not shown as current. |
| I11 | Isolated query or service failure leaves unrelated modules usable; retries are supported and do not create unexplained duplicate jobs. |
| I12 | Every visible action is wired or explicitly unavailable with cause. Source implementation is not advertised as a live capability. |
| I13 | Container Originals/Extractions/Derived Works resolve the same stable identity. A retained derived generation is read back, found in the source catalog, found by indexed content and opened exactly; catalog/index partial publication and retry recover without duplicate payload or false completion. Follow [document 09's checks](09-container-derived-workspace.md#acceptance-requirements). |

## Accessibility gates

Keyboard traversal covers all controls and readings with visible, unobscured focus; no nested interactive card traps. Focus enters/exits expanded modules predictably. Screen-reader names identify module and source. Live status uses restrained announcements. Tables expose headers/selection; charts, maps and graphs have useful equivalent lists/tables and source links. Color is never the sole state signal. Long text, zoom, text spacing and reduced motion are exercised. Token contrast checks are necessary but do not certify the rendered app.

## Engineering and release gates after approval

Use current existing services, React/Vite/TanStack routes and source-aware APIs. Preserve concurrent work and active backend capabilities. Scope changes to explicit files; no destructive reset, cleaning or overwrite. Run the Workbench required lint/build/smoke/Storybook gates when product code changes. Browser-free smoke is not browser validation.

Run rendered browser journeys only in the already available VPS/CI/browser environment; never launch Chrome, Edge, headless browser or Playwright on the owner's machine. Do not create a container or database just for tests. Inspect actual deployment target, source SHA and main-branch configuration before an authorized release. Verify deployed screenshots and live readback separately from local tests. No deployment is part of this design-only delivery.

## Drift prevention

After owner approval, route Workbench agents to this README and manifest from its active AGENTS/design router. Bind application tokens from one source, and adapt donor themes at explicit boundaries. Keep one component catalog with documented states and evidence-linked stories. Update baseline screenshots only for an approved design change; never regenerate them merely to hide a regression.

Changes receive a short record: problem, relevant owner decision, before/after, affected components/workflows, exact new token values, validation and approval status. A newer document date does not override owner approval by itself. Prior files stay preserved; no old assets are deleted in this work.

Release review asks: Is it visually faithful? Does it complete the actual workflow? Are the source and state truthful? Can the user recover/return? Have donor capabilities been preserved? A successful HTTP response or nine/twelve card count answers none of these questions by itself.
