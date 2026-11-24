# HANDOFF — Backend chat: Brain link test, paused (2026-11-24)

> _Byline: Claude Code · Opus 5.5 · 2026-11-24 08:55 EST (backend chat, session 874cc2e7)_
STATUS: PARTIAL (paused on Matt's 08:34 order: "have codex do most of the work, and have everybody else pause")
BUILD_STATUS: UNKNOWN (only `test_brain_runtime.py` was run: 12 passed on the devbox)

## Matt's return list: what to press or decide, in order

1. **Rotate the Brain's `forget_hmac`.** I printed its value into this Claude session's transcript by mistake while listing credential field names. It was not sent anywhere. It lives in `/data/probata/secrets/brain-runtime/credentials.json` on ovh-files.
2. **Embedder.** NVIDIA retired `nvidia/nemotron-3-embed-1b` at 2026-11-23 09:00Z; every embed call returns 410 Gone. You decided `nvidia/nemotron-3.5-embed-1b` (08:24), with no re-embed. The one-source fix is with the first Codex chat (`codex/shared-config-20261124`). After it lands, the Brain needs one deploy (uuid `gqvp41flx6eri9ltcvdbu32o`).
   - Dead until then: new vectors, vector search over new material, and the Brain router's similarity layer.
   - Still working: ingest, extraction, the hold.
3. **Extraction is too slow for a real run.** `brain-extract` → `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b`. A tiny call takes **1.6 s**, but one extraction takes longer than our 600 s client timeout (`package_brain_activities.py:173`). When the client hangs up, the Brain cancels every self-consistency pass (`extractor-runner.service.ts:320`). The review chat relayed your 08:44 words ("openrouter free", "use litellm and a function free route"). **Not done by me (paused):** the `brain-extract` alias in LiteLLM still points at Nemotron Ultra.
4. **Run efc6de69** is still at "Review commit". It will hit the same 600 s problem at the Brain step until item 3 is fixed.
5. **Alias table into the Brain:** this needs your go-ahead, because it puts your identity table (`registry.entity` / `registry.entity_alias`, PostgreSQL) into the Brain. A native path exists: external candidates with `name` = alias, `canonical` = full name and a shared `externalId` (`external-candidates.service.ts:302-304`, `entity-upsert.service.ts:487-494`). Not done.

## Test results so far (test tenant `linktest_20261124`)

| Step | Result |
|---|---|
| Test tenant on the live Brain | Worked. Commit 25e8ace5d, deployed 6akcnvop1rynr38aplmxnqkm. Both tenants are served at once, by key: `agent_key` → `context`, `test_key` → `linktest_20261124` (read back through `/v1/keys`). Your tenant was never switched away. |
| Hold | Worked. `GET /v1/review/hold` → `holdForReview: true`. Before review: 20 candidates, 0 entities, 0 facts. |
| ai_chat pack in the test tenant | Worked. v0.3.0, 37 predicates, checksum e5a2e600…; needed `acceptSources: true`. |
| Fictional doc A | Ingested and held 20 candidates, but our client aborted at 600 s, so the passes were cancelled. Document `source_document:p01tovwigokc83lth9gj`. |
| Fictional B1 | Sent, then the driver was stopped (superseded by "run an actual conversation"); its Brain state is unknown. B2 and C were never sent. |
| Real conversations | **In flight when paused:** `69370f92-c708-832a-9926-350da84bba2b` (6 chunks), then `69407b13-f9bc-832a-94de-3b72571108a1` (9 chunks), from run efc6de69's approved plan (`package_chunk_plan:620fbd8c…`, revision 1, digest 92a564b5…). They go through the real `materialize_brain_handoff` + `submit()` with the test key. Logs: `/tmp/realconv_c1.log` and `/tmp/realconv_c2.log` in `proffer-worker-d24bb9eoo47qtw9eq1xc6u64-20261123T214410`. Expect the 600 s abort from item 3. |
| Review → commit → five linking readbacks | **Not reached.** |

### Code findings (read in the fork, cited)

- Entities link across documents only at commit, by name or alias, across the whole tenant (`entity-upsert.service.ts:356-367, 431-436`). The same-as judge is OFF live (log: `[ingest.inline_resolution] disabled`). Nothing connects a person to the identity table.
- After commit, every candidate row carries `commitRef` (entity, fact or edge id) (`candidate-commit.service.ts:505-551`).
- All 37 ai_chat predicates are `append_only`. Append-only facts never compete, and corroborate only on an exact object match (`0172_resolve_fact_circle_local.surql:152-153, 251-258`). A contradiction is therefore never recorded as a conflict, and the same event in different words stays as two facts.

## Ledger: everything the test created (nothing deleted)

- Git: 25e8ace5d (`brain_start.py` optional test key; `brain.yaml` `BRAIN_TEST_COMPANY_ID: linktest_20261124`). To revert, remove that env line or the `test_key` field.
- Server ovh-files:
  - `credentials.json` gained the field `test_key`;
  - backup `/data/probata/secrets/brain-runtime/credentials.json.bak-20261124-before-testkey`;
  - key file `/data/probata/secrets/brain-runtime/test-key` (mode 600);
  - driver files and receipts in `/home/ubuntu/linktest_20261124/`.
- Proffer worker container: `/tmp/linktest-key`, `/tmp/realconv.py`, `/tmp/realconv_c*.log`. These go away on the next worker deploy.
- SurrealDB: namespace `brain`, database `brain_tenant_linktest_20261124` (created on first use), plus the tenant row in `brain_system`.
- B2: document text under `salem-data/vault/propria-containers/.brain/linktest_20261124/` (if the Brain stored any).
- Brain deploy: 6akcnvop1rynr38aplmxnqkm (container `brain-gqvp41flx6eri9ltcvdbu32o-20261124T130247`).

## Removal list (uncut; nothing removed, per "Don't delete anything")

Carried from `docs/handoffs/HANDOFF-2026-11-24-ai-chat-first-look-and-strip.md`:
- `server/ai_chat_pilot/*` (1,477 lines, no callers);
- `worker.py:91` `plan_intermediate_context_activity` and the stale `worker.py:94`;
- `routes.go:98-102` DuckDB routes for messages_transcript and Facebook, with `formats.yaml:54-56,74-76`;
- the chunk-plan CREATE before approval (`package_chunk_plan_activities.py:426`).

## Not landed by me

- The unmerged builder branches (device, readers, upload, approve-is-the-move, AI-chat path): verify_b8 never ran (exit 127), so they are not verified. I am not merging unverified work during a pause.
- The unclaimed Container Studio and Workbench preview edits in the shared checkout: not reviewed by me, so I can't call them useful. They are the UI session's to land or drop.
