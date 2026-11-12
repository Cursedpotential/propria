# Brain: test-row purge and extraction model switch

> _Byline: Claude Code · Opus 5.5 · 2026-11-12_
>
> **Owner approval.** Matt approved both tasks at 23:32 on 2026-11-11, resent at 23:43, relayed by the parent orchestrator.
>
> **Earlier receipt.** `docs/receipts/2026-11-11-brain-deploy.md`.
>
> **No secret values below.** The LiteLLM master key was read from the gateway container's environment into memory only.

## 1. Purge of the deploy-verification test rows (tenant `context`)

**Counts.** A read-only count as `brain_deployer` against `brain/brain_tenant_context` (on ovh-files: `/root/brain_testrows_{pre,post,post2}.json`).

| Rows | Before | After the Brain routes | After deleting the leftovers by id |
|---|---|---|---|
| `source_document` (both test documents, `meta.test_run = brain_deploy_verify_20261111`) | 2 | 1 (header only, `status: purged`) | 0 |
| `source_chunk` | 2 | 0 | 0 |
| `candidate` | 14 | 0 | 0 |
| `indexer_run` | 2 | 1 | 0 |
| `episode` | 2 | 1 | 0 |
| `knowledge_entity` (the 6 ids) | 6 | 0 | 0 |
| `knowledge_fact` (the 5 ids, plus any on the 6 entities) | 5 | 0 | 0 |
| `knowledge_edge` (the 3 ids) | 3 | 0 | 0 |
| `brain_temporal_version` (tenant total) | 30 | 1 (a snapshot of the remaining test episode) | 0 |
| `extraction_pattern` learned from the test clause | 1 | 1 | 0 |

**Steps.**

1. **Forget the six entities.** `POST /v1/entities/knowledge_entity:<id>/forget` with `{"reason":"operator_request","requestId":"brain-deploy-verify-20261111-purge-<n>"}` returned 201 for all six.
   - The cascade deleted 5 facts, 3 edges and 1 episode.
   - It fully erased `source_document:16vmhywrphmwk1kw8nm5`, the document that had extractions, together with its chunks and candidates.
   - It left 6 `forgotten_entity` HMAC tombstones. Those are the Brain's proof of erasure and stay. Entity resolution does not read them.
2. **Purge the first document's content.** `DELETE /v1/documents/source_document:28ptq7sekb9svupb42cw/content` returned 200 `{"purged":true}`. Its chunks went; the header and `contentHash` stayed, which is how this route is designed.
   - The same call on `16vmhywrphmwk1kw8nm5` returned 404, because step 1 had already erased it.
3. **Delete what no Brain route reaches.** These rows were deleted by explicit id as `brain_deployer`:
   - `episode:2yqcms7k2bikm47y2l6o`, which still held the full synthetic text;
   - `indexer_run:5ilumc8y60uyh6su0m03`;
   - `extraction_pattern:326ixg8vfeagjohxud9u`, learned from the test clause, which stored its date as `dob`;
   - the header `source_document:28ptq7sekb9svupb42cw`.

   Each returned OK with 1 row deleted. Deleting the episode also took its `brain_temporal_version` snapshot (`56d9zh3b6cdnl5oyts6a`): the direct delete reported 0 rows, and the post-purge count is 0.
4. **Delete the probe blob.** After the vault move it sat at `b2:salem-data/vault/propria-containers/.brain/context/ac0eca3ada5ce3c9189db2e2aaced3a19587b4658f1cd3b16062691cd1914625` (78 bytes, listed by `rclone lsl`).
   - It was removed with `rclone deletefile`, because no Brain route deletes an unregistered blob.
   - `rclone lsl b2:salem-data/vault/propria-containers/.brain/` is now empty, and the old `propria-containers/.brain/` prefix is empty too.
   - The Brain's own prefix is `EVIDENCE_S3_PREFIX=vault/propria-containers/.brain` since another session's redeploy at `192f0b51f` (02:39 UTC).

**Kept on purpose.**
- 13 `extraction_pattern` rows learned from the pack-eval fixtures. They are not test-document rows, and the Brain reads them only when `EXTRACTOR_SKIP_LLM_ENABLED` is on, which it is not.
- The 6 tombstones.
- The audit rows `operator_action` (26) and `job_run` (5).

## 2. Extraction model behind `brain-extract`

**The cause of the poor extraction.**
- The Brain sends `max_completion_tokens = max(1500, input_chars / 2)`, from `extractionOutputAllowance` in `src/ai/extractor-llm.service.ts`.
- A thinking model uses up those 1,500 tokens on reasoning.
- A probe through the existing NIM routes (strict `json_schema`, the same synthetic text) showed this:

| Model | Cap 1,500, thinking on | Cap 1,500, thinking off | Cap 8,000, thinking on |
|---|---|---|---|
| nemotron-3.5-super-vl-120b-a12b | 8.9 s, `length` at 1,500 tokens, no JSON | 2.2 s, valid (0 entities, 8 facts) | 26.5 s, valid (13 entities, 9 facts) |
| nemotron-3-ultra-550b-a55b | 23.6 s, `length` at 1,500 tokens, no JSON | 6.2 s, valid (10 entities, 9 facts) | 11.2 s, valid (14 entities, 8 facts) |

