# Propria — Workflow & Collaboration Rules (imported from root AGENTS.md)

## Receipts & Logs

- Receipts, exports, hash ledgers and evidence lists live inside the owning repo (`docs/receipts/`, payloads gitignored), never in a workspace-root scratch folder.
- Record a change in ONE place — the owning repo's log (`docs/LOG.md` for Consignatio; open items in `docs/URGENT-TODO.md`, finished ones in `docs/COMPLETED-TODO.md`). Never fan the same fact out across a README, a memory note, a handoff and the log; handoffs summarize and hold no facts.
- A handoff the owner asks for is written to a file (the owning repo's handoff folder) in the same turn, not only into chat.

## Bug Fixes

- Fix known bugs in apps we wrote instead of working around them. If a permission block stops the apply, package the fix (patch file + proof on a throwaway instance of the same engine version), name the blocker in the reply, and never route the blocked action to a peer session.

## Design Choices

- When two designs are both viable, cheap and reversible, build both as selectable options or settings instead of asking the owner to pick one; architecture, library and product-shape choices still go to him as lettered options with a default.

## Transcripts

- Any transcript the owner shares from another service/model/platform is saved verbatim into the owning project's `docs/transcripts/<date>-<service>-<topic>.md` with provenance front matter and tags before it is used, so it is findable and Docstore-indexed.

## Subagent Summaries

- Never trust a subagent's summary of the owner's words: read the source message before acting on it or writing it down.

## Review Gates

- A review-gated item never blocks unrelated queued work: keep every other task moving while one waits on the owner.

## Search Before Claiming

- Before claiming "alternatives already known" or "never evaluated", search first and cite the record: Propria Docstore, auto-memory, session logs, Codex rollouts, CNF, and the repo with ripgrep.

## Module Facts

- A module fact is not a platform fact: say which module a claim covers (SurrealDB is Intake's filesystem graph; Neo4j, Postgres, Weaviate and DuckDB serve other parts of Propria).

## Data Transfers

- Before ANY data-moving command (rclone copy/move/sync, bulk up/downloads, R2/cloud ops), DRY-RUN or scope-check FIRST and state exactly what will move: object count, size, source→dest, and the transaction/$ implication. Get sign-off. NEVER run a broad/recursive transfer that can sweep in unintended data.

## Contradiction Sweeps

- When docs/config/code disagree: arbitrate from session logs — the NEWEST owner-approved statement wins (owner corrections > newer docs/ADRs > older docs > code comments); resolve mechanically-clear cases autonomously citing the winning source, escalate only log-silent conflicts.
