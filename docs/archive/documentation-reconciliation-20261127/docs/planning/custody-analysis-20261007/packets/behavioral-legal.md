# Lane packet — Behavioral and legal analysis

Packet ID: `behavioral-legal`

## Purpose

Define symmetric behavioral analysis and jurisdiction-scoped legal analysis.


## Dependencies

foundation-authorization, imports-corrections, temporal-agent-retrieval.

## Shared execution contract

Read [SHARED-CONTRACT.md](../SHARED-CONTRACT.md) first. No packet authorizes source transfer, tool call, write, evidence promotion, or release.

## Exact source sections

Read only relevant sections; cite source ID, line locator, and section ID from `sections/manifest.json`.
- [`dr-031-behavioral-decisions`](../sections/decision-register/dr-031-behavioral-decisions.md) — Behavioral decisions (`decision-register` lines 487–488; 25 chars; SHA-256 `2b8b6879b79d099d284e8531d4f062a338f142c5e4ff4e905774bcdd23e76af8`).
- [`dr-032-d-22-behavioral-taxonomy`](../sections/decision-register/dr-032-d-22-behavioral-taxonomy.md) — D-22 — Behavioral taxonomy (`decision-register` lines 489–518; 1309 chars; SHA-256 `f3285435270cb6faa748e9f759004f2d0e13bdbcd7bf2ff4e82ddb1b9ad812d5`).
- [`dr-033-d-23-symmetry-and-contrary-context`](../sections/decision-register/dr-033-d-23-symmetry-and-contrary-context.md) — D-23 — Symmetry and contrary context (`decision-register` lines 519–536; 560 chars; SHA-256 `6bc919990f1141847f734d41d9b1609cfa1c8a2164ca932666f9786cc28c80de`).
- [`dr-034-legal-decisions`](../sections/decision-register/dr-034-legal-decisions.md) — Legal decisions (`decision-register` lines 537–538; 20 chars; SHA-256 `a7584a866984285b1ccb6bba0240e249cd96bc37788af222b82b143a977cc9d2`).
- [`dr-035-d-24-jurisdictional-scope`](../sections/decision-register/dr-035-d-24-jurisdictional-scope.md) — D-24 — Jurisdictional scope (`decision-register` lines 539–552; 800 chars; SHA-256 `b79a3a679c826cea8b4f162ba88fa0a6b58dc39642bd03c623068021283acb8e`).
- [`dr-036-d-25-governing-documents-to-import`](../sections/decision-register/dr-036-d-25-governing-documents-to-import.md) — D-25 — Governing documents to import (`decision-register` lines 553–571; 592 chars; SHA-256 `00a5144229af15204851a4a0abbe0503002093c02bd490e11543fd3d03983d71`).
- [`dr-037-d-26-legal-content-release-status`](../sections/decision-register/dr-037-d-26-legal-content-release-status.md) — D-26 — Legal-content release status (`decision-register` lines 572–585; 748 chars; SHA-256 `51449a45afcc3ab86a23f8d0feab861321787c7b7cee883ed981a076c2ed306d`).
- [`dr-038-d-27-legal-strategy-review`](../sections/decision-register/dr-038-d-27-legal-strategy-review.md) — D-27 — Legal-strategy review (`decision-register` lines 586–597; 841 chars; SHA-256 `4b8db38024043322acdd7a66f9f888d1e8c1d248c2cf981fe550645db83642e3`).
- [`dr-039-d-28-legal-currentness`](../sections/decision-register/dr-039-d-28-legal-currentness.md) — D-28 — Legal currentness (`decision-register` lines 598–609; 499 chars; SHA-256 `f31c2cf20f83531218b3018bccc1c47759e9735e18babbdd5e91c7ca7aa5bf59`).
- [`sd-033-commitment-outcome-graph`](../sections/system-design/sd-033-commitment-outcome-graph.md) — Commitment-outcome graph (`system-design` lines 594–616; 516 chars; SHA-256 `102e6745a02e37e4d1d0239d3ea612ea00922491fec11312090a79bb4b28560a`).
- [`sd-034-pattern-graph`](../sections/system-design/sd-034-pattern-graph.md) — Pattern graph (`system-design` lines 617–643; 595 chars; SHA-256 `5256647875b05d2816f4b85f3f25eb0d2490eff4cc41d9e83388a0b83975f746`).
- [`sd-035-darvo-sequence-graph`](../sections/system-design/sd-035-darvo-sequence-graph.md) — DARVO sequence graph (`system-design` lines 644–665; 513 chars; SHA-256 `1ffa60d8d62dcb4e0c78610635db0f9b4c93a1d8a1cb0fcc7ad3574ba856c2b0`).
- [`sd-036-reality-conflict-graph`](../sections/system-design/sd-036-reality-conflict-graph.md) — Reality-conflict graph (`system-design` lines 666–687; 516 chars; SHA-256 `1245965013702e28c78a76b93679c61be92ab2b1f52a4f7bd059af236b7ce117`).
- [`sd-037-narrative-and-projection-graph`](../sections/system-design/sd-037-narrative-and-projection-graph.md) — Narrative and projection graph (`system-design` lines 688–710; 498 chars; SHA-256 `96f0d17b0af18253e0b36cdc7064db9b3f0405ed342fcfd27903dfc58e553427`).
- [`sd-038-influence-and-triangulation-graph`](../sections/system-design/sd-038-influence-and-triangulation-graph.md) — Influence and triangulation graph (`system-design` lines 711–737; 677 chars; SHA-256 `93e2ac6f6e545f7399853140f3121fa463557c845fe5a65cf4d02779ebb9619c`).
- [`sd-039-parent-child-relationship-graph`](../sections/system-design/sd-039-parent-child-relationship-graph.md) — Parent-child relationship graph (`system-design` lines 738–766; 932 chars; SHA-256 `7c31754f0a75145ba422ef63c67a2b1c32a3c242d1feea0b1939c52a0e79ef3e`).
- [`sd-040-child-impact-graph`](../sections/system-design/sd-040-child-impact-graph.md) — Child-impact graph (`system-design` lines 767–786; 479 chars; SHA-256 `e9db803cbdb6a747abf613f9f7a83507bf831c0afa8991a47199cc356d53b4fc`).
- [`sd-041-financial-graph`](../sections/system-design/sd-041-financial-graph.md) — Financial graph (`system-design` lines 787–817; 869 chars; SHA-256 `8aaedd9745eb3933727493976afce0859373511125b1ebe847d0c1fd1ed3586a`).
- [`sd-042-crisis-graph`](../sections/system-design/sd-042-crisis-graph.md) — Crisis graph (`system-design` lines 818–842; 653 chars; SHA-256 `f6d57798ed96994f4258509d649dd6a51f533e1bae0649e78dd31be416419169`).
- [`sd-055-legal-authority-graph`](../sections/system-design/sd-055-legal-authority-graph.md) — Legal-authority graph (`system-design` lines 1122–1147; 525 chars; SHA-256 `fa208a3c524ec1489929521aae2261198b9b8f7dd72b7a5fbe6441ee48d01b96`).
- [`sd-056-legal-procedure-and-deadline-graph`](../sections/system-design/sd-056-legal-procedure-and-deadline-graph.md) — Legal procedure and deadline graph (`system-design` lines 1148–1170; 659 chars; SHA-256 `28471320f5fb3f6c511fcc7bd64d7b08079832f6500f085945f6151a022ec281`).
- [`sd-057-legal-strategy-graph`](../sections/system-design/sd-057-legal-strategy-graph.md) — Legal-strategy graph (`system-design` lines 1171–1201; 734 chars; SHA-256 `0a59ba53965831ebac32c8365476d4dff1c8302be8432ee4e0ba285963fa5bd4`).
- [`sd-058-vulnerability-and-exposure-graph`](../sections/system-design/sd-058-vulnerability-and-exposure-graph.md) — Vulnerability and exposure graph (`system-design` lines 1202–1224; 588 chars; SHA-256 `8658ab99100d93fb5ce1d5cc1eafb3e0e8804bee9c525806ff514cdf7503d5ca`).
- [`sd-064-behavioral-taxonomy`](../sections/system-design/sd-064-behavioral-taxonomy.md) — Behavioral taxonomy (`system-design` lines 1313–1337; 4705 chars; SHA-256 `6c8440f3dc3aae22e916744fd61bb42ee057b546cd6a8b1d9222858f7be4b538`).
- [`sd-065-diagnostic-and-interpretive-restrictions`](../sections/system-design/sd-065-diagnostic-and-interpretive-restrictions.md) — Diagnostic and interpretive restrictions (`system-design` lines 1338–1350; 896 chars; SHA-256 `b64b8c694ee4fc839e1a5b494aac7dff07987992e7fa874ce0fa1ef50f331a4c`).
- [`sd-066-legal-analysis-controls`](../sections/system-design/sd-066-legal-analysis-controls.md) — Legal analysis controls (`system-design` lines 1351–1352; 28 chars; SHA-256 `13cd1915364142b4113dcdee423e037b4a8a6a2dffb1e756139b40cfd693fefc`).
- [`sd-067-legal-authority-requirements`](../sections/system-design/sd-067-legal-authority-requirements.md) — Legal authority requirements (`system-design` lines 1353–1371; 517 chars; SHA-256 `7d5d9bcf1a6166cb0f5d9f037640d252c2b218c0ca1ad9cd3951b16c702db33a`).
- [`sd-068-required-legal-strategy-output`](../sections/system-design/sd-068-required-legal-strategy-output.md) — Required legal-strategy output (`system-design` lines 1372–1393; 641 chars; SHA-256 `34272b2be3764dfe40908b0f3d4a299262eff6873778c77c9fe3c95f9a4e2a4e`).
- [`sd-069-toolkit-integration-rule`](../sections/system-design/sd-069-toolkit-integration-rule.md) — Toolkit integration rule (`system-design` lines 1394–1413; 374 chars; SHA-256 `0650e3b42f9bda6b9189ff470600bd62a3994006b163466867b49adc34516410`).
- [`sd-086-finding-construction`](../sections/system-design/sd-086-finding-construction.md) — Finding construction (`system-design` lines 1711–1724; 402 chars; SHA-256 `456e43569c0ebe95e2f6aaefdcbc186ccbe682d8c9a4cc90d78f42070dc60f25`).


## Work boundaries

- Compare this brief with current code, current owner decisions, deployment/runtime evidence, and source section before changing anything. Report conflict instead of silently resolving it.
- Prioritize existing authorized sources/services; confirm source/version, matter, principal, action and destination before real-data work.
- Keep writes additive/reversible. Attribute run/result to source generation, run, and implementation/schema version. Preserve pre-state, read back, and produce rollback receipt. Withdrawal/invalidation preserves history; never delete.
- Make only minimal isolated boundary tests; fixtures do not replace the live real-data slice or satisfy production gates.
- Keep originals unchanged. Do not grant evidence status, establish truth/admissibility, diagnose a person, or decide owner choices.
- Preserve symmetric treatment, contrary/exculpatory context, uncertainty, and exact citations with validation evidence.
- Keep unverified gates open; report unavailable retrieval routes and service limits.

## Acceptance criteria

Avoids diagnosis and truth/admissibility labels; compares conduct symmetrically; preserves contrary context; pins jurisdiction/version/pinpoint and legal currentness.

Deliver changed paths, exact sections used, current evidence/as-of time, live-slice result or precise blocker, readback and rollback receipt, and unresolved decisions. No completion claim may exceed evidence gathered.
