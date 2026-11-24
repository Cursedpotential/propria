# Brain, two real AI conversations, test tenant `linktest_20261124` (2026-11-24)

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-24. Scope: the existing marked test tenant only. Nothing went into `context`, SurrealDB `analysis/main` or evidence; run `package-process-efc6de69...` was not advanced; nothing was deleted from the tenant._

STATUS: PARTIAL. Both conversations were extracted, held, reviewed, approved and committed in the test tenant and read back. Four documents of conversation 1 and one of conversation 2 have no candidates (reasons below), and conversation 1's 321 fact candidates were rejected by the resolver because the embedder was dead at review time.

## 1. Measured before changing anything

Source: LiteLLM `/spend/logs` for model group `brain-extract` (52 extraction calls with a document-sized prompt) and the Brain's own logs.

### What one document costs

One `POST /v1/ingest/document` runs the pack's `scPasses: 3` (`extractor-runner.service.ts:304-323`), the three passes **in parallel**, then a document check. Each call carries about 10.8k-14.6k prompt tokens (the 37-predicate pack plus 38 core predicates plus a 12k-character chunk). Calls per document = 3 passes x (1 + retries). The Brain's call timeout is `OPENAI_TIMEOUT_MS` and the SDK retries `OPENAI_MAX_RETRIES` times on timeout, restarting the call from zero.

### Old route: `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` (22 calls)

| | |
|---|---|
| call duration | min 24 s, median 592 s, max 997 s, mean 504 s |
| completion tokens | 1.6k to 14.4k per call (never hit the 16,000 route cap) |
| throughput | median 18 tokens/s |

The time is output length, not latency: a 20-token call took 1.6 s; a real extraction writes 8-14k tokens (mostly reasoning) at 18 tokens/s.

Arithmetic for the first fictional document (13:06): 3 calls at 620 s, 997 s, 24 s. The Brain's 300 s timeout cut off the two long ones; the SDK re-sent both at 13:11:13 (the repeat calls start exactly 300 s after the originals); the third attempt began at 13:16:12 and the caller disconnected at 600 s. That is **up to 9 calls per document (3 passes x 3 attempts), none of the long ones able to finish inside 300 s**. The caller's 600 s (`package_brain_activities.py:173`) is shorter than the Brain's own worst case of 3 x 300 s = 900 s, so the two timeouts could never both be satisfied.

Fate of the in-flight documents from the previous handoff:

| Document | Result |
|---|---|
| fictional A | request ran 600 s, client aborted, 20 candidates held (2 of 3 passes) |
| fictional B1 | request ran 824 s, 22 candidates held |
| 69370f92 part 1 | request ran 600 s, client aborted, **76 candidates held** from the passes that had finished (208 s and 592 s), the 659 s pass aborted |
| 69407b13 part 1 | client killed at 84 s, all passes aborted, **0 candidates; the document row exists** |

### New route: OpenRouter free (30 calls to `nemotron-3-ultra-550b-a55b:free`)

| | |
|---|---|
| call duration | min 10 s, median 184 s, max 366 s, mean 176 s |
| throughput | median 57 tokens/s |
| calls that hit the 16,000-token route cap | 10 of 30 (the model spent the budget on reasoning; the content comes back empty and the Brain silently discards that pass) |

One document took 271 s to 527 s, and one exceeded 600 s again (69407b13 part 4: calls of 167 s, 319 s and 333 s; the two over 300 s were cut off by the Brain's 300 s timeout and re-sent, so the document ran past the caller's 600 s: `ReadTimeout`).

## 2. Route

Done through the gateway admin API on `http://100.72.169.40:4110` (master key read in memory on ovh-app, never printed). `brain-extract` is now:

| order | upstream | note |
|---|---|---|
| 1 | `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free` | same model as the old route, free provider, 1.3 s for a small structured-output request, 120 s and 5,567 tokens on a 12k-character probe with valid JSON and 44 facts |
| 2 | `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` | the previous route, kept as the last fallback (order changed 1 to 2, nothing else) |

All routes carry `max_tokens: 16000` and `additional_drop_params: ["max_completion_tokens"]`, as the old one did. `db_models.json` was refreshed with `sync_from_live.py`; commit `df3715c62`.

**What the brief got wrong, found by probing:**

