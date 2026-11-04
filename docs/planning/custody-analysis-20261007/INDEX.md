# Custody-analysis packet index

Prepared 2026-10-07 from two owner-supplied documents. This is a preservation/dispatch map, not implementation, transfer, evidence approval, Docstore-write, or deployment authority.

## Start here

1. [SHARED-CONTRACT.md](SHARED-CONTRACT.md) — current steering and boundaries.
2. [Source manifest](sources/source-manifest.json) — original paths and hashes.
3. [Section manifest](sections/manifest.json) — exhaustive line/byte/hash coverage.
4. Assign only the relevant lane packet; links point to exact source sections.

## Packets

- [`Foundation and authorization`](packets/foundation-authorization.md) — 33 exact sections; dependencies: none.
- [`Imports and corrections`](packets/imports-corrections.md) — 14 exact sections; dependencies: foundation-authorization.
- [`Temporal and agent retrieval`](packets/temporal-agent-retrieval.md) — 18 exact sections; dependencies: foundation-authorization, imports-corrections.
- [`Communication and geospatial analysis`](packets/communication-geo.md) — 20 exact sections; dependencies: foundation-authorization, imports-corrections, temporal-agent-retrieval.
- [`Behavioral and legal analysis`](packets/behavioral-legal.md) — 30 exact sections; dependencies: foundation-authorization, imports-corrections, temporal-agent-retrieval.
- [`Review, handoff, and interface`](packets/review-handoff-ui.md) — 11 exact sections; dependencies: foundation-authorization, imports-corrections, temporal-agent-retrieval, communication-geo, behavioral-legal.
- [`Deployment and acceptance`](packets/deployment-acceptance.md) — 37 exact sections; dependencies: foundation-authorization, imports-corrections, temporal-agent-retrieval, communication-geo, behavioral-legal, review-handoff-ui.


## Preservation and coverage

Originals were copied byte-for-byte under `sources/`; originals were not modified. Sections are contiguous, non-overlapping byte ranges. Generation verified hashes and exact concatenation against source originals. No section exceeds 12,000 characters; per-section sizes and hashes are recorded.

## Recommended minimal packet for `analysis_lane_map`

Send this index, [SHARED-CONTRACT.md](SHARED-CONTRACT.md), [Foundation and authorization](packets/foundation-authorization.md), and bounded retrieval set in SHARED-CONTRACT (current Docstore decisions, CCC/Smart Explore code map, Super Index/catalog source-version locators, selected memsearch history, Search-plugin recall). Request fit-gap/lane map, open choices/live gates, and next packet assignments; do not infer authorization or implementation proof from supplied design.

## Reassembly

Every original line belongs to one exact heading-bounded section; each section is assigned to one lane. Concatenate in `byte_start` order to reproduce each source hash.
