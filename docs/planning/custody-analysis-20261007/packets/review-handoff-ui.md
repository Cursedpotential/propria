# Lane packet — Review, handoff, and interface

Packet ID: `review-handoff-ui`

## Purpose

Define human review, decision rights, audit, candidate handoff, and operator surfaces.


## Dependencies

foundation-authorization, imports-corrections, temporal-agent-retrieval, communication-geo, behavioral-legal.

## Shared execution contract

Read [SHARED-CONTRACT.md](../SHARED-CONTRACT.md) first. No packet authorizes source transfer, tool call, write, evidence promotion, or release.

## Exact source sections

Read only relevant sections; cite source ID, line locator, and section ID from `sections/manifest.json`.
- [`dr-040-human-decision-rights`](../sections/decision-register/dr-040-human-decision-rights.md) — Human decision rights (`decision-register` lines 610–611; 26 chars; SHA-256 `c3dbc760dcf197df5562c44473d8a13dd52199bb80afcc578cf513f0a5517382`).
- [`dr-041-d-29-identity-merges`](../sections/decision-register/dr-041-d-29-identity-merges.md) — D-29 — Identity merges (`decision-register` lines 612–623; 448 chars; SHA-256 `c653186dffa181e142652e07d4db833f643bab50d6a1eb2cc31a3d84dc08794b`).
- [`dr-042-d-30-finding-review`](../sections/decision-register/dr-042-d-30-finding-review.md) — D-30 — Finding review (`decision-register` lines 624–638; 346 chars; SHA-256 `5246d013d5efec51543ff2a8171a4632240a2ece03b2fe6cd9d19fa689d3fcde`).
- [`dr-043-d-31-candidate-handoff-approval`](../sections/decision-register/dr-043-d-31-candidate-handoff-approval.md) — D-31 — Candidate handoff approval (`decision-register` lines 639–644; 199 chars; SHA-256 `b2bb712dcaf5142de5125f0fa616d759181282599f51719486ff6e13cb5fd3f1`).
- [`sd-059-access-policy-graph`](../sections/system-design/sd-059-access-policy-graph.md) — Access-policy graph (`system-design` lines 1225–1244; 373 chars; SHA-256 `443a3bcd34fdf2d9dbbbdd457ff1860242630b3ba25c7b36b059402032ed24b8`).
- [`sd-061-review-and-audit-graph`](../sections/system-design/sd-061-review-and-audit-graph.md) — Review and audit graph (`system-design` lines 1261–1280; 364 chars; SHA-256 `d6e6fee665f17955bbe0df4db1f95121452dda58d50881c2f7e475435017f4d8`).
- [`sd-062-candidate-handoff-graph`](../sections/system-design/sd-062-candidate-handoff-graph.md) — Candidate-handoff graph (`system-design` lines 1281–1296; 264 chars; SHA-256 `92b18b92da8807d2fa3afe66a853604fd9a35bb6d697992e56b8a02ac9cc29c8`).
- [`sd-063-completed-artifact-graph`](../sections/system-design/sd-063-completed-artifact-graph.md) — Completed-artifact graph (`system-design` lines 1297–1312; 308 chars; SHA-256 `eeef0f10f8f2819acea871a885bfa55fd6178bb21864d1d3f83463c57b046a36`).
- [`sd-087-human-gates`](../sections/system-design/sd-087-human-gates.md) — Human gates (`system-design` lines 1725–1739; 988 chars; SHA-256 `d762bcf0493288b245a473cdd1b1066117db0bd8950edc846d5ec7d574ae6626`).
- [`sd-088-review-and-interface-surfaces`](../sections/system-design/sd-088-review-and-interface-surfaces.md) — Review and interface surfaces (`system-design` lines 1740–1770; 1877 chars; SHA-256 `209d98ac326af2c4ec3bc13de3d11c77a2f370cf91ac8e8838aef6428902fabf`).
- [`sd-089-security-privacy-and-prompt-injection`](../sections/system-design/sd-089-security-privacy-and-prompt-injection.md) — Security, privacy, and prompt injection (`system-design` lines 1771–1788; 937 chars; SHA-256 `6551a9dbfe9be0c590129856965f5454b515c133473fd0579592b3708c1cc57d`).


## Work boundaries

- Compare this brief with current code, current owner decisions, deployment/runtime evidence, and source section before changing anything. Report conflict instead of silently resolving it.
- Prioritize existing authorized sources/services; confirm source/version, matter, principal, action and destination before real-data work.
- Keep writes additive/reversible. Attribute run/result to source generation, run, and implementation/schema version. Preserve pre-state, read back, and produce rollback receipt. Withdrawal/invalidation preserves history; never delete.
- Make only minimal isolated boundary tests; fixtures do not replace the live real-data slice or satisfy production gates.
- Keep originals unchanged. Do not grant evidence status, establish truth/admissibility, diagnose a person, or decide owner choices.
- Preserve symmetric treatment, contrary/exculpatory context, uncertainty, and exact citations with validation evidence.
- Keep unverified gates open; report unavailable retrieval routes and service limits.

## Acceptance criteria

Records actor, scope, source, generation, time, and outcome; separates handoff from evidence promotion; preserves reversible invalidation/history; shows citations and contrary context.

Deliver changed paths, exact sections used, current evidence/as-of time, live-slice result or precise blocker, readback and rollback receipt, and unresolved decisions. No completion claim may exceed evidence gathered.
