# Lane packet — Temporal and agent retrieval

Packet ID: `temporal-agent-retrieval`

## Purpose

Map orchestration, temporal state, traversal, checkpointing, idempotency, and bounded retrieval.


## Dependencies

foundation-authorization, imports-corrections.

## Shared execution contract

Read [SHARED-CONTRACT.md](../SHARED-CONTRACT.md) first. No packet authorizes source transfer, tool call, write, evidence promotion, or release.

## Exact source sections

Read only relevant sections; cite source ID, line locator, and section ID from `sections/manifest.json`.
- [`dr-011-orchestration-decisions`](../sections/decision-register/dr-011-orchestration-decisions.md) — Orchestration decisions (`decision-register` lines 190–191; 28 chars; SHA-256 `2bc6ee4e9f013316e3c111fd8f9afc3b844d749726ffcd3676199853d41b457a`).
- [`dr-012-d-07-temporal-langgraph-llamaindex-and-n8n`](../sections/decision-register/dr-012-d-07-temporal-langgraph-llamaindex-and-n8n.md) — D-07 — Temporal, LangGraph, LlamaIndex, and n8n (`decision-register` lines 192–202; 689 chars; SHA-256 `9f63e96c978054ce1e2fb31b996e34868de0e18dfebe522c74f96834d3013fe4`).
- [`dr-013-d-08-other-stores`](../sections/decision-register/dr-013-d-08-other-stores.md) — D-08 — Other stores (`decision-register` lines 203–215; 1013 chars; SHA-256 `c52eb99848f765ec13722fbcc28eb6b962ddf3e801fa27c39da007d8354aac29`).
- [`dr-014-d-09-incremental-processing`](../sections/decision-register/dr-014-d-09-incremental-processing.md) — D-09 — Incremental processing (`decision-register` lines 216–233; 419 chars; SHA-256 `147edbd83ba462734e476ad5f62746b36c653585f301f2014f7845f36375ab52`).
- [`sd-030-timeline-graph`](../sections/system-design/sd-030-timeline-graph.md) — Timeline graph (`system-design` lines 520–540; 477 chars; SHA-256 `63f8d37602be79caeaef125dbe099ceb8c71ad854c72e1ba8ca5211aaed5385f`).
- [`sd-031-event-graph`](../sections/system-design/sd-031-event-graph.md) — Event graph (`system-design` lines 541–559; 418 chars; SHA-256 `49681eda41c0c1f2cc4b0d88a2440e9d5b003f878152a68b9014477bfe00d04a`).
- [`sd-070-agent-architecture`](../sections/system-design/sd-070-agent-architecture.md) — Agent architecture (`system-design` lines 1414–1447; 2984 chars; SHA-256 `9ad00b155c9027ecad7f2dfcf4cd6bec1a4980c706da02a0e460204de93162c5`).
- [`sd-071-deterministic-and-model-assisted-work`](../sections/system-design/sd-071-deterministic-and-model-assisted-work.md) — Deterministic and model-assisted work (`system-design` lines 1448–1468; 981 chars; SHA-256 `ecd75d44e48c22af7924724be5944ed16b36aab8ef966340ee63d0039c2a325b`).
- [`sd-072-investigation-state-machine`](../sections/system-design/sd-072-investigation-state-machine.md) — Investigation state machine (`system-design` lines 1469–1503; 786 chars; SHA-256 `d1add2d985e22e0fde2b7d0b415c414e733dc564f41b8daa8b99cad22f4bf5c8`).
- [`sd-073-agent-state`](../sections/system-design/sd-073-agent-state.md) — Agent state (`system-design` lines 1504–1527; 565 chars; SHA-256 `22794761b6f2d3d2f3aa141d31e92634acac0920cbccf092377c9c7f1321a71f`).
- [`sd-074-restricted-tools`](../sections/system-design/sd-074-restricted-tools.md) — Restricted tools (`system-design` lines 1528–1577; 932 chars; SHA-256 `11d5b95dc5b8d5e80de243b8c62c06a972609ad743c20e853fa9b6806aab6d38`).
- [`sd-075-traversal-and-stopping-rules`](../sections/system-design/sd-075-traversal-and-stopping-rules.md) — Traversal and stopping rules (`system-design` lines 1578–1600; 803 chars; SHA-256 `f22e4e3edd1966de41e3fc99ba6f9bd6a262863bf59b664f23a9d32ecdc08a33`).
- [`sd-076-checkpointing-and-idempotency`](../sections/system-design/sd-076-checkpointing-and-idempotency.md) — Checkpointing and idempotency (`system-design` lines 1601–1602; 34 chars; SHA-256 `41c7a77481cc2a75f8349741542f989400ff4d393bc4d1217971e25e49affc62`).
- [`sd-077-idempotency-keys`](../sections/system-design/sd-077-idempotency-keys.md) — Idempotency keys (`system-design` lines 1603–1614; 657 chars; SHA-256 `9876cca021397743f652d487bf7ec4f21993b6afd07c1097b1da05dbe7f981e2`).
- [`sd-078-incremental-update-behavior`](../sections/system-design/sd-078-incremental-update-behavior.md) — Incremental update behavior (`system-design` lines 1615–1623; 451 chars; SHA-256 `de66643ffeb94e82bd913233383ae1c19101afc3ce16997c05dca006c519025d`).
- [`sd-081-statement-extraction`](../sections/system-design/sd-081-statement-extraction.md) — Statement extraction (`system-design` lines 1643–1655; 262 chars; SHA-256 `15f0e285c3b022c8719ceb2a9f40b700c5bd1bbe47cc4bca2ea5d4d1f20fbc19`).
- [`sd-082-event-clustering`](../sections/system-design/sd-082-event-clustering.md) — Event clustering (`system-design` lines 1656–1667; 336 chars; SHA-256 `84f15f0029766efc912e1763d2e6ab1cf1bae57cd5c92046190946312d968381`).
- [`sd-083-timeline-assembly`](../sections/system-design/sd-083-timeline-assembly.md) — Timeline assembly (`system-design` lines 1668–1682; 469 chars; SHA-256 `837c4d4e9fab76a7381bdb0de8512b8092ff78716bbb9fab083c9090e42ecf3b`).


## Work boundaries

- Compare this brief with current code, current owner decisions, deployment/runtime evidence, and source section before changing anything. Report conflict instead of silently resolving it.
- Prioritize existing authorized sources/services; confirm source/version, matter, principal, action and destination before real-data work.
- Keep writes additive/reversible. Attribute run/result to source generation, run, and implementation/schema version. Preserve pre-state, read back, and produce rollback receipt. Withdrawal/invalidation preserves history; never delete.
- Make only minimal isolated boundary tests; fixtures do not replace the live real-data slice or satisfy production gates.
- Keep originals unchanged. Do not grant evidence status, establish truth/admissibility, diagnose a person, or decide owner choices.
- Preserve symmetric treatment, contrary/exculpatory context, uncertainty, and exact citations with validation evidence.
- Keep unverified gates open; report unavailable retrieval routes and service limits.

## Acceptance criteria

Pins results to source and analytical generation/version; bounds retrieval; supports idempotent retries; reports runtime gates; checks current code and decisions.

Deliver changed paths, exact sections used, current evidence/as-of time, live-slice result or precise blocker, readback and rollback receipt, and unresolved decisions. No completion claim may exceed evidence gathered.
