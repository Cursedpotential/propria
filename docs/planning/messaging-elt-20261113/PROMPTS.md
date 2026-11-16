# Bounded implementation handoffs

Each prompt is for later execution after checking current Engram/ownership. No agents were dispatched by writing these prompts. Every command runs only after exact source is copied into the existing VPS devbox.

## Phase 0 — Baseline and bounded detector release

Review `VERIFICATION.md`, S1/A3/B1 and the four owned phone-detector files. Keep whole-file adoption and archive metadata. Re-run the two documented pytest groups inside the existing devbox after matching changed-file hashes. Exit: 126 checks pass and existing preview/navigation behavior remains available. Integrate only these paths on main, coordinate the current release owner, then verify the real released owner create/adopt flow. Do not auto-rescan/adopt old candidates or claim devbox equals deployment.

## Phase 1 — Catalog and discovery

Own only the agreed `ContainerStudio/src/propria_containerkit/catalog.py` and its callers/tests after coordinating existing catalog work. Read S2/A1/A4. Replace remaining `si.si_catalog_current` dependencies using the existing Unity/Delta reader, without new infrastructure or a second writer. Exit: every selected file/copy/version is reconciled or visibly ambiguous, and explicit detection populates only candidate tables. Frontend owner independently verifies the generated candidate/document DTOs and reload persistence through the current Workbench.

## Phase 2 — Adopted source through native records

Continue the already owned `Intake/.../investigation/studio_membership.py`, `package_process.py`, Studio filesystem resolver and Go `packageprocess` work; do not take ownership from chat `01a1d71f-b81f-7323-a5de-8ac1208226d4`. Read S4/A4. Retain source identity plus current B2 read pins, whole-package membership and existing Temporal Activities. Resolve disk-staging transport before using it for original data. Exit: one owner-selected adopted SMS backup publishes a readback-verified native generation, partial failures stay visible, retry does not duplicate it and Read opens the exact message.

## Phase 3 — Current-generation extraction

Coordinate the existing intermediate owner, then adapt `server/tools/extractors/entity_events/pages.py` and `server/analysis/intermediate/loaded.py` to the current ContextStore generation instead of old PG normalized rows. Read A1/A2. Reuse `SourceVersion`, `Generation`, `ContextRecord` and existing exact-span contracts. Exit: independently read stored person/event candidates back with native source locators and both message/event clock meanings; an unknown or missing field is retained as uncertainty, not fabricated.

## Phase 4 — Tags and expressed affect

Add only the agreed recipe/contract delta in existing `server/contracts/intermediate*`, extractor and worker registration paths; frontend extends current results/filters. Read S3 and `DATA-CONTRACT.md`. Keep topics, targeted sentiment and expressed emotion distinct; use LiteLLM and existing evaluation machinery. Exit: measured false positives/negatives and abstentions on bounded attributed examples, immutable model/recipe/input refs, and exact-span navigation in the VPS browser. No model winner or numeric threshold is preapproved.

## Phase 5 — Behavior, mood and performed-affect hypotheses

After the owner-directed analysis transition, reuse `BehaviorObservation`, `BehaviorAnnotation`, `PatternHypothesis`, captured-input and review contracts. Read S3. Exit: a hypothesis can show its exact episode, positive cues, contrary material, missing context, alternatives and disconfirmation tests for every speaker; no output claims access to internal emotions, diagnoses or evidence status.

## Phase 6 — Complete each messaging format

Extend `engine/packageprocess/routes.go`, existing parser Activities and format adapters, reusing donor parsers. Read A2/A3. A route name alone is insufficient: each format must complete source membership → native records → normalized messaging → derived candidates → search/view/source return with real stored readback and meaningful partial states. Validate on the existing devbox, deploy existing apps from main, then verify the actual authenticated flow. Retain original files and existing generation history.
