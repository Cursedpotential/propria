# Lane packet — Imports and corrections

Packet ID: `imports-corrections`

## Purpose

Define authorized imports, provenance, temporal corrections, and custody/evidence workflow boundaries.


## Dependencies

foundation-authorization.

## Shared execution contract

Read [SHARED-CONTRACT.md](../SHARED-CONTRACT.md) first. No packet authorizes source transfer, tool call, write, evidence promotion, or release.

## Exact source sections

Read only relevant sections; cite source ID, line locator, and section ID from `sections/manifest.json`.
- [`dr-015-import-decisions`](../sections/decision-register/dr-015-import-decisions.md) — Import decisions (`decision-register` lines 234–235; 21 chars; SHA-256 `29a70cbc0f7750bed45de661c56ae2748927e02d6f0a48d563c53398394bdee7`).
- [`dr-016-d-10-authorization-to-send-context-to-surrealdb`](../sections/decision-register/dr-016-d-10-authorization-to-send-context-to-surrealdb.md) — D-10 — Authorization to send context to SurrealDB (`decision-register` lines 236–255; 725 chars; SHA-256 `df0ddc06189974cccaef9e14f8128bcaa67a0d755027a863d06dccebe5ed38e4`).
- [`dr-017-d-11-first-vertical-slice-source`](../sections/decision-register/dr-017-d-11-first-vertical-slice-source.md) — D-11 — First vertical-slice source (`decision-register` lines 256–276; 880 chars; SHA-256 `a1376faf07a5ee79cdb64e5e0af304d0a3b35f65538205ecebf53464ee2ee0ba`).
- [`dr-018-d-12-ai-chat-handling`](../sections/decision-register/dr-018-d-12-ai-chat-handling.md) — D-12 — AI-chat handling (`decision-register` lines 277–297; 726 chars; SHA-256 `7fa3bee60e3bc15813d4475fe90179f0cb33ceb92a77b5d664645123c6793e75`).
- [`dr-019-d-13-sources-ineligible-for-formal-promotion`](../sections/decision-register/dr-019-d-13-sources-ineligible-for-formal-promotion.md) — D-13 — Sources ineligible for formal promotion (`decision-register` lines 298–317; 682 chars; SHA-256 `a6b1b2207e7c480c2ecd23f5b23ba9920a17fe079d870d596865994a2291526b`).
- [`dr-020-d-14-original-source-policy`](../sections/decision-register/dr-020-d-14-original-source-policy.md) — D-14 — Original-source policy (`decision-register` lines 318–339; 561 chars; SHA-256 `10c1d134abb88c8cfb1a1bc7236d0fa4be2882187ce13c04c2c1fe5da74c49fe`).
- [`dr-021-evidence-workflow-decisions`](../sections/decision-register/dr-021-evidence-workflow-decisions.md) — Evidence-workflow decisions (`decision-register` lines 340–341; 32 chars; SHA-256 `96c2bbcaae247d50df29d0b6aaf47e847bca9c780b9608727da3290dc95d7e94`).
- [`dr-022-d-15-evidence-authority`](../sections/decision-register/dr-022-d-15-evidence-authority.md) — D-15 — Evidence authority (`decision-register` lines 342–364; 798 chars; SHA-256 `89d032a41c9f275946c96db03f1807ca5e32ddb5c15b1674ed8337f7e4226fb6`).
- [`dr-023-d-16-completion-receipt`](../sections/decision-register/dr-023-d-16-completion-receipt.md) — D-16 — Completion receipt (`decision-register` lines 365–385; 1113 chars; SHA-256 `2ede8397d0268fffc823fe7ff1848065e6f46c3ce229ebf5c6f551875085331f`).
- [`dr-024-d-17-write-protections`](../sections/decision-register/dr-024-d-17-write-protections.md) — D-17 — Write protections (`decision-register` lines 386–398; 591 chars; SHA-256 `d4c0a69ff5b2930fe722a8b8ebf944f473d0d8d8d2e47735570a1841ace2630b`).
- [`sd-024-provenance-envelope`](../sections/system-design/sd-024-provenance-envelope.md) — Provenance envelope (`system-design` lines 379–411; 1000 chars; SHA-256 `6498f66978229c4becaedd685c65bd7f21111a61ceaea6590fb1c9f6804755e2`).
- [`sd-025-time-and-correction-model`](../sections/system-design/sd-025-time-and-correction-model.md) — Time and correction model (`system-design` lines 412–443; 858 chars; SHA-256 `c1df5ce5ca19c0a5865b7b9dfab9e5fb93eb22558d70ee62845e3e1551761842`).
- [`sd-027-source-and-lineage-graph`](../sections/system-design/sd-027-source-and-lineage-graph.md) — Source and lineage graph (`system-design` lines 446–472; 558 chars; SHA-256 `1f5cb89d225fbd15757d98918add76e4b384b1e2b43b0c9bcd593d7554cd98bb`).
- [`sd-060-dependency-and-invalidation-graph`](../sections/system-design/sd-060-dependency-and-invalidation-graph.md) — Dependency and invalidation graph (`system-design` lines 1245–1260; 303 chars; SHA-256 `5b9f6db1614b2ab94c98d393a88dfc4415fb313a20319a07cddef0cab1b44de9`).


## Work boundaries

- Compare this brief with current code, current owner decisions, deployment/runtime evidence, and source section before changing anything. Report conflict instead of silently resolving it.
- Prioritize existing authorized sources/services; confirm source/version, matter, principal, action and destination before real-data work.
- Keep writes additive/reversible. Attribute run/result to source generation, run, and implementation/schema version. Preserve pre-state, read back, and produce rollback receipt. Withdrawal/invalidation preserves history; never delete.
- Make only minimal isolated boundary tests; fixtures do not replace the live real-data slice or satisfy production gates.
- Keep originals unchanged. Do not grant evidence status, establish truth/admissibility, diagnose a person, or decide owner choices.
- Preserve symmetric treatment, contrary/exculpatory context, uncertainty, and exact citations with validation evidence.
- Keep unverified gates open; report unavailable retrieval routes and service limits.

## Acceptance criteria

Uses exact authorized source/matter; preserves originals; records source/version/locator and run attribution; correction is append/invalidate/withdraw with readback and rollback receipt; no approval is inferred.

Deliver changed paths, exact sections used, current evidence/as-of time, live-slice result or precise blocker, readback and rollback receipt, and unresolved decisions. No completion claim may exceed evidence gathered.
