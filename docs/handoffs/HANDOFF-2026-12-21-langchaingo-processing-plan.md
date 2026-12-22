# LangChainGo processing and independent assessment | 2026-12-21

Matt confirmed multiple queues and multiple agents. The earlier single-queue interpretation was wrong.

1. Keep the Go LangChainGo agents. Route new extraction work to PROFFER_PROCESSING_QUEUE, owner actions and explicit assessment to PROFFER_INTERACTIVE_QUEUE, with the existing queue serving background work and older workflow histories. Use one shared memory budget and five processing windows total across conversations.
2. Give a window one Temporal activity. The LangChainGo extraction agent calls bounded tools in order to extract, check omissions and save. Share the verified Dragonfly input, persistent model and database sessions and a reusable NLP model. Keep retries idempotent with short-lived checkpoints. Preserve source/version checks. Audit embedding and search integration separately so unsupported writes do not silently change the schema.
3. End extraction at the database commit. Keep pending records visible in Workbench. A decision persists independently. Explicit assessment uses its own agent. Retire old polling only after preserving outstanding decisions and verifying replay compatibility.
4. Commit scoped changes, build on Intel and roll out through Coolify with the latest shared changes. Verify live routing, five real windows across approved conversations, persisted citations and counts, resource reuse, retry safety and zero newly spawned review waiters. Verify idle legacy reviews exit and remain queryable without inventing owner decisions.
5. Record timings, actual release revisions, exceptions and remaining work. Preserve the prior window 29 recovery and existing historical evidence. No new case decisions or evidence promotion.

Baseline worker c7fd86c1e and API 6e203a0d5. Existing sources and prior measurements are in HANDOFF-2026-12-21-studio-window-recovery.md. Implementation in progress. This document records the plan, not a release receipt.

## Live verification, December 21 evening Eastern

Coolify completed worker 389a1b45a (hdcmkdkn1zozizplqnkquksk) and API 607d620ef (vfarjxfg36ovvupca1nedwys, compiled cf7813ec5). Main integration 5bb281268 and c2a232351. Both containers read PROFFER_PROCESSING_QUEUE and PROFFER_INTERACTIVE_QUEUE from the shared runtime environment. Temporal reported workflow and activity pollers on both queues and the original background queue.

Five new approved windows across two conversations ran concurrently on revision 8. All five process_chat_window activities were in started state at the same time. Each used one activity on attempt one. Temporal schedule-to-start ranged from 0.0 to 0.1 seconds rounded to tenths. All five local admission waits were zero milliseconds. All fifteen tool completions reported PID 77. The two parent durations were 81 and 44 seconds. The longest read took 76.1 seconds. These windows differ from the previous run, so the timings measure queue delay separately from model throughput.

SurrealDB and paginated Workbench results agreed on 70 and 48 distinct candidates respectively, all 118 with exact text and citation spans. Both duplicate submissions returned the existing execution. Dragonfly had no remaining keys after completion. No review workflows were created by the extractions. No new assessment or human decision was submitted. Worker termination during a pass and physical connection reuse were not measured in this run.

All 818 legacy review waiters were matched to pending database rows without outstanding requests before signaling. Zero review workflows remained running after the last two in-flight legacy activities drained. The 820 completed review identities matched 818 pending, one previously edited and one previously accepted row, all without outstanding requests. No evidence promotion. Embeddings remain a separate task.