- The Brain does not make tool calls. It sends `response_format: json_schema` with `strict: true` (`extractor-llm.service.ts`, `callLlm`). The probe that matters is structured output, not a tool call. All candidates were probed both ways.
- Two free models that pass a tiny tool call and a tiny JSON request **fail a real extraction**: `nemotron-3.5-super-vl:free` and `baidu/ernie-5.5-flash-preview:free` finished with `finish_reason=length`, 6,000 of 6,000 tokens spent on hidden reasoning, empty content. The first run went to `super-vl` at order 1; it returned empty content on three documents of conversation 1 (3 passes x 16,000 tokens each, about 130 s per pass) and the Brain stored zero candidates for them without an error. I removed those two routes (both created by me an hour earlier in this task) after the probe showed it.
- `gemma-4` free models answered both probes with HTTP 400; `poolside/laguna-s-2.1:free` is gone from OpenRouter (404); `nemotron-3.5-lightning:free` returned empty content. The `llm-probes` MCP service was unreachable (connection failed), so no stored probe data was used.
- The OpenRouter key is not a free-tier key (`is_free_tier: false`), so the free-model daily request cap is the paid-account one. Free models log prompts at the provider's discretion: the custody-case conversation text now goes to OpenRouter's free providers. Matt asked for the free route; this is the privacy trade he has accepted by asking.

Not verified: the `order`-based fallback to NIM on a failed call. No call failed on the new route after the correction, so the fallback never fired. LiteLLM's router settings were not inspected.

## 3. Timeout cause

The cause was not "600 s is too short" alone. Three things compounded:

1. The model route made one extraction a 10-14k-token generation at 18 tokens/s (NIM), 200-1000 s per call.
2. `OPENAI_TIMEOUT_MS=300000` was shorter than the call, so the Brain's SDK cancelled and re-sent calls that were about to succeed (LiteLLM logged them as successes), up to 3 attempts per pass.
3. The caller's 600 s is below the Brain's own worst case (3 x 300 s = 900 s before any post-processing).

What changed (commit `48b17cd21`, `deploy/brain.yaml`): `OPENAI_TIMEOUT_MS` 300000 to 400000 (above the slowest measured call, 366 s) and `OPENAI_MAX_RETRIES` 2 to 1. Worst case for one document is now 2 x 400 s = 800 s plus the Brain's post-processing (measured 10 s to about 140 s). Brain redeployed through Coolify (deployment `0ddxp7v1pepgyucyleszb7br`, container `brain-gqvp41flx6eri9ltcvdbu32o-20261124T192905`); the running container reads `OPENAI_TIMEOUT_MS=400000`, `OPENAI_MAX_RETRIES=1`.

**Not done, needs a file outside my edit list:** the caller's request timeout is still the literal `600.0` at `server/temporal/package_brain_activities.py:173`, and it is now the setting that is out of line. The change it needs: one named setting (for example `PACKAGE_BRAIN_REQUEST_TIMEOUT_S`) read in `BrainClient.from_env` with no literal fallback and a refusal when missing, defined in `deploy/proffer-worker.yaml` (next to `PACKAGE_BRAIN_INGEST_PER_MINUTE`) and the Go settings list `python_steps.go:62-68`, sized from this arithmetic (at least 800 s + 150 s, so 1,200 s). I did not make a half-change in the Python file alone because the worker would refuse to build a Brain client until the yaml also defines it, and the worker is redeployed by other sessions. For this run only, my driver (`/tmp/realconv.py` in the worker, not production code) replaced the client with a 1,500 s timeout.

The reasoning-token problem is also still open: 10 of 30 calls on the new route end at the 16,000-token cap with empty content. Raising the cap or turning reasoning down is a route parameter (admin API), not a code change; one probe with `reasoning_effort: low` made no clear difference (6,000 of 6,000 tokens used, JSON valid, 42 facts, 75 s) and was not pursued.

## 4. The run

Path: the real `materialize_brain_handoff` + `submit()` from run efc6de69's approved plan (`package_chunk_plan:620fbd8c...`, revision 1, digest `92a564b5...`), test key, then `GET /v1/documents/:id/held`, `POST /v1/documents/:id/review` with `approve: all` (Matt's 07:44 test approval), then graph readback from SurrealDB `brain/brain_tenant_linktest_20261124`.

### Conversation 1: `69370f92-c708-832a-9926-350da84bba2b` (6 chunks)

