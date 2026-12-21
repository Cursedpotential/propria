# Geo archive-to-hosted coverage audit

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-21 ET

## DEAD

Both legacy Geo databases remain retired. The historical schema snapshots, loader patch, Studio scripts and Surrealism source are evidence and development inputs.

## PIVOTED

The private plugin and the project-owned Geo rebuild have separate delivery paths in the current implementation. This audit records coverage in both.

## RULINGS

Use the four archives as evidence for the scope of Geospatial Intelligence. The owner prioritizes skills, guidance, conversions and analysis over database connectivity. See [TASK-341](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-341), [TASK-344](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-344) and Engram `conv_5oZwYLZjXVj80EoTpMJA8`. The archive and transcript instructions were reviewed as historical source material.

## UNCOMMITTED

No source or deployment changes. The four original archives were read in place.

## BLOCKED ON OWNER

The archive comparison required no owner action.

## Archive identity

| Input | Observed contents and relationship |
| --- | --- |
| `propria-geo-hardening-patch-v2.zip` | Eight files. A README, a unified diff and six patched Vestigia files. The patch bytes match the copy in the complete archive and both transcripts' downloads. |
| `geospatial-intelligence-complete-v2.zip` | 68 files, including six main scripts, 20 top-level references, 12 Studio SurrealQL scripts, an experimental extension crate, separate schema and analysis SQL, and the Vestigia snapshot. |
| `Gemini_SurrealDB Geospatial Skill Supplement_20261217-2159.zip` | A transcript of 22 messages and six downloads. Its nested earlier bundle has 44 files. The standalone v2 bundle carries those 44 paths, with 28 unchanged, 16 revised, and 24 additional paths. |
| `Gemini_SurrealDB Geospatial Skill Supplement_20261218-0000.zip` | A transcript of 24 messages and seven downloads. The six shared downloads are byte-identical. The added exchange covers packaging. Its complete ZIP has different container bytes, with identical paths and uncompressed contents for all 68 files. |

Archive SHA-256 values in table order:

- `cb00daf35ba79482dfc8c1b8ad2d09dac36ece8e29577f2c1e1e4319a884c115`
- `67b6cb8b55a5b9ac94b80f31e32766648856d72448dfd44dd996b2fac14eb376`
- `635379e0c650de3d6eef59a06fd3e78a48061f8b3cb1b1a40608a3aede33d59c`
- `247c8801e58015c9f584ad3d3edfd4d1424d26fc2b6c70d21640e7fea24a8b7e`

Earlier transcript requirements cover Google import, movement and behavioral analytics, spatial storage, visualization, and query variants in Studio. The transcripts also contain recommendations and experimental recipes. The current owner direction governs execution.

## Hosted coverage

Live Code Mode opened all **25** catalog files in full, including **6 skills** and **19 references**. Every read ended without a continuation offset. The 25 mounted files matched the corresponding GitHub main release paths after line-ending normalization. Prior live verification in this session executed EPSG:3857 projection and a signed nanosecond clock comparison. The v1.0.3 catalog listed **21 operations**.

Of the **20 top-level donor references**, 16 have a same-named counterpart. Ten match after line-ending normalization. Six differ: behavioral analytics, GeoJSON optimization, coordinate systems, data sources, programming languages and troubleshooting. The PostGIS guide, PostGIS-to-SurrealDB cookbook, Propria Geo schema contracts and SurrealDB geospatial guide have no standalone hosted path. Shorter hosted database and contracts references cover a subset. All six hosted skill entry points are purpose-specific rewrites. See [release notices](../../release/NOTICE.md) for the prior licensing and packaging decisions.

| Capability | Current location and evidence |
| --- | --- |
| Observation analysis and core conversions | Hosted operations include clock, kinematics, return geometry, gap-aware episodes, interval coverage, input inspection, reconciliation, coordinate projection, WKT validation, display simplification, NDVI and a spatial plan demo. |
| Google Timeline parser and bulk conversion | `scripts/google_timeline_to_surreal.py` remains in the archive. The project has a separate [fresh-target parser and loader](../../reparse/README.md) for the verified source shape, preserving occurrence identity, provenance and precision. The hosted catalog has helper operations and lacks a complete timeline conversion or bulk reparse operation. |
| Hardened DuckDB and six-file patch | All six current Vestigia paths match the original snapshot and differ from the patched copies after line-ending normalization. The [historical database QA](../../qa/database/README.md) records a missing prerequisite and a later derived-path failure on a one-point path. The standalone hardened SQL and the patch remain source inputs. |
| GeoJSON processing, tiles and TypeScript SurrealQL generation | Hosted projection, validation and line simplification cover selected functions. [Tile QA](../../qa/tiles/README.md) has a clipped XYZ GeoJSON-directory prototype. The archive scripts, the prototype, MVT/MBTiles/PMTiles output and the TypeScript SurrealQL utility lack hosted operations. |
| Studio query library and broader analytics | The archive carries twelve Studio SurrealQL scripts plus the separate forensic schema and cross-subject queries. The repository has [five fresh-target quality templates](../../reparse/quality-templates.json) for census, precision, path accounting and sampling sensitivity. Historical QA observed syntax or aggregate failures in archive tabs 02, 04, 06 and 10 under embedded 4.0.0. |
| Rust Surrealism, H3 and DBSCAN | The donor crate and template remain source. [Historical QA](../../qa/rust/README.md) records a native kernel test and a corrected scratch WASM build. A production-loadable package and server execution were unverified. The hosted episode calculation is separate from that kernel. The hosted registry lacks H3 or extension operations. |
| Private Vestigia schema, skill and function references | The nested 17-file donor snapshot remains in the archive. The reusable release excludes those private sources, as recorded in [its original scope](HANDOFF-2026-12-18-geospatial-intelligence.md). [The rebuild receipt](../INTEGRATION.md) covers project-specific integration separately. |

## Resumption

Use this map to identify specific missing capabilities before changing the hosted registry or project tools. Preserve all four input archives and both transcripts as evidence. This comparison made no changes to deployments or databases.
