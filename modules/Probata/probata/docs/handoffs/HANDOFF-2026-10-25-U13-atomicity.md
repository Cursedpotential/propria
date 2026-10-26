# U13 Semantica record atomicity — 25 October 2026

Byline: Codex, U13 chat 01a16f31-4f06-7573-974c-2c05556b878c.
Parent integration/release owner: 01a13a49-2627-7e40-809e-7d71d43177b6.

## Delivered increment

Source commit: `a51e2f484168d8bb8eff4727183ad220975d439f`.
Branch: `codex/wb-semantica-extractor-20261024`.
Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-semantica-extractor-20261024`.
Verified creation base: origin/main and remote refs/heads/main both
`57965da2bd6da460b42f011add7a1bd315f9e530`.

Only production change is `server/analysis/semantica_worker.py`.
Each record now buffers entities, facts, events and rejections, publishing them
only after all three extraction stages complete. An exception emits the existing
single ExtractionFailure and discards that record's buffered products. Successful
records retain exact order, keys, values, spans and provenance. Source count still
means attempted input records, not successful records. ExtractionFailure remains
stage="extract"; this repair does not invent a new shared failure schema.

No contracts, pages, other extractors, registries, Activities, graph stores or
provider bindings changed. No PostgreSQL, model, graph, case or evidence calls
were made. Existing repository tests use in-memory and recording connections.

## Verification and exact bytes

Host ovh-files 100.91.190.107, existing container
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`.
Task directory `/home/kasm-user/wb-u13-semantica-20261024`;
final run under `final/modules/Probata/probata`.

- Initial collection failed because the isolated runner lacked PyYAML. That is
  preserved in u13-runner-initial-error.log and is not the product regression.
- After supplying test dependencies, baseline: **10 failed, 1 passed**. All nine
  stage/position cases and the all-failed case exposed leaked products.
- Final Git-archive source: **19 passed** (11 new, 8 existing), Python 3.12.3,
  pytest 9.1.1. Real vendored pattern methods execute before injected failures.
- Entity/relation/event failures are tested at first/middle/last positions.
  Successful-only output equality checks all four families, including rejection
  attribution; replay is identical, restored complete processing equals the
  baseline, and failed-record-only recovery matches its original products.
- Unicode entity span/quote checks and unresolved-time rejection remain passing.
- Ruff 0.17.2 E/F checks, complete new-test lint and both-file format checks pass.
  Full worker lint still reports the same five baseline diagnostics:
  I001, UP017 x3, BLE001. Baseline/final JSON logs retain them; no new diagnostic.
  The broad catch remains intentional for record isolation.
- **838 raw Git blobs match** final VPS bytes: server Python sources, package
  pyproject files, selected tests and the source fixture. Every verified Python
  file is LF-only. Full file SHA-256 and Git blob IDs are in the JSON receipt.
- Source tree tested: `debde6797b6ce79b3d41cdf1c9ff4e62996c76ef`.
  Archive SHA-256:
  `c2f59d62f9e76013c5662c81604915b05bb0103a9b3261045db3d15628426491`.
  Source commit has this same tree. The archive also contains unused backend
  assets; a full archive sweep found a raw-blob mismatch for
  server/tools/visualizers/assets/leaflet-1.9.4.min.css. That asset is not executed
  by these tests. The 838-file claim is explicitly runtime Python/config/fixture
  verification, not a claim that every archived asset matches.

Literal logs and machine-readable coverage:
[u13-atomicity-20261025](u13-atomicity-20261025/).
No browser or live product acceptance is claimed.

Coverage example from actual vendored methods:

| Record | Successful entities/facts/events/rejections | With middle-record event failure |
|---|---|---|
| human | 2 / 1 / 1 / 1 | 2 / 1 / 1 / 1; zero failures |
| failure | 2 / 1 / 1 / 1 | 0 / 0 / 0 / 0; one failure |
| raw-ai-text | 2 / 1 / 0 / 1 | 2 / 1 / 0 / 1; zero failures |

The raw-AI-shaped text is a pure-worker synthetic fixture through the existing
ExtractionRecord shape. It does not certify retained AI source identity, a native
adapter, PostgreSQL normalization, or A06/A31 acceptance. Both synthetic source
types remain source-distinct; no account fusion or corroboration is introduced.

Reproduce from the source archive in an isolated directory:

```sh
uv run --no-project --with pytest --with pydantic --with sqlalchemy \
  --with rich --with requests --with pyyaml python -m pytest -o addopts= \
  tests/test_semantica_worker_atomicity.py tests/test_semantica_phase1_worker.py -v
```

Dependency resolution is captured by the actual runtime logs; the command is a
reproduction recipe, not a fully locked dependency environment.

## Existing Semantica reuse and unresolved donor provenance

Reused actual methods:
`extract_entities_pattern`, `extract_relations_pattern`,
`EventDetector.detect_events`, and their Entity/Relation/Event types.
No donor source was copied, upgraded or modified in this increment. The direct
relation method continues to avoid the fabricated adjacency fallback.
The methods contain five relation families (founded_by, located_in, works_for,
born_in, acquired_by); this is not coverage of the full application vocabulary.

