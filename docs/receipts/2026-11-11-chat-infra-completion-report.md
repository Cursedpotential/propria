# CHAT-INFRA completion report — 2026-11-11 (work finished so far)

> _Byline: Claude Code · Opus 5.5 · 2026-11-11_
>
> Format: DoD-Guard Task Completion Report. Plan: `make-it-work/CHAT-INFRA-plan.md`. Rulings:
> `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md`. Open concerns are tracked as items in
> `modules/Consignatio/docs/URGENT-TODO.md` (section "CHAT-INFRA open concerns, 2026-11-11").

## Summary

surreal-case is backed up to B2 and verified. ovh-files' data disk went from 88% to 58%; every moved folder sits in B2 under `server-staging/ovh-files/cleanup-20261111/` with a symlink at its old path. The Container Studio tag graph is live. The Brain's code is fixed (redaction off, LiteLLM route, own namespace, candidates kept) but **not deployed**. Documentation is conformed to the 2026-11-11 rulings. In progress and not reported as done: the Container Studio document store (plan Steps 2–6b) and the Brain deploy and packs (Steps 9–10).

## Files modified

- `modules/Consignatio/ContainerStudio/src/propria_containerkit/workspace.py` — `DOCUMENT_DDL` gains `tag` / `tagged` (five statements after `members`)
- `modules/Probata/probata/modules/forks/inite-brain/src/ingest/ingest-utils.ts` — `piiRedactionEnabled()`; early return in `redactPiiWithReport`
- `…/inite-brain/src/common/env-validation.ts:253` — `CANDIDATE_RETENTION_DAYS` accepts 0
- `…/inite-brain/src/documents/candidate-sweeper.service.ts` — skip deletion when retention is 0
- `…/inite-brain/src/ai/extractor-internals/types.ts` — five entity types added
- `…/inite-brain/src/db/migrations/0174_entity_types_personal_history.surql` — new
- `…/inite-brain/src/admin/config-catalog/03-platform.ts` — `PII_REDACTION_ENABLED` catalog entry
- `…/inite-brain/test/{ingest-utils,episode-substrate}.unit-spec.ts`, `.env.example`, `docs/operations.md`
- `modules/Probata/probata/deploy/docker/tool-runtime/{brain_start.py,test_brain_runtime.py}` — namespace guard, LiteLLM route, forced owner rules
- `modules/Probata/probata/scripts/brain_runtime_bootstrap.py` — namespace parameter
- `AGENTS.md`; `docs/planning/unity-conversion-20261109/{CHAT-CONTEXT,CONTAINER-MODEL,BRAIN-DEEP-DIVE,CHAT-CONTEXT-RECON}.md`; `modules/Consignatio/docs/URGENT-TODO.md`; `make-it-work/CHAT-INFRA-plan.md` — documentation
- `docs/receipts/2026-11-11-{surreal-case-full-export,ovh-files-cleanup}.md` — receipts

## Claims and evidence

- **Commits are on `main` and pushed.**
  ```bash
  $ git log --oneline (selected)
  bc53a84ed Rulings 13:57: chunks may move to analysis, whole packages to evidence; Brain uses a dedicated brain-extract LiteLLM route while Ultra is degraded
  f624eb334 Rulings 13:53-13:54: ELT + Chonkie before the Brain; package is the unit at every stage, whole end to end
  23eab3908 Docs: 11-11 rulings conformed — three-stage model, ...
  5fb7f63db Receipt: 2026-11-11 ovh-files storage cleanup to B2
  06dc4cfd0 Record 11-11 rulings: shape C, Brain on ovh-files, context-only, ...
  3a9e23c18 Context processing Step 8: Brain made safe to run — redaction off, LiteLLM route, own namespace, candidates kept
  a41636d92 Context processing Step 1: tag graph DDL, AI-chat rulings + recon, CHAT-INFRA plan, backup receipt, storage rulings
  ```
- **ovh-files data disk at 58%; moved folders resolve through the B2 mount; stale prefix empty.**
  ```bash
  $ ssh ovh-files-ts "df -h /mnt/data | tail -1; readlink /data/agno; rclone size b2:salem-data/cleanup-archive/ovh-files-20261111/"
  /dev/sdb        492G  282G  208G  58% /mnt/data
  /mnt/b2/cleanup-20261111/data/agno
  Total size: 0 B (0 Byte)
  ```
- **The Brain launcher enforces its own namespace, the LiteLLM route and the forced owner rules.**
  ```bash
  $ python -m unittest test_brain_runtime
  Ran 6 tests in 0.003s
  OK
  ```
- **The Brain fork changes pass the affected specs.** Jest run 2026-11-11: `Test Suites: 5 passed, 5 total; Tests: 104 passed, 104 total` (ingest-utils, episode-substrate, config-catalog-truth, flag-budget, env-validation). Migration/prompt specs: 61 of 62; the one failure is migration 0173's pre-existing unguarded `UPSERT`.
- **Tag edges refuse undeclared fields and foreign tables** (live, `container_studio.workspace`): `Found field 'sneaky', but no such field exists for table 'tagged'`; foreign-table edge refused with `Expected record<container|package>`. Probe rows purged (`{'c': [], 'e': [], 't': []}`).
- **The surreal-case backup is complete.** Export log: `DONE: 11 databases, 15,264,885,965 bytes total` — `docs/receipts/2026-11-11-surreal-case-full-export.md`.

## Verification run

- /dod:verify — not run
- /dod:audit — not run
- Manual probes — the command blocks above, the live SurrealDB probes and the jest runs quoted above

## Known limitations (each tracked in URGENT-TODO)

1. The Brain is not deployed; its extraction cannot run until the `brain-extract` LiteLLM route exists (Nemotron Ultra returned garbage through LiteLLM 2026-11-11 ~13:55). In progress with the Brain build agent.
2. The Container Studio document store (plan Steps 2–6b) is in progress with its agent; nothing of it is verified yet.
3. The Docker and Coolify numbers in the cleanup receipt were seen live by Claude but not re-checked by the archive agent that wrote the receipt.
4. `test/propria-packs.unit-spec.ts` typecheck errors in the Brain fork pre-date this work.
5. Migration 0173 in the Brain fork fails the fork's own idempotence gate (unguarded `UPSERT`).
6. Package size per source type (one SMS thread/contact, one Facebook thread, one AI conversation per package) must be confirmed before real containers are built — it sets how filtered analysis can be.
7. Extraction quality on `brain-extract` (a 30B model) is unproven until the pilot conversation (Step 13).

## Next

- Validate each build agent's report against this format before relaying it.
- Then the pilot (Step 13), which waits on both agents finishing and the owner's go to build the first real AI-chat containers (Step 7).