**The change, made live through the LiteLLM admin API with no redeploy.**

1. **New route.** `POST /model/new` created database route `brain-extract`, id `992b69ed-9487-475c-9a0f-163b2d22c765`.
2. **Old route.** The config-file `brain-extract` (id `6f10a5d9…`, Lightning) cannot be deleted through the API ("not found in db"). The new route therefore carries **`order: 1`**: LiteLLM's `get_order_filtered_deployments` keeps only the lowest-order deployments, and the config route has no order.
3. **Output limit.** The new route carries **`max_tokens: 16000`** and **`additional_drop_params: ["max_completion_tokens"]`**.
   - On its own, the route's limit did not beat the request: 1 of 4 calls stopped at `length` after exactly 1,500 tokens.
   - With the request parameter dropped, completions reached 3,466 tokens and all came back as valid JSON.
4. **How updates behave.** `POST /model/update` replaces `litellm_params` instead of merging them. One partial update dropped `order` and `max_tokens`, and traffic briefly split back to Lightning. Every later update sent the full parameter set. `display_name` changes only through `PATCH /model/<id>/update`.
5. **Routing proof.** The `x-litellm-model-id` header shows `992b69ed…` on every call after the fix: 6 of 6 calls for Super-VL and 3 of 3 for Ultra.

**Evals.**
- Each run was `POST /v1/admin/packs/<id>/eval` for the seven installed packs, 25 s apart, against a cold Brain extractor cache.
- The cache key does not include the model, so the Brain was restarted through Coolify before the Ultra run.
- Coolify's restart rebuilt from main HEAD `12e0bcf9f`; the new container started 06:19:16 UTC.

| Pack (fixtures) | Lightning, 2026-11-11 | Super-VL | Ultra |
|---|---|---|---|
| chat_memory (3) | 1 | 3 | 3 |
| file_memory (3) | 2 | 1 (missing `defines`, `references`) | 2 (missing `references`) |
| legal (5) | 3 | 5 | 5 |
| mail_memory (3) | 1 | 3 | 3 |
| relationship (4) | 1 | 4 | 3 (missing `tone`) |
| web_memory (3) | 2 | 1 (missing `links`, `author`) | 1 (missing `links`, `author`) |
| ai_chat (1) | 0 | 0 | 0 (missing `asserts ~ "meeting"`) |
| **Total (22)** | **10** | **17** | **17** |
| Eval wall time, all 7 packs | 693 s | 1,130 s | 1,004 s |
| Calls through `brain-extract` (small strict-JSON check) | not measured | 5.8–19.1 s, mean 12.9 s (6 calls) | 7.9–11.2 s, mean 10.0 s (3 calls) |
| Malformed JSON in the Brain log | many | not counted (container replaced before counting) | 1; 0 timeouts |

**Chosen: Nemotron 3 Ultra** (`nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b`).
- It scored 17/22, the same as Super-VL.
- It was faster per call and over the whole eval.
- It is the owner's primary model, and the owner's 13:57 ruling was that `brain-extract` returns to Ultra once Ultra is healthy.
- The live route reads back as `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b`, `order 1`, `max_tokens 16000`, `additional_drop_params ["max_completion_tokens"]`.
- **`default` was not touched.**
- `ai_chat` fails on all three models. Its single v0.1.0 fixture expects `ai_chat__asserts`, which the v0.2 draft replaces.

## 3. Files

| File | Change |
|---|---|
| `modules/Probata/probata/deploy/litellm-model-gateway/sync_from_live.py` | Keeps `order`, `max_tokens`, `additional_drop_params` and `chat_template_kwargs` when exporting. |
| `modules/Probata/probata/deploy/litellm-model-gateway/db_models.json` | Regenerated by `python sync_from_live.py`: 80 routes, `brain-extract` on Ultra. |
| `modules/Probata/probata/deploy/litellm-model-gateway/config.json` | The Lightning `brain-extract` entry was removed (723 → 722 routes). It takes effect at the next `render_compose.py apply` and gateway redeploy, which were not done. Until then the old entry receives no traffic, because it has no `order`. |
| `modules/Probata/probata/deploy/litellm-model-gateway/README.md` | States where `brain-extract` lives and how it is configured. |
| `modules/Probata/probata/deploy/docker/tool-runtime/brain_start.py` | Comment only. No Brain redeploy is needed. |
| `modules/Probata/probata/modules/forks/inite-brain/propria/RUNTIME.md` | Updated to the new model and route. |
| `modules/Probata/probata/modules/forks/inite-brain/propria/PROVIDER.md` | Updated to the new model and route. |
| `docs/receipts/2026-11-11-brain-deploy.md` | Pointers to this receipt. |