| Part | Document | Candidates | Note |
|---|---|---|---|
| 1 | `source_document:nik0x5xcpou7eh9uqfwm` | 76 (18 entities, 39 facts, 19 relations) | from the old NIM run (2 of 3 passes); replayed by dedupe |
| 2 | `source_document:x6lm47kictngadxn68fo` | **0** | extracted on `super-vl`, empty content |
| 3 | `source_document:y0musrt60nlhn6gqf3ez` | **0** | same |
| 4 | `source_document:lvgkbys2t1aq51ilqsfw` | **0** | same |
| 5 | `source_document:yty9ysmujqw4r5z5b917` | 169 | ultra:free |
| 6 | `source_document:rutkaag1s6uelce9ehli` | 610 | ultra:free |

A re-sent document dedupes at the door by content hash (`document dedupe hit`, 0.2-0.6 s, no model call), so the three empty documents cannot be re-extracted without deleting them. The reindex endpoint (`POST /v1/admin/documents/reindex {packId: ai_chat}`) answered 201 and queued a `job_run` that nothing claims (two `reindex_documents` rows sit `pending`, one from the pack install, one mine). Nothing was deleted.

Reviewed and committed: parts 1, 5, 6. Entities and relations committed; **all 321 fact candidates were rejected** (`resolver_rejected`) because every fact write failed with `410 Gone: nvidia/nemotron-3-embed-1b has reached its end of life` (`[brain.commit.fact] ... failed: 410`). The embedder fix (`138290eac`, landed during the run) needed a Brain deploy, which I did after this review. I reviewed before checking the embedder; that review decision is recorded and the candidates are now `rejected`, so conversation 1's claims are lost in this tenant.

### Conversation 2: `69407b13-f9bc-832a-94de-3b72571108a1` (9 chunks)

| Part | Document | Candidates | Note |
|---|---|---|---|
| 1 | `source_document:eg1puvzh0hc939vlnhqh` | **0** | killed at 84 s in the first attempt, row exists |
| 2 | `ntpafacmnzdozteftt39` | 23 | partial (driver stopped for the Brain deploy) |
| 3 | `x06fnfc2obbnq0j0i9eu` | 32 | partial (client aborted at 600 s, one pass finished) |
| 4 | `rjznrlqjnxmo7xedx4o4` | 118 | |
| 5 | `n0xlasiv6z9kl818x6rr` | 226 | |
| 6 | `13zj1yfqu2lmcnphxu48` | 207 | |
| 7 | `cud1njztaakl337kf3il` | 174 reviewed | |
| 8 | `z4wsc14a7higkuj4refh` | 146 reviewed | |
| 9 | `gib1suxdqcnqv21y32hp` | 184 reviewed | |

All eight documents with candidates were reviewed, approved and committed after the embedder fix was deployed; facts committed this time.

### Readback (test tenant, after both conversations)

| | Count |
|---|---|
| `knowledge_entity` | 446 by type: person 41, organization 23, location 6, topic 241, document 110, event 19, other 6 |
| `knowledge_fact` | 563 (at the five-document checkpoint: 299 INSERTED, 3 INSERTED_HISTORICAL, 16 SUPERSEDED; the 15 rows sampled were `active`) |
| `knowledge_edge` | 332 (339 committed relation candidates, some merged) |
| candidates with `commitRef` filled | entity 540 of 540, fact 563 of 563, relation 339 of 339 committed |
| still `pending` | fictional test documents only (14 entities, 13 facts, 15 relations); left untouched |

Fact predicates: `ai_chat__asserts` 180, `said` 99, `intent` 56, `status` 36, `instruction` 33, `ai_chat__recollects` 30, `ai_chat__event_occurred` 29, `interacted_with` 22, `complained_about` 19, `state_change` 9, `ai_chat__quotes` 3, and 17 others with 1-10 each.

### Links between the two conversations

Entities committed from both conversations (same `knowledge_entity` row, matched by name or alias at commit): **10**.

| Type | Name (aliases) |
|---|---|
| person | `user` |
| person | `ex-partner` (alias `she`) |
| person | `assistant` |
| person | `Mother (party in Vaneredywk v. Seiler / Kuebler v. Kuebler)` (alias `mother`) |
| organization | `FOC` (alias `Friend of the Court`) |
| organization | `CPS` (alias `Children's Protective Services`) |
| location | `Michigan` |
| location | `court` |
| topic | `custody` |
| topic | `emotional harm` |

