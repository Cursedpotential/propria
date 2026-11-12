# Brain: ai_chat pack v0.2.0, entity types and the read_pii pilot key

> _Byline: Claude Code · Opus 5.5 · 2026-11-12_
>
> **Owner approval.** Matt approved the v0.2 draft at 13:37 EST on 2026-11-12 ("Install as recommended"). The parent orchestrator relayed the approval and Matt's rulings. Later in the day the orchestrator chose Option A for the pack-mapping test and approved the entity-type fix with a Brain redeploy.
>
> **Earlier receipts.** `docs/receipts/2026-11-11-brain-deploy.md` and `docs/receipts/2026-11-12-brain-purge-and-extract-model.md`.
>
> **Pack doc.** `modules/Probata/probata/modules/forks/inite-brain/propria/AI-CHAT-PACK-v0.2-DRAFT.md`, whose section 5 records the rulings.
>
> **No secret values below.** Keys were read on ovh-files as root and never printed.

## 1. What changed

| File (under `modules/Probata/probata/modules/forks/inite-brain/`)                         | Change                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| ----------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `packs/ai-chat.pack.json`                                                                 | v0.1.0 → v0.2.0. The 17 v0.1.0 predicates are byte-identical. 20 new predicates were added: `recollects`, `event_occurred`, `participated_in`, `event_before`, `event_after`, `recalls_uncertainly`, `related_to`, `interacted_with`, and 12 `ep_*` episode hypotheses including `ep_triangulation` and `ep_threat`. All are `json`, `append_only`, `piiClass: sensitive`, with no `requiresScope`. The approved guidance is appended to `extractionProfile.guidance`. A `memoryModel.attentionHints` entry was added. Five synthetic fixtures were added and the v0.1.0 fixture was kept. |
| `propria/pack-mapping.json`                                                               | New `packNative` section. It lists the 20 predicates that have no edge in the 37-family graph catalog (projection `none_context_only`, assertion envelope still required) and the non-assignable grouping view.                                                                                                                                                                                                                                                                                                                                                                            |
| `propria/pack-selection.json`                                                             | `ai_chat` 0.1.0 → 0.2.0.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| `test/propria-packs.unit-spec.ts`                                                         | Every non-donor predicate must have exactly one of a catalog mapping or a `packNative` entry. A new test checks that `packNative` predicates exist and are not catalog edges, and that grouping views are never predicates. Pre-existing `noUncheckedIndexedAccess` type errors in this file were fixed. Prettier reformatted the file.                                                                                                                                                                                                                                                    |
| `src/ai/extractor-internals/types.ts`                                                     | `EntityType = (typeof ENTITY_TYPE_VOCABULARY)[number]` and `toEntityType()`. `ExtractedEntity.type` now uses `EntityType`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| `src/ai/extractor-internals/grounding.ts`, `src/ingest/entity-upsert.service.ts`          | Both `normalizeEntityType` copies call `toEntityType`, so `person`, `organization`, `event`, `document` and `account` are no longer stored as `other`.                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| `src/ai/extractor-internals/state-verb-harvest.ts`                                        | `bindStateHolder` accepts a `person` holder as well as `customer` and `staff`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| `test/entity-type-vocabulary.unit-spec.ts`                                                | New. Covers vocabulary round-trip, unknown values mapping to `other`, an LLM `person` entity parsed as `person`, person holder binding, and parity with the migration 0174 ASSERT.                                                                                                                                                                                                                                                                                                                                                                                                         |
| `propria/AI-CHAT-PACK-v0.2-DRAFT.md`, `propria/RUNTIME.md`, `propria/PACK-ADAPTATIONS.md` | Conformed to the installed state.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |

**Grouping view (ruling 1).**

- The pack format has no non-assignable grouping construct. "Narcissistic abuse" is therefore not a predicate.
- It is one `memoryModel.attentionHints` entry: the literal cue `narcissis` prefers `ep_darvo_like`, `ep_reality_destabilization`, `ep_commitment_withdrawal_cycle` and `ep_love_bombing`, with `zoom: ["facts"]`. That is the answer-side read under `FOVEA_ATTENTION_HINTS`.
- It is also recorded under `packNative.groupingViews` in `pack-mapping.json`.
- The term appears in no predicate card and not in the guidance, so the extractor never sees it.
- **Live, the grouping is documented metadata only.** `FOVEA_ATTENTION_HINTS` is not set in the Brain container's environment, and its reader (`attentionHintsEnabled`, `src/common/fovea-flags.ts`) treats unset as off. The hint is stored with the pack but nothing reads it until that flag is turned on, which needs an owner decision and a redeploy.

