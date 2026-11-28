# U01 logical collection authority: source map and missing interface

Byline: Codex / U01, 2026-10-24. Mapping only; no implementation, deployment, database change or live authorization claim.

## Finding and scope

No authoritative actor + registered logical collection/revision -> exact authorized retained-result membership resolver was found in the inspected source. This is a bounded source finding, not proof that no registry exists elsewhere or in deployment. Existing ordinary-source placement records provide stable unit identity and revisioned membership, but neither those records nor retained-result readers supply logical collection authorization.

Parent coordinator `01a13a49-2627-7e40-809e-7d71d43177b6` requested this map before implementation. Current U01 source checkpoint is `e870c3c37ca84203fd69fd03313a277d0d8b345b`; inspected main checkpoint is `57965da2bd6da460b42f011add7a1bd315f9e530`; U16 checkpoint is `bf80cbf71f16c3a9e98aea1934306fcf2289affb`. The accompanying JSON records exact file hashes and checkout provenance.

Owner authority: current `docs/planning/workbench-rebuild-20261018/dispatch/OWNER-CORRECTIONS-20261024.md`, `EARLY-GRAPH-RELEASE-20261024.md`, U02/U15/U16 briefs and `TIMELINE-POPULATION-AND-CONFLICTS.md`. Exact owner relay in parent conversation at 2026-10-24T16:12:51.571Z preserves durable collection/unit identity independent of folders, persons, conversations or completion. Relay at 16:33:33.420Z confirms the approved midpoint selected-collection review design (issue 12 comment 6386620093). These decisions do not themselves name a concrete registry schema or resolver implementation.

## Existing identities and interfaces

Paths below are relative to the Propria repository root. Line numbers describe the pinned source, not future revisions.

| Surface | Existing contract | What it does not establish |
| --- | --- | --- |
| `modules/Probata/probata/modules/engine/placement/contracts.go:30-100` | `Member` pins member ID, native path, digest, bytes and provider version. `Unit` separates UnitID, ContentVersion, MemberRevision, Revision, boundary and final location. `UnitEdit` and `PlanRequest` carry expected revisions. | No human actor, logical collection ID/revision or collection-to-unit relation. Do not reinterpret a placement unit as an authorized logical collection. |
| `modules/Probata/probata/modules/engine/runtimeapi/source_placement.go:19-120` | Service-token authorization and acquisition-provenance verification; new membership pins checked during edits. | Service authorization does not define actor-specific collection membership. |
| `modules/Probata/probata/modules/engine/postgres/source_placement.go:25-97` | Restricted `source_placement_api` functions over `raw_duck.source_placement_*`; `RegisterUnit` at line 141. | No inspected DDL source establishes a logical collection registry. No raw-database extension is authorized by this map. |
| `modules/Probata/probata/modules/workbench/api/app/repo/intake_discovery.py:113-183,261-300` | Historical `raw_duck.atomic_units` and `atomic_unit_members`, joined to recorded B2 keys, provide occurrence discovery. | Source explicitly returns `historical_catalog` and `source_links_verified=False`; these are not current authorized membership snapshots. |
| `modules/Probata/probata/server/analysis/ai_context.py:986-1005` | Physical Weaviate collection routing. | Physical storage collection is not the owner's durable logical collection. |

The existing Case Vault/G01-G07 catalog is the nearest authority to investigate for an extension, with placement's independent identity/revision fields as the nearest code sibling. Current sole writer for that catalog has not been freshly established. U02 owns queued Sources/collection/placement UI adapters; that does not establish registry ownership. Two old placement worktree bookmarks referenced in the brief were absent; they were not recreated.

## Retained-result producer and graph consumer

`server/analysis/retained_extraction_contracts.py:9-35` declares `RetainedSourceRef(closure, master_id, generation, manifest_sha256, manifest_bytes)` and `RetainedPageRequest(request_id, source, extractor, unit_ids, operating_mode)`. These are optional post-storage extraction references. They carry no actor, collection revision or membership authorization.

`server/analysis/retained_extraction.py:37` bounds source opening beneath AI_MASTER_ROOT and requires exact manifest identity and a bounded selected-unit set. `run_retained_page` at line 184 checks selected units against the exact master generation and binds the original request, bridge version and tool revision. Its stored envelope contains `page`, `support`, `outcomes` and request/tool metadata. `_read_result` at line 95 is a reader primitive, not a collection resolver.

`modules/engine/extraction/flow/conversation.go:326` declares `RetainedPageResult`, including source pins, operation/extractor versions, tool revision, result/receipt refs, digest, bytes and coverage. `retained_workflow.go:93` validates scheduled-operation/source/tool agreement and reference/digest/size constraints, including a 32 MiB limit. It neither opens the result nor authorizes logical collection membership. It has no separately registered result-version token.

