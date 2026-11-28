# Lane packet — Foundation and authorization

Packet ID: `foundation-authorization`

## Purpose

Establish authority by domain, matter isolation, core object boundaries, and exact authorization gates.


## Dependencies

None; root contract.

## Shared execution contract

Read [SHARED-CONTRACT.md](../SHARED-CONTRACT.md) first. No packet authorizes source transfer, tool call, write, evidence promotion, or release.

## Exact source sections

Read only relevant sections; cite source ID, line locator, and section ID from `sections/manifest.json`.
- [`dr-002-purpose`](../sections/decision-register/dr-002-purpose.md) — Purpose (`decision-register` lines 3–8; 585 chars; SHA-256 `e4a210fee6a2271f8e2f5cc602fd38c72aaaaae344315fd390bde872391257e9`).
- [`dr-003-decision-statuses`](../sections/decision-register/dr-003-decision-statuses.md) — Decision statuses (`decision-register` lines 9–15; 508 chars; SHA-256 `3888d8594fe164e17447c71aacd7af95150543eae4cd8c21d2f9b65600bbe18d`).
- [`dr-004-binding-architecture`](../sections/decision-register/dr-004-binding-architecture.md) — Binding architecture (`decision-register` lines 16–17; 25 chars; SHA-256 `d1ff56ad0a01fc95ae4d2f91200cf18dc861559e4d1e855edb72a3df42e43b79`).
- [`dr-005-d-01-surrealdb-authority`](../sections/decision-register/dr-005-d-01-surrealdb-authority.md) — D-01 — SurrealDB authority (`decision-register` lines 18–47; 1276 chars; SHA-256 `4cdac8bfba152e76659ba4d365a7591f46c883c5ec13e87f898a579628788343`).
- [`dr-006-d-02-surrealdb-placement`](../sections/decision-register/dr-006-d-02-surrealdb-placement.md) — D-02 — SurrealDB placement (`decision-register` lines 48–71; 1030 chars; SHA-256 `f20f9cf04e794d64a61381b14104fd9b71c42a447bc6e0c902900e3cef589bae`).
- [`dr-007-d-03-matter-isolation`](../sections/decision-register/dr-007-d-03-matter-isolation.md) — D-03 — Matter isolation (`decision-register` lines 72–97; 958 chars; SHA-256 `5d9af1cd4e6ab55b7f5375dc1e4f46a36fa71211631e5fbd856b79018efe591e`).
- [`dr-008-d-04-schema-lineage`](../sections/decision-register/dr-008-d-04-schema-lineage.md) — D-04 — Schema lineage (`decision-register` lines 98–116; 1002 chars; SHA-256 `67f89faea9e5ad1f43a7acb8cc0bddbb60cdd8a70e4aa124cf60cb9754dc1afa`).
- [`dr-009-d-05-schema-style`](../sections/decision-register/dr-009-d-05-schema-style.md) — D-05 — Schema style (`decision-register` lines 117–163; 962 chars; SHA-256 `270018a7a894993b5019772ee7a9f30e5f89f7d8736432ae2743c0c23f21531a`).
- [`dr-010-d-06-graph-modeling-rule`](../sections/decision-register/dr-010-d-06-graph-modeling-rule.md) — D-06 — Graph modeling rule (`decision-register` lines 164–189; 814 chars; SHA-256 `ccdf9e474fd4da944fe1cf6a5adfef8d0785d04bb1fd673401abe4254eeb2fb6`).
- [`sd-003-governing-design-doctrine`](../sections/system-design/sd-003-governing-design-doctrine.md) — Governing design doctrine (`system-design` lines 11–12; 30 chars; SHA-256 `c737f9a85f772e81a76ae78b56fdda5d18915e5f12fa6232f7c39465eee1d9f0`).
- [`sd-004-system-purpose`](../sections/system-design/sd-004-system-purpose.md) — System purpose (`system-design` lines 13–28; 1206 chars; SHA-256 `fe74594debba865e7e2120f1858264bfa5cc0cbb34b1200db59aee834368594d`).
- [`sd-005-four-stage-boundary`](../sections/system-design/sd-005-four-stage-boundary.md) — Four-stage boundary (`system-design` lines 29–37; 1023 chars; SHA-256 `940def075ff94abfd17fc0d6b4efd23e105aa258976b40248863298df540c149`).
- [`sd-006-terminology-rules`](../sections/system-design/sd-006-terminology-rules.md) — Terminology rules (`system-design` lines 38–73; 677 chars; SHA-256 `ff2802f705a28c210c423072f375aab17c27a3cefe32ef1bab3f3d4d09cb0717`).
- [`sd-007-authority-model`](../sections/system-design/sd-007-authority-model.md) — Authority model (`system-design` lines 74–86; 847 chars; SHA-256 `abf7c46b544df66e1443f1590048e5f1375c0b9da6f53b3ab2d3d775292cc608`).
- [`sd-008-best-analytical-structure`](../sections/system-design/sd-008-best-analytical-structure.md) — Best analytical structure (`system-design` lines 87–128; 1176 chars; SHA-256 `e92d3f4614d4071658ae7deb57e500163a42992092dda327165825785493e1d2`).
- [`sd-009-existing-platform-findings`](../sections/system-design/sd-009-existing-platform-findings.md) — Existing-platform findings (`system-design` lines 129–130; 31 chars; SHA-256 `f07c399c55278fe944fd0e8a32792d1d35a3758a6b01c3f31ce7437e5020116c`).
- [`sd-010-existing-strengths`](../sections/system-design/sd-010-existing-strengths.md) — Existing strengths (`system-design` lines 131–145; 827 chars; SHA-256 `e00de0050a895c5c20d39dca5a1e2677aff975ccbab8cfa136be676c351a0ef3`).
- [`sd-011-toolkit-release-status`](../sections/system-design/sd-011-toolkit-release-status.md) — Toolkit release status (`system-design` lines 146–161; 825 chars; SHA-256 `059466efc70b544f084cd92273cfa7a0c00164c46023973a814c18eb7574dd15`).
- [`sd-012-current-structural-gaps`](../sections/system-design/sd-012-current-structural-gaps.md) — Current structural gaps (`system-design` lines 162–192; 4148 chars; SHA-256 `2c1e866706405590573fe97d770ee1d44cc88bf70fd56099e1aa5a660c608102`).
- [`sd-013-platform-stack`](../sections/system-design/sd-013-platform-stack.md) — Platform stack (`system-design` lines 193–209; 2209 chars; SHA-256 `f4a5f98dfa778a734e9876d7b9f550a334bd90736cad4e680fb6bfd95d0d52b7`).
- [`sd-014-smallest-coherent-architecture`](../sections/system-design/sd-014-smallest-coherent-architecture.md) — Smallest coherent architecture (`system-design` lines 210–223; 458 chars; SHA-256 `a8a8d4809ac1692207ff95cac146b3c8078e29457222cef378d2befe4e465e8b`).
- [`sd-015-core-data-model`](../sections/system-design/sd-015-core-data-model.md) — Core data model (`system-design` lines 224–225; 20 chars; SHA-256 `d2b28a3aca5d273d73bfe5d96f90c2d7334bc2c50005cf405bfd119aa82911d7`).
- [`sd-016-source-and-provenance-records`](../sections/system-design/sd-016-source-and-provenance-records.md) — Source and provenance records (`system-design` lines 226–242; 256 chars; SHA-256 `e1d4ca932e8224f4954ea0f27fb29b85a1e6b5e9191501c745b90a7e525efcb1`).
- [`sd-017-identity-records`](../sections/system-design/sd-017-identity-records.md) — Identity records (`system-design` lines 243–257; 224 chars; SHA-256 `066a1101cad7a41389b6009512ebd047098c6ba3b32d7063a9c0cc43a2d5dd97`).
- [`sd-018-statement-and-proposition-records`](../sections/system-design/sd-018-statement-and-proposition-records.md) — Statement and proposition records (`system-design` lines 258–274; 225 chars; SHA-256 `f078d240d0291af2ab88cd43d6f22ba2c25ed3863c6edb3758b33bcc250ea285`).
- [`sd-019-event-records`](../sections/system-design/sd-019-event-records.md) — Event records (`system-design` lines 275–289; 328 chars; SHA-256 `11f217f068913a45e8b438f1b039bc19ea6a6875add506e790e193cc666fce41`).
- [`sd-020-analytical-records`](../sections/system-design/sd-020-analytical-records.md) — Analytical records (`system-design` lines 290–306; 253 chars; SHA-256 `b0e6ee11e7a399517cce96a6873ec7ca31357b23f45be05c04eb8e317eed3d8b`).
- [`sd-021-legal-records`](../sections/system-design/sd-021-legal-records.md) — Legal records (`system-design` lines 307–329; 334 chars; SHA-256 `d7ff5ac0a233eab4054191db6cec92bace3f5fa9424629490b33848ede8fe490`).
- [`sd-022-handoff-records`](../sections/system-design/sd-022-handoff-records.md) — Handoff records (`system-design` lines 330–340; 165 chars; SHA-256 `2b6e298211cf4911f89ddc6101a5ad2360a391240c390ee0e990f0c14ca69d96`).
- [`sd-023-edge-assertion-model`](../sections/system-design/sd-023-edge-assertion-model.md) — Edge-assertion model (`system-design` lines 341–378; 962 chars; SHA-256 `6adc95ad8e10edbfffe9ecf238cce83d3e71e637e0a2badfd909797e1170d77e`).
- [`sd-026-complete-graph-catalog`](../sections/system-design/sd-026-complete-graph-catalog.md) — Complete graph catalog (`system-design` lines 444–445; 27 chars; SHA-256 `fee25bbf09a30ceadb761a76f95085540dd60528dad94aa2a3b47ddff70827cf`).
- [`sd-028-identity-and-alias-graph`](../sections/system-design/sd-028-identity-and-alias-graph.md) — Identity and alias graph (`system-design` lines 473–494; 536 chars; SHA-256 `64735663a26363cc6e048e9ce0c6751bea8c91a0f02d99026b7b0b6f94e7e533`).
- [`sd-029-account-and-proposition-graph`](../sections/system-design/sd-029-account-and-proposition-graph.md) — Account and proposition graph (`system-design` lines 495–519; 473 chars; SHA-256 `4c257d35e104f202539f26d56781fb1edcbce89bb46dcba57405682e7b46be79`).


## Work boundaries

- Compare this brief with current code, current owner decisions, deployment/runtime evidence, and source section before changing anything. Report conflict instead of silently resolving it.
- Prioritize existing authorized sources/services; confirm source/version, matter, principal, action and destination before real-data work.
- Keep writes additive/reversible. Attribute run/result to source generation, run, and implementation/schema version. Preserve pre-state, read back, and produce rollback receipt. Withdrawal/invalidation preserves history; never delete.
- Make only minimal isolated boundary tests; fixtures do not replace the live real-data slice or satisfy production gates.
- Keep originals unchanged. Do not grant evidence status, establish truth/admissibility, diagnose a person, or decide owner choices.
- Preserve symmetric treatment, contrary/exculpatory context, uncertainty, and exact citations with validation evidence.
- Keep unverified gates open; report unavailable retrieval routes and service limits.

## Acceptance criteria

Names authority by domain; preserves matter/source scope; separates analytical state from originals and formal evidence; identifies open owner choices; cites current repo/Docstore evidence with exact locators.

Deliver changed paths, exact sections used, current evidence/as-of time, live-slice result or precise blocker, readback and rollback receipt, and unresolved decisions. No completion claim may exceed evidence gathered.
