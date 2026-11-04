# Native memory comparison harness

This small sequential CLI compares three explicitly named services: Brain, official Surreal Agent Memory, and existing custom Propria shared memory. It adds no database schema, memory engine, service, or judge. Nothing has been activated or exercised against live endpoints. Official server availability remains unverified/blocked independently of this runner.

Run from the Probata root with existing Python/httpx. Each invocation targets one backend; repeat with the same synthetic fixture and run ID for the other arms. Use distinct output filenames. Tokens are loaded only when the CLI is invoked, from the named environment variable; never write token values into commands or fixture files.

```powershell
python scripts/memory_ab/runner.py read --backend brain --endpoint http://YOUR-FACADE/brain --token-env BRAIN_EVAL_TOKEN --scope propria/eval/run1 --run-id run1 --user agent-run1 --fixture scripts/memory_ab/synthetic.json --output var/memory-ab/run1-brain-read.json
```

`prepare` is the only mutating phase and additionally requires `--allow-prepare`. It requires the synthetic fixture, explicitly supplied isolated scope ending in `/run-id`, and Brain user ending in `-run-id`. Use an explicitly provisioned test tenant/context and scoped token; the harness cannot independently prove that a remote tenant is disposable. No delete, purge, cleanup, schema installation, automatic retry or background write exists. Retain prepare receipts; failed prepare stops further writes. Existing receipts are never overwritten.

For the official arm choose `--backend surreal-agent-memory --context YOUR_TEST_CONTEXT --endpoint http://YOUR-OFFICIAL-SERVER`; the base endpoint must precede `/api/v1`. The adapter uses verified native `POST /api/v1/{context_id}/facts/batch` with snake_case `session_id`, `scopes`, messages (`role`, `content`, `ts`) and `extract=whole_conversation`, plus deterministic run/body-derived Idempotency-Key. Query uses `query`, `k`, `lens=[[scope]]` and camelCase `asOf`. This is an actual Spectron endpoint adapter; the harness does not substitute the custom schema.

For the existing custom arm choose `--backend propria-custom-memory --endpoint http://YOUR-DOCSTORE`. Its `--token-env` value must contain the COMPLETE existing Authorization header value (for example its already configured auth scheme); the harness deliberately does not assume Bearer for the custom service. Brain and official tokens are raw Bearer token values. Custom calls use existing `/memory/remember` and `/memory/recall` contracts, preserving the existing service and schema. Claim source locators go into custom `evidence`; Brain uses native contextRef message/conversation IDs. Official batch retains the source fixture association in the report; source provenance is not invented inside its native schema.

Time axes are explicit and incompatible: fixture checks use `valid_as_of` or `knowledge_as_of`. Brain `/v1/search.asOf` accepts VALID time; official `/query.asOf` accepts KNOWLEDGE time. Brain entity profile recordedAt can expose knowledge time, but that distinct workflow is not implemented here. Official entity APIs have additional valid-time controls, but this query adapter does not claim them. Unsupported or combined temporal filters produce `unsupported` and no HTTP call for that check. Custom recall has no verified temporal filter and rejects both. No ambiguous common `asOf` exists. Source message timestamps and actual write/read receipt timestamps are retained separately; a historical source message is not proof that the store already knew it on that date. The tiny January knowledge-time check can legitimately yield no matches after a present-day prepare.

Reports retain native statuses/responses, requests, elapsed client latency, run/scope/context/user identities, capability annotations and coarse mechanical marker scores. Scores mirror Brain currency ordering ideas but operate only on ordered results/hits claim strings or facts[].object strings; metadata, traces, query echoes and unknown result shapes are unscored. Dedicated provenance is always unsupported; they are NOT semantic answer-quality scores, fact provenance walks, or a fair latency leaderboard across differing model pipelines. Provenance is unscored (`null`), never inferred from response string matches. Dedicated history/provenance walks remain unsupported. Do not compare unsupported checks as failures or successes. A successful HTTP write is not proof that asynchronous extraction has finished; prepare and read are separate, explicit invocations.

The official REST contract used here was supplied from https://surrealdb.com/docs/agent-memory/reference/rest-api during implementation; deployment-specific contract compatibility still needs real-server verification. Existing Brain native eval batteries remain available for deeper provenance/history tests.

Offline validation:

```powershell
python -m unittest discover -s tests -p test_memory_ab.py -v
python scripts/memory_ab/runner.py --help
```

Official prepare submits the entire fixture conversation in one batch and retains per-message source associations in its receipt. Turn IDs must be unique and all source timestamps must include an RFC3339 timezone. Unknown read fields, including ambiguous asOf and system_as_of, are explicitly unsupported.

The known-january fixture is explicitly diagnostic/unscored: historical message ts does not establish a historical knowledge clock. Empty January results are legitimate. Gold expectations require receipts proving the engine known-time anchor. Current and valid-time checks retain their expectations.
