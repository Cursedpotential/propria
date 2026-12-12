# TASK-310 schema preparation and seed provenance

2026-12-12 · [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310) · [Approved reconciliation plan](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-320)

The schema, seed, and forward rollout are ready for review. The existing Linode devbox dry-run passed, and SurrealKit validated all 15 manifests in order. This preparation used live read-only catalog queries and local rollout planning. Schema application, seed execution, live readback, and final JSON Schema and TypeScript generation remain separate acceptance gates. The parent owns the SDK and connection publication and reports `beeb86cf0` pushed and its API release active after the context allowlist correction `51e3dee2e`.

## Verified live predecessor

Root-authenticated read-only queries against the existing SurrealDB 4.0.1 service confirmed 126 tables in `analysis/main`. At the inspection point, `analysis_candidate` was absent. `behavior_observation` had zero rows and still used `firsthand | reported | inferred | unknown`, so aligning the enum requires no data conversion. `time_bound.precision` already accepted `season` and `relative`. `review_decision` contained one row with `decided_by = 'matt'` and retained its audit lock. Both draft tables were empty. `draft_revision` had only `ref_rev_monotonic`, while `draft_revision_disposition` retained its distinct immutable audit event. The recovered edit that removed the latter was restored to the exact tracked file.

The live `__rollout` entry `20261212192018__add_sms_thread_decision` was completed at `2026-12-12T19:22:02.392252335Z`. Its source was `f0a85af055f09f0a13f83d936cb8a8f9a3b9b9e5dd7d2c09003beeaaaff35fab` and its target was `adb59da08157b62033f5c8503ec059ed4232c44ad55ff2a8804a5b44f8595cba`. That exact target is T2's source. The planning input preserved the Katrina historical CRLF schema bytes at SHA-256 `bb5f4d9eefccc7e07f0d04aba7d908240d865db92cca7db760d3ac1b3b7c0cf5` and the TASK-21 lookup schema at `d0c6861c1ab786a52577a760a02367f7c428bbe3e24685c2372f724f4ac7a108`. No TASK-21 or December 8 rollout files were edited. [TASK-21 predecessor manifest](../../../modules/Probata/probata/sql/surreal/analysis-main/database/rollouts/20261212192018__add_sms_thread_decision.toml)

## Prepared schema

- The new SCHEMAFULL `analysis_candidate` uses all **31** exact `IntermediateRecord` discriminators from the existing Pydantic union. The source-level cross-check found exact set equality. Its top-level `source_role` is optional with the six existing values `user`, `assistant`, `system`, `tool`, `human`, and `unknown`. `source_kind` stores the caller's source kind as a string, including `ai_conversation` and `human_messaging` from the existing contracts. The retained human messaging and AI chat anchor shapes follow the current Analysis tables and active source span projection. This preserves the ability to hold candidates with incomplete source validation for review.
- `behavior_observation.knowledge_basis` aligns with the five current model values. The Python `RecordEffectiveInterval` accepts the existing database's `season` and `relative` values, so the database time type needs no change.
- `review_decision.decided_by` remains read-only and requires a nonblank actor. The Platform `server/decider.py` authorizes and identifies the caller. The database validates the stored value and retains its unique request key and locked journal.