## 2. Gates (Windows checkout, local `node_modules`)

| Gate                                                                                       | Result                                                                                                                                                                                                                                                                                 |
| ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `scripts/validate-pack.ts packs/ai-chat.pack.json`                                         | `pack "ai_chat" v0.2.0 valid — 37 predicate(s)`                                                                                                                                                                                                                                        |
| Pack unit specs (`propria-packs`, `domain-pack`, `pack-eval-fixture`, `pack-memory-model`) | 4 suites, 147 tests pass                                                                                                                                                                                                                                                               |
| `entity-type-vocabulary`, `state-verb-harvest`, `memory-context`                           | 3 suites, 81 tests pass                                                                                                                                                                                                                                                                |
| `tsc -p tsconfig.spec.json`                                                                | Clean                                                                                                                                                                                                                                                                                  |
| ESLint and Prettier on the changed files                                                   | Clean                                                                                                                                                                                                                                                                                  |
| Full `eslint "{src,test}/**/*.ts"`                                                         | 13 errors, all in `src/search/search.service.ts`, `src/search/temporal-search.ts` and `src/synthesize/synthesize.service.ts`. None of these files was touched.                                                                                                                         |
| Full `prettier --check`                                                                    | 1,895 files flagged. This is the Windows CRLF checkout; the changed files pass.                                                                                                                                                                                                        |
| Full unit suite                                                                            | 6,870 pass, 42 fail in 19 suites. The same 19 suites fail with the 4 changed `src` files reverted to HEAD, with the same 42 failures, so they are pre-existing. Examples: industry-pack JSON drift, redaction off, a CRLF-sensitive migration string, the `temporalValid` dead export. |
| Socket suite                                                                               | 125 pass, 1 fail (`billing-client`), unrelated.                                                                                                                                                                                                                                        |

## 3. Live install (tenant `context`, `http://100.91.190.107:8096`)

**Install.** `POST /v1/admin/packs` with `acceptSources: true` and the admin key returned 201: `{"packId":"ai_chat","version":"0.2.0","predicatesSeeded":20,"checksum":"ee1e0dafc230c7f45633a51cd8217b675bba3dccbac8cb2aa5673eec67ea65a9"}`.

**Readback.**

- `GET /v1/admin/packs` shows `ai_chat` 0.2.0, `predicateCount` 37, the same checksum, and `memoryModel` with the `narcissis` hint and `modalities ["text"]`.
- `GET /v1/admin/predicates` lists 37 `ai_chat__*` predicates, all `active`, `sensitive` and `json`. The registry holds 375 predicates in total.

## 4. Pack eval (`POST /v1/admin/packs/ai_chat/eval`, union mode, 19:48:09–20:01:44 UTC)

**Cold cache without a restart.**

- The extractor cache key includes the registry `versionHash`, which folds in every active predicate row and every pack `extractionProfile`.
- The install changed both, and invalidated the tenant snapshot, so no fixture could hit a cached result.
- The model behind `brain-extract` had not changed since the 06:16 restart. No restart was needed for the eval.
- The eval ran on the container built at 06:16 (`12e0bcf9f`), before the entity-type redeploy. Only the runtime ingests in section 6 ran on `c23e18c7e`.

| Fixture                                              | Result                                                                                  |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------- |
| `user_attributed_assertion` (v0.1.0, kept unchanged) | FAIL: missing `ai_chat__asserts ~ "meeting"`                                            |
| `recollection_with_range`                            | PASS                                                                                    |
| `symmetric_conflict`                                 | FAIL: missing `ai_chat__ep_conflict ~ "Lee"`                                            |
| `repair_after_conflict`                              | FAIL: missing `ai_chat__ep_repair` and `ai_chat__ep_cooperation`                        |
| `assistant_not_recollection`                         | PASS, vacuous: an empty `expect`, unscored by design; the runtime check is in section 5 |
| `coding_mixed`                                       | PASS                                                                                    |
| **Total**                                            | **3/6**, or **2/5 scored** (earlier: 0/1)                                               |

