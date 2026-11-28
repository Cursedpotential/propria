# Tool and resource catalog

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ Existing services only. No new infrastructure.

| Resource | Purpose | Cost | Setup notes | Phases |
|---|---|---|---|---|
| VPS devbox (`ovh-files`, the existing devbox) | All builds, tests, browser checks, data jobs | existing | Copy exact files; report host and hashes | all |
| Coolify (from `main`) | Deploy the API, workers and Brain | existing | Auto-deploy is off; deploy explicitly | B3–B13, F1–F4 |
| Temporal | Workflows, Activities, signals | existing | Version markers on workflow changes | B4–B13 |
| INITE Brain, `http://100.91.190.107:8096`, tenant `context` | Extraction and knowledge store | existing | Ingest flag, `indexer:write` key and workers to enable (B3) | B3, B7–B13 |
| SurrealDB 4.0.1, `100.91.190.107:8479` | namespaces `propria` (database `platform`), `brain` and `evidence` | existing | Read-only credentials for B1; owner-approved DDL only | B1–B13 |
| B2 `salem-data` | Originals and Brain files (`propria-containers/.brain/context/`) | existing | Stream; no server-disk staging | B3, B7 |
| LiteLLM, `http://100.72.169.40:4110/v1` | Every model call; route per task | existing (NIM, OpenRouter) | Re-probe routes before B6 | B6–B9 |
| Gemini key with billing | Possible block reviewer | paid | **Open question** (GAPS Q7) | B6–B8 |
| Engram, Docstore | Handoffs and decision records | existing | Write and read back | all |

## Credentials checklist

- [ ] Brain `indexer:write` key: mint through `POST /v1/keys` with the admin key. Store it under `/data/probata/secrets/brain-runtime/` and in Infisical. Never print it. (B3)
- [ ] Read-only SurrealDB credentials for B1, from `~/.secrets/surreal-case-admin.env`. Parse with a regex; never `source` the file.
- [ ] `PROPRIA_PLATFORM_SURREAL_*` already exist (analysis_projection account).
- [ ] The LiteLLM virtual key for the Python worker already exists.

## Tools

- [ ] langchaingo (`github.com/tmc/langchaingo`): add to the engine `go.mod` in E1 (the engine refactor). Pick a version at least two weeks old and record it in `STACK.md`.
- [ ] GLiNER and SetFit: chosen and pinned in B8 (Python worker, `uv`).
- [ ] The existing `scripts/jev_eval/` harness, for B6 and B8.