[Candidate schema](../../../modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/analysis_candidate.surql) · [Typed union](../../../modules/Probata/probata/server/contracts/intermediate.py) · [SourceVersion contract](../../../modules/Consignatio/Intake/backend/src/casebible_index/context/models.py#L40) · [Extraction contract](../../../modules/Probata/probata/server/contracts/intermediate_extraction.py#L56) · [Analysis storage mapping](../../../modules/Probata/probata/docs/contracts/analysis-storage-mapping.md)

## Seed source and canonical Reference pins

Both live `analysis/main.behavior_definition` and legacy `reference/case.behavior_definition` contained zero rows. Each scope had 43 existing Reference history rows for other record families and zero behavior-definition history rows. The original seed creates 18 definition records at `ref_rev = 1`, all in draft status. It has no dependency on Work, Draft, or ItemRevision records. The current `reference_revision` journal stores earlier states of Reference rows, and the behavior-definition event only enforces monotonic revisions on update. An initial current row needs no earlier-state journal row.

The exact November 23 source is Git blob `e8aa696ccb1f68d76bd1f61db8f91a2032cc7b66`, **32,610 LF bytes**, SHA-256 `d2f4798c1503ca68750122b98f6cb84e8bf41df25b59bac00f8c4b8b7ad9a094`. Each of its 18 predicate local IDs, pack versions, display labels, and descriptions matched its exact source-pack Git blob:

| Pack and Git commit | Git blob | SHA-256 | Definitions |
| --- | --- | --- | --- |
| `ai_chat 0.3.0` · `543796da2fbf107db0f9807de183984bd7748e5f` | `220f0be9bd4a68b38414f69839363327e8051c28` | `726e148caeee375ab851be62b104b0ede9607c28b844cfda8d2f7117930aa570` | 6 broader hypotheses and 6 descriptive categories |
| `ai_chat 0.4.0` · `ebfb36df0cfa20e36fee4e91513bcca6e9224083` | `e5960d714ecc61e731cdc808da34f7e40067df2a` | `bfb6cb331a6fb81dad2f131b0ab175a351cffe4dbad5cf70d60b68b683193876` | 6 descriptive categories |

The 0.3.0 broader hypotheses are `ep_love_bombing`, `ep_deceit`, `ep_darvo_like`, `ep_reality_destabilization`, `ep_commitment_withdrawal_cycle`, and `ep_triangulation`. The 0.3.0 descriptive categories are `ep_parental_blocking`, `ep_conflict`, `ep_communication_restriction`, `ep_cooperation`, `ep_repair`, and `ep_threat`. The 0.4.0 descriptive categories are `ep_affection`, `ep_refusal`, `ep_demand_condition`, `ep_denial_changed_account`, `ep_promise`, and `ep_logistics`.

| Situation | Source or tool | Reason for the implementation |
| --- | --- | --- |
| The original seed selects `reference/case`, while the active one-database specification places Reference in `analysis/main`. Both stores are empty for these definitions. | Accepted December 2 ADR, PRP-003, Analysis storage mapping, and live catalog and count queries. | Seed the canonical Reference records in `analysis/main` and preserve the original Git provenance. This implements the existing consolidation and avoids unresolved legacy-store pointers. |
| The live Analysis table requires `reference_revision`, and the recovered seed hand-built a legacy record ID string. | Live read-only evaluation returned `behavior_definition:['ep_love_bombing', '0.3.0']` from `type::string($definition)`. | Use the native string serialization of each actual canonical definition ID and pin its initial revision 1 within the same transaction. The current row and its exact source-pack revision are the authorities for this initial pin. |
| The existing seed source is idempotent and the pinned SurrealKit only discovers `database/seed/`. | SurrealKit rc.3 seed implementation and byte comparison against the exact original content. | Use the singular seed directory, preserve the original conditional creations and exact record payloads, and add only the canonical location and mandatory pins. |

The prepared seed SHA-256 is `a0c5648e5a0c3aa381bcdf85690a55264d9b6b8a0c6a0bf0d0928ca1285ef1f4`. Its normalized transaction body matches the exact November 23 Git source byte-for-byte after removing the 18 additional mandatory pins. Execution and readback must establish that each native `item_id` resolves in `analysis/main` with `ref_rev = 1`, the exact pack version and Git source revision, and its original draft classification. [Original source seed](../../planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/2026-11-23-04-reference-existing-episode-definitions.surql) · [Canonical seed](../../../modules/Probata/probata/sql/surreal/analysis-main/database/seed/01_behavior_definitions.surql) · [One-database decision](../../decisions/2026-12-02-one-analysis-database.md) · [Pinned seed tooling](https://github.com/surrealdb/surrealkit/blob/v1.0.0-rc.3/crates/surrealkit/src/seed.rs#L69-L75)

## Exact rollout artifacts and checks

Independent review rejected the unapplied first proposal `20261212211930__task310_analysis_contract_parity`. Its proposed `source_kind` enum would have rejected retained caller values such as `ai_conversation` and `human_messaging`. The corrected source diff changes only that field to `TYPE string` so it preserves the value the caller provides. The rejected manifest SHA-256 was `393156e25b2ae21ad4cd583a07e2e22f1bff7e3bd3adcfd36a137e818332537e` and its target schema hash was `4e00d9cdc8f7c0dbfb00be59c9220be434b565ff61f4b13e2ab7a0b2abfb9c58`. Its files are preserved outside Git's tracked paths under the workspace's private `.git/task310-rejected-plan-20261212211930/` and the original devbox planning directory. The working tree contains only the corrected pending TASK-310 manifest.

Existing devbox container `propria-devbox-devbox-1` used the pinned `1.0.0-rc.3` binary at `/home/kasm-user/work/task310-t2/bin/surrealkit`. The corrected planning directory `/home/kasm-user/work/task310-t2/schema-plan-source-kind-20261212` contains the exact project inputs and the frozen source snapshots of the completed TASK-21 predecessor. A live read-only catalog recheck immediately before planning confirmed that predecessor remained current and `analysis_candidate` was still absent. The original Antigravity task files were preserved.

```sh
cd /home/kasm-user/work/task310-t2/schema-plan-source-kind-20261212
kit=/home/kasm-user/work/task310-t2/bin/surrealkit
"$kit" rollout plan --dry-run --allow-modified --name task310_analysis_contract_parity
"$kit" rollout plan --allow-modified --name task310_analysis_contract_parity
"$kit" rollout lint
```

The dry-run reported `files: +1 ~2 -0` and `entities: +73 ~2 -0`, without warnings. The second command generated the local forward manifest and snapshots. The pinned implementation performs this planning from files and no database connection. Lint returned `15 rollout(s) are valid, in order`, ending in the completed TASK-21 lookup followed by TASK-310. The generated start phase applies three files. Its completion phase has no destructive steps. The generated rollback describes removal of the added candidate schema and restoration of the two prior field definitions. Once real candidate data is written, removing that table requires separate review.

| Exact identity | SHA-256 |
| --- | --- |
| `20261212213648__task310_analysis_contract_parity.toml` | `d798fee622e10b6b31703ee729ad8ef66d72a0d3eb0880f5dbd9285f7a68dbe2` |
| Source schema state | `adb59da08157b62033f5c8503ec059ed4232c44ad55ff2a8804a5b44f8595cba` |
| Target schema state | `9c228539e7248cfef686b835ef0881ba41d83431f2085be06e2c9b5d7dbedfea` |
| Frozen `analysis_candidate.surql` | `108d950308611556e438b686d90e320e51cc0375515fb11e25e32c341be9a5e8` |
| Frozen `behavior_observation.surql` | `a6f0590c774f00ad9a51bec4bebbea2c36a5969f53627c6284eb1da7feb1a838` |
| Frozen `review_decision.surql` | `f961e2174ce7e5531af60d61be473e05bee9a9d8bd9bb6d342ea5d85d80c1d77` |
| Frozen source `catalog_snapshot.json` | `e061f3aad5ed97ffdbc51ba549c9ac7daeb4d15d2de266636feb07ef1d515459` |
| Frozen source `schema_snapshot.json` | `119ee7a6a22cf19d0526ccae079b51d0a9bef5ddfed1803e7220d085841ec3f3` |
| Target `catalog_snapshot.json` | `ccddb9c1995ae0a474479ea8e48e4c8329a95213c7a5c8e7160a3bb6d32f4f26` |
| Target `schema_snapshot.json` | `6bf003feb9e4e033fed10862c80565198a1c8c42b43ade1c04316c1f3df1bbee` |

All three frozen DDL files matched the manifest and the corresponding working source exactly. Commit the generated manifest, frozen directory, and target snapshots together with the approved source edits. [Corrected manifest](../../../modules/Probata/probata/sql/surreal/analysis-main/database/rollouts/20261212213648__task310_analysis_contract_parity.toml) · [Pinned offline planning implementation](https://github.com/surrealdb/surrealkit/blob/v1.0.0-rc.3/crates/surrealkit/src/rollout.rs#L1068-L1188)

The approved existing-deployment path keeps root authentication in memory. The live container's observed host binding is `100.124.0.81:8471`. After verifying that binding, read the running `propria-surreal-analysis` container's `SURREAL_USER` and `SURREAL_PASS` in an in-memory host process and pass them via stdin to the existing devbox runner. The runner sets `SURREALDB_USER` and `SURREALDB_PASSWORD` in its process environment, with `SURREALDB_HOST=ws://100.124.0.81:8471`, `SURREALDB_NAMESPACE=analysis`, `SURREALDB_NAME=main`, and `SURREALDB_AUTH_LEVEL=root`. The pinned CLI runs from the existing planning directory. This procedure keeps credential values out of command arguments, scratch files, and output.

Apply and seed only after the parent has reviewed the exact files and checked the live predecessor again. Verify both managed rollout state and live definitions, and read back all 18 exact canonical definition pins. Generate the JSON Schema and TypeScript from the resulting live `analysis/main` schema using the pinned CLI. The ticket's older throwaway-instance criterion conflicts with the governing live-only and one-stack rules. This preparation used the existing devbox and existing deployed database.