U16 `server/analysis/retained_graph.py` at its pinned checkpoint declares:

```text
ResultPin(scope, collection_id, result_ref, result_version, result_sha256, generation)
LaneMapping(lane, database, extractor, extractor_version, mapping_revision)
prepare(pin, raw: bytes, mapping: LaneMapping | None)
RetainedGraph(wrapper, mapping).project(plan) / verify(plan)
RetainedGraph.page(pin, projection_id, after='', limit=25, family=None)
RetainedGraph.inspect(pin, projection_id, candidate_id)
```

`prepare` checks SHA-256, a 4 MiB maximum, up to 1000 candidates and the six U12 arrays: people, places, organizations, events, statements and relationships. It expects top-level extractor/version fields. Caller supplies already-authorized exact bytes, source/generation support and verified mapping. ResultPin lacks a separate collection_revision field; collection_id is not proof of a revision or membership. U16's current adapter version is retained-graph/v2. Its author confirms v1 persistence proof does not establish v2 live acceptance; the requested v2 cold-read verification remains pending in the readback reviewed for this map.

## Two confirmed source compatibility gaps

1. **Portable retained-result I/O currently receives an incompatible identity profile.** `retained_extraction.py:198-199` passes only request_id/extractor to `ai_content` helpers. `ai_content.py:38,65,124,174` requires request_id, source_version_id, operating_mode, matter_id and court_case_id, validates UUIDs and explicit LIVE, and invokes that validation from both `_read` and `_save`. This is directly verified source behavior, not a runtime test performed for this mapping. Last-touch commits inspected were `28e670dd2ccdda4e5f1957696b80f7dc720f5e38` for retained_extraction and `67b082cbd95cab416e1be46df7875cd83fff5d09` for ai_content. Reconcile a portable result I/O profile; do not fabricate case/source identifiers or introduce an admission gate to satisfy the old helper.
2. **Result profiles and limits differ.** U01's retained page/support/outcomes envelope and 32 MiB receipt limit are not U16's top-level six-array U12 profile and 4 MiB consumer limit. A typed, versioned profile adapter or compatible producer contract must preserve source support and incomplete/unsupported coverage. Blindly passing bytes, silently flattening support, or truncating to a smaller limit is not a valid connection.

`server/analysis/semantica_wiring.py:97` reads an older configured Neo4j database, defaulting to evidence. That default is not deployment-verified extractor/version-to-lane authority. No production LaneMapping was verified during this task. The existing logical lane names do not themselves promote context to evidence.

## Required missing interface: proposed composition, not an implementation

Resolve inside the server Activity boundary from the authenticated actor, registered logical collection ID and exact requested revision. The authoritative resolver must return an immutable authorization/membership snapshot binding:

- Actor scope, collection identity/revision and selected unit/member identities with source versions.
- Registered retained result ref, version, profile, SHA-256, exact expected length and consumer byte ceiling. Result IDs and versions must come from authority, not invented fixture positions or caller strings.
- Extraction request identity, extractor/tool/config revisions, original source/master generation and source-support references.
- Verified deployment mapping revision, lane/database and extractor/version, with connection configuration supplied by its existing deployment owner.

The Activity then opens and verifies the exact bytes, applies the explicit profile adapter, and invokes U16 preparation/projection. Workflow history and PostgreSQL metadata carry bounded references/receipts, not raw result bodies. Failure of optional analysis authorization does not prevent context ingestion or search. Logical collection identity filters the existing storage design; it does not create one physical Weaviate collection per logical collection.

The current missing decision is concrete: identify the approved registry/schema and its active sole writer, or assign a bounded extension to that owner before U01 wires this resolver. This map does not propose a second catalog, infer membership from folders or persons, or assign schema ownership to U02 by implication.

## Ownership and verification limits

U01 owns shared workflow/Activity composition; U16 owns the graph adapter; U15 owns timeline/conflict semantics; U10 owns selection/review persistence and list/reopen; U02's Sources adapters remain queued. Parent owns release integration and deployment mapping. Existing catalog ownership remains to be reconciled. U10 files, shared dispatch files and production source were untouched.

Verification for this task consists of bounded source review, two independent read-only maps, current checkout readback, exact owner-message review and file hashes. No new tests, builds, graph writes, corpus writes, deployment, paid inference or production authorization probe were run. Previous document bridge tests remain a separate receipt and are not proof of this missing collection interface.

Preflight limitations: governed Docstore related-update retrieval returned HTTP 403; no database bypass was attempted. Bounded Claude-history DuckDB lookup exhausted its 128 MiB limit; that limit was not raised. Exact parent owner messages were reviewed separately. Memory registry searches found no matching authority; other recall results did not establish one. This local handoff is not claimed to have been registered, indexed or accepted by Docstore.

Evidence: [source pins](u01-collection-authority-20261024/source-pins.json).