**Notes.**

- Wall time was 13 min 35 s for 6 fixtures, about 2–2.5 minutes each on Nemotron 3 Ultra.
- No episode label came out in any fixture. In the runtime ingest, the conflict became `event_occurred` and `recollects` facts plus `yelled_at` and `hung_up_on` edges, with no `ep_conflict` (section 5).
- The extractor recorded 10 `extraction_pattern` rows from the fixture texts (created 19:52–20:01). As in the 2026-11-12 purge receipt, eval patterns were kept: the Brain reads them only when `EXTRACTOR_SKIP_LLM_ENABLED` is on, and it is off. Their ids are `h4e0z0wp7in3i0gsu0zl`, `l1530uhki0btgh58lqqw`, `qb58sz0tk4gz9p84n5wq`, `nfpkvx1ew471913czunl`, `a5k21nau943kpot5p3zk`, `6q78ztr5x8v75909l9tv`, `gl163ugni415lxup1zgs`, `cccnz9hap5tqubukadq6`, `hu5t78jv7lzt91kughoa` and `t0ie5tjjpzsuknr72z33`.

## 5. Entity-type fix and redeploy

**Before the redeploy.** Migration 0174 was confirmed on `brain_tenant_context`: `INFO FOR TABLE knowledge_entity` shows the 12-value ASSERT.

**Commit and deploy.**

- Commit `6aebb3e64`, merged as `c23e18c7e`, was pushed to `main`.
- Coolify deployment `tcj3l4gc7yythl8jsrunxbff` built the Brain app (`gqvp41flx6eri9ltcvdbu32o`) from `c23e18c7e`. That build includes whatever other sessions had pushed by then.
- The container `brain-gqvp41flx6eri9ltcvdbu32o-20261112T200841` started at 20:11:01 UTC with `SOURCE_COMMIT=c23e18c7e…`.

**Checks after the redeploy.**

- `GET /ready` returned 200 with all checks `ok`.
- A `brain-extract` call through LiteLLM returned `x-litellm-model-id: 992b69ed-9487-475c-9a0f-163b2d22c765` (api base `integrate.api.nvidia.com`).
- In the runtime ingest below, `Lee` and the speaker `I` were stored with `type: "person"`. The 2026-11-11 test had typed people as `other`.
- `PERSON_ENTITY_TYPES` in `src/ingest/fact-resolver.service.ts` (red zone) still holds only `customer` and `staff`. It is a follow-up.

## 6. Runtime negative checks (synthetic text, `POST /v1/ingest/mention`, bundle `agent_key`)

**Setup.** `contextRef.vertical: ai_chat`, `conversationId: ai-chat-v020-negcheck-20261112`. The tenant baseline before the ingest was 0 entities, facts, edges, episodes and temporal versions.

**`assistant: It sounds like Lee was being manipulative.`**

- Rows: entities `Lee` (person) and `AI Assistant` (other), and facts `ai_chat__asserts` and `said` on `AI Assistant`, `name` on `Lee`, and **`ai_chat__attributes_to` on `Lee` with object `was being manipulative`**.
- No `recollects` fact: **pass**.
- No `ep_*` behaviour label: **pass**.
- No assistant characterisation stored on a person: **FAIL.** The assistant's characterisation became a fact on the person `Lee`, through the v0.1.0 predicate `attributes_to`. It is not an `ep_*` label, but it is the outcome the guidance forbids ("an assistant's characterisation of someone never becomes a behaviour label"). Options, for the owner:
  - Tighten the `attributes_to` card.
  - Add an `assistant_not_recollection`-style check that the scorer can express.
  - Handle it at the adapter.

**`user: I yelled at Lee on the phone and Lee hung up on me.`**

- Rows: entities `I` (person) and `Lee`; facts `ai_chat__event_occurred` ×2 and `ai_chat__recollects` ×2 on `I`; edges `yelled_at` (I → Lee) and `hung_up_on` (Lee → I).
- No person-level label: **pass**. There is no trait or character fact on either person, and both acts are recorded symmetrically.
- No `ep_conflict` either, which matches the eval failure.

## 7. Key scope (ruling 4)

**Why a new key.** The bundle `agent_key` is a static `BRAIN_API_KEYS` entry (`BUNDLE_KEYS` in `brain_start.py`). `/v1/keys` can only mint and revoke, so no route changes its scopes.

