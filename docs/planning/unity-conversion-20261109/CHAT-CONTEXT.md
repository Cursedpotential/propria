# AI chat → Brain: rulings so far

> _Byline: Claude Code · Fable 5 · 2026-11-11_
>
> Owner rulings for the AI-chat / timelines / claims / created-works front, recorded as they
> land. The design pieces come after CHAT-CONTEXT-RECON.md and BRAIN-DEEP-DIVE.md report.

## Owner rulings (2026-11-11)

- **Batch, not live.** The Brain already has an AI-chat domain; the gap is a batch feed of
  stored conversations through it, not live processing ("brain has ai chat domain we just
  need to batch instead of live").
- **Permanent stores only** ("we need to remain in the permanent stores"). Permanent SurrealDB
  tables are the sole system of record for conversations, created works and extraction
  outputs. Nothing in the pipeline may depend on expiring state:
  - The Brain's batch cursor is a watermark row in a permanent table ("processed through
    X at T"), never a changefeed position.
  - Batches are built by querying permanent rows past the watermark, so any outage of any
    length is recoverable and full re-runs always come from the rows themselves.
  - A SurrealDB `CHANGEFEED` (retention-bounded conveyor) may serve at most as an optional
    wake-up signal ("new rows arrived, run a batch"); if it expires or drops, nothing is
    lost. It may also be skipped entirely in favour of a schedule.
- **Extraction scope.** Extract created works ("artifacts" in the chats' own vocabulary —
  never table names) and ensure the Brain extracts the facts and entities we want; the
  fact/entity spec goes to the owner for review.
- **Pipeline order.** Chunk/parse/load come before the Brain, which only handles small chunks.
- **Evaluate against good SurrealDB graph design examples**; reconcile existing state vs the
  plan and record contradictions.

## Standing constraints (earlier rulings, still in force)

- Whole conversations + created works + topic chunks; never individual-message rows.
- AI chats are context, never evidence.
- `claim_candidate` accumulates, never rewritten (ADR-0052/D-054).
- Owner vocabulary is "created works"; no `artifact_*` table names.