Exact local reuse, SHA-256 of LF Git blobs:

| File under server/vendored/semantica/ | SHA-256 |
|---|---|
| pyproject.toml | e3c2249429607eeb66e872dafe5a77739b5f6554b523b92ac92e3acb1c319dc7 |
| semantica/__init__.py | d3e1ffc1413eadb8fe6e5f837495b84dec1f37f8456e6abb3b5ddcd17c44e1a8 |
| semantica/semantic_extract/methods.py | fb5697403be657fd207a064883481bdc7d98985b597481ded51f22f4d9dd1d8e |
| semantica/semantic_extract/event_detector.py | ef935cb5a803a92868e03b868819ff9bc647a6488d2803ca991f631916ec343e |
| semantica/semantic_extract/ner_extractor.py | 411e6df8b4d3e6befd904f73a977c7b4a4835d0fdbc4630bc72860e819adcd75 |
| semantica/semantic_extract/relation_extractor.py | ba296698a84c8ac244b521ae0f4b9fd1c87907483f886aea1f6200bd4ac09231 |

Immutable local history: monorepo import
51b422233ed8a8928096f6b97eb06a8d9fd6686f imported child
851c4568e085f2140baa7ba250a708061c81e361. Child history records relocation
91637b15f8079a3c14d462e29d8953039b69b227. These are local custody of code
references, not an upstream mapping.

Package metadata declares 0.3.0-alpha and MIT; __init__.py declares 0.2.7 and MIT.
File headers declare MIT. No root LICENSE, NOTICE or UPSTREAM was present in
the tracked vendor inventory. ADR0043 describes historical upstream 0.6.0 at
1ad00075a3ac51d764dfc34135980849657641f9. The
[MIT license at that immutable upstream revision](https://raw.githubusercontent.com/semantica-agi/semantica/1ad00075a3ac51d764dfc34135980849657641f9/LICENSE)
was retrieved and names Hawksight AI (2026). It does not establish that the
current vendored files came from that revision. Exact upstream mapping and
preserved applicable license notice remain unresolved adoption/release gates.
Do not present the ADR revision or either version string as a current source pin.

## Precise requests for parent / U01

Keep shared ownership with U01. Before native adapter work, provide an additive
authoritative source-unit/result profile with:

1. Actor/case, logical collection/revision, source unit identity/type, exact source
   version and native locator; bounded Unicode-codepoint support with original
   speaker/author attribution. Resolve retained text by reference outside PG/history.
2. Source-neutral pure-worker input and provenance binding, separate from
   ExtractionRecord's working.normalized_record literal and mandatory content hash.
   Do not fabricate context.normalized_record_identity for retained AI units or
   require a normalized AI row. Available integrity pins are not intake gates.
3. Independent semantica result generation/config/application revision, per-record
   attempted/completed/failed counts and failure references, family-level supported/
   unsupported/rejected accounting, immutable result writer/opener and retry pins.
4. Preserved facts/relationship endpoint occurrences, candidate support spans,
   rejections and original time phrases with unknown/relative/interval precision.
   U16 alone owns graph mapping/store/view.

Current Message and ExternalPage do not carry these fields. ExternalPage has
people/places/organizations/events and window counts, but no fact/rejection or
per-record failure structure. Current semantica_extractor raises any worker
failure into a whole-window error, drops facts/rejections and device/account
entities, and compresses event intervals into date/year output. Therefore this
worker repair alone cannot expose successful neighbors through that page.
Preserve existing human page behavior until a coordinated additive result
profile is available; do not silently add JSON fields the Go consumer ignores.

Additional findings requiring a separately bounded correction:
- Worker EventCandidate accepts a point OR bounded interval. The shared Go page
  shape loses that precision. This does not satisfy A40.
- Unresolved worker event rejections currently retain event type/matched text,
  but not event.time or full source spans. Original relative phrases can be lost.
  Do not manufacture timestamps or claim original raw time is retained.
- Worker extractor_version hashes two vendor modules, not the adapter. Existing
  retained_extraction._tool_revision hashes the worker/contract/page sources and
  will change for this repair. Other consumers need explicit revision pinning;
  no version/contract change was made here.
- Native source authority, selected registry/profile, event/fact support,
  generation invalidation and authentic Go/Temporal/reader/graph integration
  remain gates. A05/A06/A20/A27/A31/A32/A38 are not completed by these fixtures.

## Publication and ownership

Implemented and committed; model-free VPS unit proof passed.
Parent integration, deployment, live acceptance and owner acceptance remain open.
No push, merge, deployment, service mutation or worktree cleanup occurred.
Other extractors and U16 files are unchanged; runtime parity beyond the focused
worker suite has not been claimed.

Docstore related-update reads returned HTTP 403 on 24 and 25 October.
The governed capture attempt and outcome are recorded separately in this receipt
directory. Local files/commits are not a claim of Docstore storage or indexing.