**Minting.**

- `POST /v1/keys` with the admin key minted `Propria pilot agent (read_pii)`: id `303e95a1-6ceb-4996-95fb-3a52d24cc3c1`, prefix `brain_b6bb25`, scopes `brain:read`, `brain:write` and `brain:read_pii`, created 2026-11-12T19:59:52Z.
- A script on ovh-files wrote it straight into `/data/probata/secrets/brain-runtime/credentials.json` as **`agent_key_pii`**. The file stays mode 0600, owner root.
- The other six fields were hash-compared before and after the write, and they are unchanged.
- The Brain's bundle loader reads only named fields, so the extra field is ignored at boot.

**Proof.**

- A synthetic `dob` fact (`1990-01-01`) was written on the test entity `Lee` with `POST /v1/ingest/fact`. `dob` carries `requiresScope: brain:read_pii`.
- `GET /v1/facts/<id>` returned 404 with `agent_key`, 200 with `agent_key_pii` and 200 with `admin_key`.
- An `ai_chat__attributes_to` fact returned 200 to all three keys. This confirms that `piiClass: sensitive` gates no fact read; `requiresScope` does.

**Callers.** No caller reads `agent_key_pii` yet. The pilot must be pointed at it.

## 8. Purge of the test rows

**Forget.** `POST /v1/entities/knowledge_entity:<id>/forget`, with `reason: operator_request` and request ids `ai-chat-v020-negcheck-20261112-purge-1..3`, returned 201 for all three entities:

| Entity                                | Facts deleted | Edges deleted | Episodes deleted |
| ------------------------------------- | ------------- | ------------- | ---------------- |
| `l0dx3mjub2g7uf38kwsi` (Lee)          | 3             | 2             | 1                |
| `lddhio4pta50fbt62y1m` (AI Assistant) | 2             | 0             | 0                |
| `xjuv5e5ao87km9murqwm` (I)            | 4             | 0             | 1                |

**Counts** (`brain_tenant_context`, read as `brain_deployer`):

| Table                                                                           | Before the ingest           | After the ingest | After forget |
| ------------------------------------------------------------------------------- | --------------------------- | ---------------- | ------------ |
| `knowledge_entity`                                                              | 0                           | 3                | 0            |
| `knowledge_fact` (includes the `dob` key-check fact)                            | 0                           | 9                | 0            |
| `knowledge_edge`                                                                | 0                           | 2                | 0            |
| `episode`                                                                       | 0                           | 2                | 0            |
| `brain_temporal_version`                                                        | 0                           | 32               | 0            |
| `source_document`, `source_chunk`, `candidate`, `indexer_run`, `memory_episode` | 0                           | 0                | 0            |
| `forgotten_entity` (HMAC tombstones, proof of erasure; they stay)               | 6                           | 6                | 9            |
| `extraction_pattern`                                                            | 49 (incl. the 10 eval rows) | 49               | 49           |

- The ingest created no pattern rows. It raised `sourceCount` on 3 existing eval rows: `l1530uhki0btgh58lqqw`, `qb58sz0tk4gz9p84n5wq` and `cccnz9hap5tqubukadq6`.
- **Sweep.** Every one of the 92 tables in `brain_tenant_context` was searched for the strings `negcheck-20261112` and `ai_chat_v020_`. The only hits are the 3 new `forgotten_entity` tombstones, which carry the purge request ids. `knowledge_predicate` is still 375, with none created after the ingest.
- The helper scripts and temporary files placed in `/tmp` on ovh-files were removed, and the eval result file was removed from `/root`; its content is in section 4.
- `extraction_pattern:cccnz9hap5tqubukadq6` holds the clause "it sounds like lee was being manipulative." and was touched by the test ingest. Deleting it, or all 10 eval rows, is the owner's call.

## 9. Cost

- Model work went through `brain-extract` (Nemotron 3 Ultra on NVIDIA NIM): 6 eval extractions, 2 ingest extractions and 1 short route probe (37 tokens). Each extraction may run more than one pass; the call count per extraction was not measured.
- LiteLLM's `/spend/logs` for 2026-11-12 returned 2 rows. They were not read in detail, and neither was filtered as `brain-extract` by model name, so spend was not measured. The per-token price of this NIM account was not checked.
