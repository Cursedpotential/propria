# TASK310 T2 schema and seed review

Date: 2026-12-12  
Scope: independent static review of the proposed TASK310 analysis schema rollout and behavior-definition seed before apply. No database writes, code edits, tests, builds, or live DB reads were performed for this review.

## Decision and audit trail

**Initial review blocked** the first draft (`20261212211930__task310_analysis_contract_parity`): its `source_kind` enum rejected current T3 caller values `ai_conversation` and `human_messaging`.

**Final static review passes** for the corrected pending rollout `20261212213648__task310_analysis_contract_parity`, with `source_kind TYPE string`. This stores the actual current source-kind values without aliases or mapping. The source incompatibility is resolved. The reviewed proposal is an expansion-only rollout; no forward removals are declared. The 18-row seed remains unchanged and its identity/provenance checks below still hold.

This is a static schema and seed review, not an apply or live seed approval. Existing target rows must be read back before seed execution to detect any existing IDs that the guarded inserts would skip. Preserve the existing application identity/allowlist path described below; DDL alone does not authorize actors.

## Source-kind incompatibility

- Proposed field: `modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/analysis_candidate.surql`, `source_kind` enum currently permits only `ai_chat`, `sms`, `messenger`, `email`, `document`, `call`, `other`.
- Current typed extraction contract: `modules/Probata/probata/server/contracts/intermediate_extraction.py` defines `source_kind` as `ai_conversation | human_messaging | document | image | geodata | unknown`.
- Current T3 caller: `server/analysis/intermediate/service.py` checks the retained generation value is `ai_conversation`; `server/temporal/package_analysis_publish.py` also validates retained source `source_kind == "ai_conversation"`. `server/analysis/intermediate/loaded.py` passes the source value through into `LoadedSelection` rather than translating it.
- Consequence: the current AI conversation source value cannot be written to the new enum. The `human_messaging` value is also absent. Because this field sits on the shared candidate table intended for both AI Chat and Human Messaging, this is a concrete contract mismatch, not a speculative future source.

The rollout should remain held until the field stores the current caller's exact contract value, or an explicitly authorized adapter and corresponding contract define a lossless mapping. Do not infer that the draft's `ai_chat`/`sms`/`messenger` values are equivalent to `ai_conversation`/`human_messaging`.

## Other schema findings

- Manifest `20261212211930__task310_analysis_contract_parity` is expansion-only in its forward phase: it applies the three frozen files and declares no forward removals. Its rollback removes the proposed `analysis_candidate` entities and restores the two changed definitions.
- The new `candidate_type` enum contains all 31 current `IntermediateRecord` discriminator values. `source_role` is present and matches the current role vocabulary (`user`, `assistant`, `system`, `tool`, `human`, `unknown`, or none).
- `behavior_observation.knowledge_basis` values match the current Pydantic `BehaviorObservation` contract. `time_bound.precision` retains its existing declared values, including `season`, `range`, and `relative`.
- Anchor arrays and coordinate fields permit empty or absent values. The schema itself does not guarantee a source span; preserve source-span validation in the writer/application boundary.
- `review_decision.decided_by` is loosened from the prior literal `matt` to a non-empty string. Existing API identity/allowlist enforcement must remain authoritative, including the approved configured agent-principal path. DDL alone no longer constrains the actor.

## Seed review

Reviewed `modules/Probata/probata/sql/surreal/analysis-main/database/seed/01_behavior_definitions.surql` against the canonical original seed at `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/2026-11-23-04-reference-existing-episode-definitions.surql` and the one-database ruling `docs/decisions/2026-12-02-one-analysis-database.md`.

- All 18 definitions use native IDs `behavior_definition:[local_id, version]`, `ref_rev: 1`, and same-database pins to `analysis/main` using the row's own canonical record ID and `revision_id: "1"`.
- The source pack references are pinned to the corresponding existing Git commits: `ai_chat` v0.3.0 at `543796da2fbf107db0f9807de183984bd7748e5f` and v0.4.0 at `ebfb36df0cfa20e36fee4e91513bcca6e9224083`. The 12 v0.3.0 and six v0.4.0 row identities match the respective pack contents inspected at those refs.
- Compared with the original seed, definition content is unchanged; the database namespace changes from `case` to `main` and the self-canonical revision pins are added. No definition value was rewritten in this comparison.
- Seed insertion is guarded by absence of the native record ID; it does not overwrite existing definitions or fabricate prior revision journal entries. Before any seed execution, existing target records still need exact live readback to confirm the guarded inserts will not silently skip conflicting content. I did not query live rows.
- The reviewed seed file SHA256 is `a0c5648e5a0c3aa381bcdf85690a55264d9b6b8a0c6a0bf0d0928ca1285ef1f4`.

## Rollout evidence and limits

- Corrected manifest SHA256 is `d798fee622e10b6b31703ee729ad8ef66d72a0d3eb0880f5dbd9285f7a68dbe2`. It declares source hash `adb59da08157b62033f5c8503ec059ed4232c44ad55ff2a8804a5b44f8595cba`, matching the predecessor TASK-21 rollout target, and target hash `9c228539e7248cfef686b835ef0881ba41d83431f2085be06e2c9b5d7dbedfea`.
- Rechecked all three current frozen files against the corrected manifest: `analysis_candidate.surql` `108d950308611556e438b686d90e320e51cc0375515fb11e25e32c341be9a5e8`; `behavior_observation.surql` `a6f0590c774f00ad9a51bec4bebbea2c36a5969f53627c6284eb1da7feb1a838`; `review_decision.surql` `f961e2174ce7e5531af60d61be473e05bee9a9d8bd9bb6d342ea5d85d80c1d77`. The corrected candidate DDL now declares `source_kind TYPE string`.
- The seed file remains unchanged at SHA256 `a0c5648e5a0c3aa381bcdf85690a55264d9b6b8a0c6a0bf0d0928ca1285ef1f4`.
- Existing agent evidence from `recover_t2` reports rc.3 dry-run counts of files +1/~2/−0 and entities +73/~2/−0, a 15-rollout-chain lint pass, and live read-only confirmation that TASK-21 completed at the expected source hash. These are attributed reports; this review did not rerun the tool or inspect a durable lint report artifact.
- No live reads of the proposed table or seed records were made by this review. No claim is made that TASK310 has been applied, seeded, or accepted live.

## Files reviewed

- `modules/Probata/probata/sql/surreal/analysis-main/database/rollouts/20261212211930__task310_analysis_contract_parity.toml` and its three frozen schema files.
- `modules/Probata/probata/sql/surreal/analysis-main/database/seed/01_behavior_definitions.surql`.
- Current graph/intermediate contracts, relevant Pydantic extraction/behavior definitions, the T3 package caller, and the one-database ruling named above.
