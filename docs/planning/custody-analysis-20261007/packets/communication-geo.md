# Lane packet — Communication and geospatial analysis

Packet ID: `communication-geo`

## Purpose

Define source-linked communication and location analysis, including temporal and device/person separation.


## Dependencies

foundation-authorization, imports-corrections, temporal-agent-retrieval.

## Shared execution contract

Read [SHARED-CONTRACT.md](../SHARED-CONTRACT.md) first. No packet authorizes source transfer, tool call, write, evidence promotion, or release.

## Exact source sections

Read only relevant sections; cite source ID, line locator, and section ID from `sections/manifest.json`.
- [`dr-025-communication-decisions`](../sections/decision-register/dr-025-communication-decisions.md) — Communication decisions (`decision-register` lines 399–400; 28 chars; SHA-256 `ea227305631ac13059e926fc176343a2d6c0b368d66924107cc6fcb94ba95e4f`).
- [`dr-026-d-18-communication-graph-family`](../sections/decision-register/dr-026-d-18-communication-graph-family.md) — D-18 — Communication graph family (`decision-register` lines 401–418; 680 chars; SHA-256 `1ca375a7d03f989d83f0119221e3bdf44aac2f02e3fd123df45823714a2943d4`).
- [`dr-027-d-19-court-order-communication-restrictions`](../sections/decision-register/dr-027-d-19-court-order-communication-restrictions.md) — D-19 — Court-order communication restrictions (`decision-register` lines 419–438; 764 chars; SHA-256 `c8fc8cb38e1369222ea9931f529c73906445cae002e23168a18b8160ad5e8ebb`).
- [`dr-028-location-decisions`](../sections/decision-register/dr-028-location-decisions.md) — Location decisions (`decision-register` lines 439–440; 23 chars; SHA-256 `3be1242a7fc92dca5573a8b95c7a976a2841d80bf5c3d84c7c2a16a4d8688076`).
- [`dr-029-d-20-lawful-location-sources`](../sections/decision-register/dr-029-d-20-lawful-location-sources.md) — D-20 — Lawful location sources (`decision-register` lines 441–465; 946 chars; SHA-256 `7611fc4bdadd833d8948325582973d1e9c14fec19b2b054483c7aabf4d902a8e`).
- [`dr-030-d-21-device-person-separation`](../sections/decision-register/dr-030-d-21-device-person-separation.md) — D-21 — Device-person separation (`decision-register` lines 466–486; 655 chars; SHA-256 `7137e3243cc5dc9b014c508b0c3211008c23cc9679377262d6d0ffec45405193`).
- [`sd-032-interaction-graph`](../sections/system-design/sd-032-interaction-graph.md) — Interaction graph (`system-design` lines 560–593; 712 chars; SHA-256 `c50f67506d339a6a8deca9aaff84afc41d051638f72314a471e489282adb6ace`).
- [`sd-043-channel-graph`](../sections/system-design/sd-043-channel-graph.md) — Channel graph (`system-design` lines 843–865; 469 chars; SHA-256 `fc1b7d506a6bdb1b42e8b3fad695d4be6a8110ab4f5b093ebd3f6f2d22b40f17`).
- [`sd-044-message-graph`](../sections/system-design/sd-044-message-graph.md) — Message graph (`system-design` lines 866–889; 409 chars; SHA-256 `0140a0188ccdd84461e19d917fb96e51aa6c87542ef01e64fd35896fdb30e291`).
- [`sd-045-delivery-graph`](../sections/system-design/sd-045-delivery-graph.md) — Delivery graph (`system-design` lines 890–910; 571 chars; SHA-256 `5f19483abad024fa6c6ca715fbe23b681d739ce918b786024be3a1f7049634fd`).
- [`sd-046-request-response-graph`](../sections/system-design/sd-046-request-response-graph.md) — Request-response graph (`system-design` lines 911–951; 952 chars; SHA-256 `9392c3b083b63c76004a0e8f3a681582fcbdad227f4e1807018577baaeaa2fa4`).
- [`sd-047-blocking-and-access-graph`](../sections/system-design/sd-047-blocking-and-access-graph.md) — Blocking and access graph (`system-design` lines 952–973; 521 chars; SHA-256 `09f068afd6d514651186c7483c0ddf879abe79acd19ad88c51f798bfd46e97c2`).
- [`sd-048-platform-hopping-graph`](../sections/system-design/sd-048-platform-hopping-graph.md) — Platform-hopping graph (`system-design` lines 974–994; 527 chars; SHA-256 `ed6682aeaabe11575a7718722fb655205fd9cdbf7e8f3b0f460f1a5ec3c889e2`).
- [`sd-049-conversation-graph`](../sections/system-design/sd-049-conversation-graph.md) — Conversation graph (`system-design` lines 995–1016; 422 chars; SHA-256 `ce7b84bed45c0d84b2c72d917177c6a80830872452c75fdba5fde1f66b88c544`).
- [`sd-050-communication-gap-graph`](../sections/system-design/sd-050-communication-gap-graph.md) — Communication-gap graph (`system-design` lines 1017–1036; 456 chars; SHA-256 `089e4d70b84b3054ae36f0ce08c2d3e6efe8bcba98f82c183bd42511affceadb`).
- [`sd-051-governing-communication-protocol-graph`](../sections/system-design/sd-051-governing-communication-protocol-graph.md) — Governing communication-protocol graph (`system-design` lines 1037–1054; 475 chars; SHA-256 `bdff8f812935293849ad8d5f7ddc2a81639ac025e658803ff54b3103a39daca2`).
- [`sd-052-location-claim-graph`](../sections/system-design/sd-052-location-claim-graph.md) — Location-claim graph (`system-design` lines 1055–1071; 371 chars; SHA-256 `5e0c496e2fba8877c5895e9b9abe2057802da767da7feb7e3c5d2081c683597f`).
- [`sd-053-geospatial-observation-graph`](../sections/system-design/sd-053-geospatial-observation-graph.md) — Geospatial-observation graph (`system-design` lines 1072–1090; 509 chars; SHA-256 `250f8882ba77a644972bb1e2e402e7c8c8649ae47a4d4e29d60db97f578e1b9c`).
- [`sd-054-location-comparison-graph`](../sections/system-design/sd-054-location-comparison-graph.md) — Location-comparison graph (`system-design` lines 1091–1121; 650 chars; SHA-256 `3333fcc48fe12e1e6fecea6b0c3dc4b9ce5f19f320f92262e80539aaf5a2dfce`).
- [`sd-084-communication-analysis`](../sections/system-design/sd-084-communication-analysis.md) — Communication analysis (`system-design` lines 1683–1697; 414 chars; SHA-256 `54cb50fab1a75bac22bb0857502324e6a6beaeb7006de8a5a65c8a3467753833`).


## Work boundaries

- Compare this brief with current code, current owner decisions, deployment/runtime evidence, and source section before changing anything. Report conflict instead of silently resolving it.
- Prioritize existing authorized sources/services; confirm source/version, matter, principal, action and destination before real-data work.
- Keep writes additive/reversible. Attribute run/result to source generation, run, and implementation/schema version. Preserve pre-state, read back, and produce rollback receipt. Withdrawal/invalidation preserves history; never delete.
- Make only minimal isolated boundary tests; fixtures do not replace the live real-data slice or satisfy production gates.
- Keep originals unchanged. Do not grant evidence status, establish truth/admissibility, diagnose a person, or decide owner choices.
- Preserve symmetric treatment, contrary/exculpatory context, uncertainty, and exact citations with validation evidence.
- Keep unverified gates open; report unavailable retrieval routes and service limits.

## Acceptance criteria

Enforces communication restrictions and lawful source limits; separates device from person; preserves locators, contrary context, and review state.

Deliver changed paths, exact sections used, current evidence/as-of time, live-slice result or precise blocker, readback and rollback receipt, and unresolved decisions. No completion claim may exceed evidence gathered.
