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
  - Batch state is a `brain_processed_at` field on each conversation row itself (owner
    rejected a separate watermark/cursor as an added complication, 10:17). Batch =
    rows where it is NONE; stamp on completion; a re-run is clearing the stamp. No
    cursor table, never a changefeed position.
  - A SurrealDB `CHANGEFEED` (retention-bounded conveyor) may serve at most as an optional
    wake-up signal ("new rows arrived, run a batch"); if it expires or drops, nothing is
    lost. It may also be skipped entirely in favour of a schedule.
- **Extraction scope.** Extract created works ("artifacts" in the chats' own vocabulary —
  never table names) and ensure the Brain extracts the facts and entities we want; the
  fact/entity spec goes to the owner for review.
- **Pipeline order.** Chunk/parse/load come before the Brain, which only handles small chunks.
- **Evaluate against good SurrealDB graph design examples**; reconcile existing state vs the
  plan and record contradictions.
- **Expected extracted data — reconcile against what the Brain actually extracts** (10:19):
  legal documents (drafts/filings among the created works), events, relations, timelines,
  strategy, "and so on" — the owner's open-ended target list. Reconciliation = for each,
  does the Brain's AI-chat domain (or any other domain pack) already extract it, is it
  extracted elsewhere (DuckDB/Python/Go/JS tooling history), or is it missing; record
  contradictions and gaps for the owner's review alongside the fact/entity spec.
- **Purpose of the extraction** (10:21): the AI chats carry the owner's recollection of
  events; extraction turns those recollections into leads (event, date, actors, relations,
  strategy context), each linked to its source conversation, which are then corroborated
  against the message corpus ("my recollection of events which we need to find evidence of
  in the message corpus"). Chats are leads/context; corroborating messages are candidates;
  nothing is evidence until the owner promotes it.
- **Every process ends up Temporal-wrapped** ("every process we do will be wrapped with
  temporal in the end", 10:29). The batch pipeline is designed as a Temporal workflow (or
  trivially wrappable as one): activities for select-batch / chunk-parse-load / Brain-extract
  / stamp, so retries, resumption and receipts ride on Temporal rather than hand-rolled.
- **Everything is context until promotion** ("the evidence side isn't built yet — everything
  is context till promotion", 2026-11-11 10:17). The evidence lane does not exist yet and the
  pipeline builds none of it: conversations, created works, facts, entities and claims all
  land as context. Evidence comes into being only by explicit owner promotion, later, when
  that side is built — nothing is auto-classified as evidence.

## Existing machinery (classification in progress)

- Vendored `semantica` (modules/Probata/probata/server/vendored/semantica/): KG library with
  relationship provenance, temporal versioning, conflict tracking. **Owner: "mostly dead,
  never configured" (10:26)** — donor of shapes/vocabulary only, not live infrastructure.
- `ClaimsWorkspace.tsx` (Legal-desktop): corroboration vocabulary already defined —
  `supports | partial | contradicts | context`.
- Timesketch fork (modules/Probata/probata/modules/forks/timesketch/) and the Rust
  `timeline` module in the xplorer-copilot intake-engine: **owner (10:27): viewer donors —
  still wanted as a module for analysis, consuming extracted events — "particularly
  timesketch" (10:28), i.e. Timesketch is the preferred donor.** They sit downstream
  of extraction: the Brain/pipeline produces event records; the timeline module is where
  they are viewed and analysed. Not extraction machinery.
- Temporal `entity_event_activities.py` + vendored extractors. Live-or-dead pending recon.

## Standing constraints (earlier rulings, still in force)

- Whole conversations + created works + topic chunks; never individual-message rows.
- AI chats are context, never evidence.
- `claim_candidate` accumulates, never rewritten (ADR-0052/D-054).
- Owner vocabulary is "created works"; no `artifact_*` table names.
