# LangChainGo processing and independent assessment | 2026-12-21

Matt confirmed multiple queues and multiple agents. The earlier single-queue interpretation was wrong.

1. Keep the Go LangChainGo agents. Route new extraction work to PROFFER_PROCESSING_QUEUE, owner actions and explicit assessment to PROFFER_INTERACTIVE_QUEUE, with the existing queue serving background work and older workflow histories. Use one shared memory budget and five processing windows total across conversations.
2. Give a window one Temporal activity. The LangChainGo extraction agent calls bounded tools in order to extract, check omissions and save. Share the verified Dragonfly input, persistent model and database sessions and a reusable NLP model. Keep retries idempotent with short-lived checkpoints. Preserve source/version checks. Audit embedding and search integration separately so unsupported writes do not silently change the schema.
3. End extraction at the database commit. Keep pending records visible in Workbench. A decision persists independently. Explicit assessment uses its own agent. Retire old polling only after preserving outstanding decisions and verifying replay compatibility.
4. Commit scoped changes, build on Intel and roll out through Coolify with the latest shared changes. Verify live routing, five real windows across approved conversations, persisted citations and counts, resource reuse, retry safety and zero newly spawned review waiters. Verify idle legacy reviews exit and remain queryable without inventing owner decisions.
5. Record timings, actual release revisions, exceptions and remaining work. Preserve the prior window 29 recovery and existing historical evidence. No new case decisions or evidence promotion.

Baseline worker c7fd86c1e and API 6e203a0d5. Existing sources and prior measurements are in HANDOFF-2026-12-21-studio-window-recovery.md. Implementation in progress. This document records the plan, not a release receipt.