Persons committed only from conversation 1: 11 (for example `Joshi`, `Tammy (mother in Martin v. Martin)`, `Father (party in Martin v. Martin)`, `SK (child in Kuebler v. Kuebler)`, `Plaintiff (father in Vaneredywk v. Seiler)`, `daughter`, `caseworkers`). Persons only from conversation 2: 26, mostly role words (`I`, `he`, `her`, `him`, `my boss`, `boss`, `the judge`, `referee`, `her attorney`, `her lawyer`, `my child`, `our child`, `the client`, `Respondent`, `Michigan family-law attorney`).

What the linking shows: the Brain links by exact name or alias, so the generic words the extractor produced (`user`, `assistant`, `ex-partner`) link every conversation to every other and say nothing about who they are, while the specific persons of conversation 1 (`Joshi`, `Tammy`) did not link to anything in conversation 2. Matt's name does not appear as a person in either conversation (he is `user`); no person in either conversation carries a real full name. Nothing connects `user` to the identity table (`registry.entity`), as the handoff already noted.

## 5. Failures, with error text

| # | What | Text / evidence |
|---|---|---|
| 1 | Caller disconnect at 600 s | `RuntimeError: Brain unreachable for /v1/ingest/document: ReadTimeout` (twice: 13:57 and 19:25) |
| 2 | Brain aborts passes on client disconnect | `sc-pass T=0.10 failed: Request was aborted.` |
| 3 | First route (`super-vl`) silently empty | no error anywhere; `/v1/ingest/document` 201, documents `x6lm47...`, `y0musrt...`, `lvgkbys...` with 0 candidates; LiteLLM rows 14,000+ prompt / 16,000 completion tokens x 3 per document |
| 4 | Embedder dead at commit | `[brain.commit.fact] predicate=ai_chat__asserts entity=knowledge_entity:... failed: 410 {"title":"Gone","status":410,"detail":"The model 'nvidia/nemotron-3-embed-1b' has reached its end of life on 2026-11-23T09:00:00Z and is no longer available."}`; 321 fact candidates `rejected` / `resolver_rejected` |
| 5 | Worker redeployed under my driver | `Error response from daemon: No such container: proffer-worker-d24bb9eoo47qtw9eq1xc6u64-20261123T214410`; recreated `/tmp/linktest-key` and `/tmp/realconv.py` in the new worker container (the driver text was recovered from the earlier tool output) |
| 6 | Reindex job never runs | `POST /v1/admin/documents/reindex` 201 `{"enqueued":true,"packVersion":"0.3.0"}`; `job_run` rows stay `pending` |
| 7 | Two driver kills by me | driver stopped twice (once to stop wasted calls on the failing route, once for the Brain deploy); each left one document partially extracted |

## 6. Ledger (additions to the handoff's list; nothing deleted)

- Gateway: `brain-extract` DB routes: added `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free` (id `8d0c3689-e038-4aa3-b959-68c361c3eeb4`, order 1); NIM route `992b69ed-9487-475c-9a0f-163b2d22c765` set to order 2. Two routes I added and removed within the task: `nemotron-3.5-super-vl:free` (`935cd4e6-...`) and `baidu/ernie-5.5-flash-preview:free` (`b5a90b0c-...`).
- Commits on main: `df3715c62` (db_models.json), `48b17cd21` (brain.yaml), this receipt.
- Brain redeployed twice (`ramqenyyuppvnh3uavdnhc6n` for the embedder fix already on main, `0ddxp7v1pepgyucyleszb7br` for the timeout).
- Test tenant: 17 `source_document` rows (A, B1, 6 + 9 of the conversations), candidates, 446 entities, 563 facts, 332 edges, `candidate_review` rows (decision ids `realconv-linktest-20261124-<doc>`), two pending `job_run` rows.
- ovh-files `/home/ubuntu/linktest_20261124/`: `realconv.py`, `rev.py`, `q.py`, `rb2.py`, `rb3.py`, `rb4.py`, `readback.json` (full readback), `linktest.py`, `linktest_graph.py` (previous).
- Worker container `/tmp`: `linktest-key`, `realconv.py`, `realconv_r*.log` (go away on the next worker deploy).
