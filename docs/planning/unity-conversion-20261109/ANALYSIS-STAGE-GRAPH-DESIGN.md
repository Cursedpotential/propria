# Analysis stage: graph shape (CHAT-INFRA plan Step 17)

> _Byline: Claude Code · Opus 5.5 · 2026-11-11. Written by the surreal-graph-adviser agent (read-only; no DDL run, nothing written to any database). Saved by the orchestrator at Matt's go (23:32 "the rest is approved"). Advisory design for Matt's sign-off; nothing here is built._
>
> **Live figures:** read-only queries on surreal-case (SurrealDB 3.3.4) on 2026-11-11, about 20:45–21:15 UTC.
>
> **Labels:** **[ruling]** Matt's words; **[live]** observed; **[doc]** SurrealDB docs; **[proposal]** the adviser's design; **[assumed]**; **[untested]**.
>
> **Superseding note (orchestrator, 23:50):** Matt's later rulings change two things here.
> - **Candidates.** The adviser profiled the 58 / 1,312 detector rows as if they were containers and packages. They are candidates only (22:52–22:55); Matt has created 0 containers.
> - **Store.** Containers and packages now go in `propria.platform` (`PLATFORM-STORE-SPEC.md`).
>
> The analysis shape below is unaffected, but its section 2 counts describe candidates.

## 0. Answer first

- **The analysis store gets its own hand-written graph schema, not a Brain tenant.** [proposal]
  - It is one database (section 4).
  - Container and package records are copied in as stubs with the same IDs, so record links, delete refusal and reverse lookups work inside that one database.
  - Chunks are what moves in. Each chunk carries a record link to its package and container, plus the locators of its turns.
- **Two identity maps, kept apart:**
  - **Copy crosswalk.**
    - Container, package and chunk keep the same key in context, analysis and evidence.
    - Every copy carries an `origin` object.
    - Brain record IDs are only a secondary pointer.
  - **Person identity.**
    - Every mention and every raw identifier (phone, email, handle) is kept.
    - Resolving them to a `person` is a separate, append-only layer of scored proposals.
    - Matt's decision always wins and is recorded, so a merge or split can be undone.
- **Behaviour labels attach only to episodes** [ruling]. An `episode` here is a bounded interaction. A labelling pass evaluates every label for every participant, including "not observed", so asymmetry shows up as a count.
- **Analysis → evidence copies the whole package** [ruling].
  - The source is Container Studio plus the full context chunk set, frozen against a committed membership revision.
  - AI-chat packages are never promoted [ruling].

## 1. Why a graph of its own

**Brain tenant vs own schema**
- The Brain's `knowledge_edge` is UNIQUE on `(in, out, kind, scopeKey)` [live].
- So two separate statements, both saying A threatened B, collapse into one edge. That fits the Brain's memory.
- It is wrong for analysis, which must keep each statement with its own source. Analysis therefore keeps one `relates` edge per claim.

**Why the stubs**
- A record link or `RELATE` reaches only the same database, because a record ID has no namespace or database part [doc: record-links].
- So analysis holds its own copies, and joins to other stores go by key.

## 2. What was observed (live)

These are **candidate** figures, per the superseding note.
- **Candidate rows:** 58 containers, 1,312 packages, 13 tags, 664 tag edges.
- **Package kinds:**
  - human_conversation 745
  - call_log 227
  - ai_conversation 199 (all `context_only=true`, `evidence_eligible=false`)
  - service_collection 76
  - snap_activity 63
  - media_collection 2
- **Human conversations:** 0 have a verified person; 94 have contact names.
- **Largest package:** 53,547 members and 64,555 messages.
- **Hashes and revisions:** no member has a hash; there are 0 membership revisions.
- **Brain** `brain.brain_tenant_context`: 0 rows in every knowledge table. Entity types: customer, staff, asset, project, topic, location, person, organization, event, document, account, other.
  - The Brain's `episode` is one raw turn.
  - Its `source_chunk` is its own re-chunking.
- **Evidence namespace:** `evidence` is not defined.

## 3. Options considered

| Option | Verdict |
|---|---|
| No graph: a list of approved chunk IDs | Fails "separate copy, full graph". Kept only as the selection list inside `promotion` |
| A second Brain tenant | Loses per-statement edges, package links and Matt's identity decisions, and its schema is tied to upstream migrations. Not chosen; it could sit beside the chosen option later |
| **Own schema, copied data (chosen)** | Matches every ruling |

## 4. Where it lives

- **Option A:** `analysis.graph`. It departs from the 11-09 layout (`propria` plus `evidence`), and the `analysis` namespace users must be removed first.
- **Option B:** `propria.analysis`, which fits 11-09.
- **Evidence:** `evidence.promoted`.
- **Backup:** nightly `surreal export` to B2, plus a monthly restore drill.

**Open for Matt:** option A or B.

## 5. Node tables (design level; DDL after sign-off) [proposal] [untested]

- **`container`, `package` stubs**
  - Same keys as the platform store, plus an `origin` object.
  - `package.container` is REFERENCE ON DELETE REJECT.
  - `coverage` is `whole` or `partial`.
  - `studio_revision` holds `{revision_id, digest}`.
- **`chunk`**, key `[package_key, generation_id, ordinal]`
  - Links to its package and container.
  - Holds the verbatim text and a content hash.
  - Holds `turns[]`: ordinal, role, sender, recipients, time, character span, record pointer.
  - Carries `origin` (with the Brain IDs) and its `promotion`.
  - Turns are embedded, never stored as their own rows.
- **`person`**
  - Fields: full name, other names, `status` (active or merged), `merged_into`.
  - Created only from a kept resolver proposal or by Matt. Matt is a person too.
- **`account`**, key `[kind, value]`: phone, email, handle, device or AI platform. The raw value is kept in full.
- **`mention`**: chunk, turn, character span, the surface text verbatim, and a kind (name, identifier, speaker, addressee, reference).
- **`organization`, `place`, `document`, `topic`**.
- **`event`**
  - Occurred start and end, with a precision.
  - `occurred_as_stated` and `stated_at` are kept apart, so the as-lived and hindsight views stay distinct.
  - `sources[]`.
  - `status`: proposed, kept or rejected.
- **`claim`**
  - The statement verbatim, a predicate, who asserted it, their attribution role, stated time, source and confidence.
  - Append-only. Only `status` changes; a correction is a new claim plus a `supersedes` edge.
- **`episode`**: title, span, summary, `sources[]` (chunk and turn ranges), created by, status.
- **`behavior_label`**: a family (concern, conflict, cooperation, repair) and a versioned definition.
- **`label_run`**: one labelling pass over one episode at a label-set version.
- **`identity_decision`**: append-only link, unlink, merge, split or name decisions, each with who decided it, why and what it supersedes.
- **`promotion`**: every approval, from stage to stage. Records who decided it (Matt only), the selection, its state, counts and receipt.

## 6. Edge tables (`TYPE RELATION`) [proposal]

| Edge | In → out | Notes |
|---|---|---|
| `resolves_to` | mention → person | confidence; method (identifier, name, resolver model, owner); status |
| `holds_account` | person → account | `valid_from` and `valid_until` (numbers change hands) |
| `uses_account` | mention → account | role: sender, recipient or named |
| `involved_in` | person or organization → event | role; one per statement |
| `relates` | person or organization → person or organization | one edge per claim, never collapsed per pair |
| `about` | claim → any entity | role |
| `corroborates` | chunk or claim → claim or event | supports, partial, contradicts or context; append-only |
| `in_episode` | event or claim → episode | |
| `participated_in` | person → episode | role |
| `hypothesis` | episode → behavior_label | one per label × participant × run; finding is observed, not_observed or insufficient |
| `supersedes` | claim → claim; identity_decision → identity_decision | |
| `tagged` | container or package → tag | |

Duplicates are prevented by a unique key on each edge or an explicit edge ID [doc], so every copy step can be retried.

## 7. Provenance

- **Record links:** chunk → package → container, with REJECT on delete.
- **Citations:** every claim, event, mention and hypothesis cites `{chunk, turn, start, end}`.
- **Back to the original file:** `package.members[].uri`, `container.archives`, `where_it_is`.
- **Across stores:** each copy's `origin`. The durable anchor is `(package key, generation_id, chunk ordinal, content_hash)`.
- **Requirement on the pilot (Step 12):** each Brain document's meta carries `chunk_ordinal` and `generation_id`. The pilot runner added both on 11-11.

## 8. Person identity map

- **Observations are never rewritten.**
- **Strength order:**
  1. Matt's decision;
  2. an identifier match within the dates the person held it;
  3. a name match in the same conversation;
  4. a resolver model's proposal.
- **Current view:** the newest kept link, with Matt's decisions first.
- **Unresolved identities** show as `unresolved: <raw>`.
- **Names collide** [ruling]: three Michaels, two Jakes, two Adams, three Matts; Katrina Kinzel, Katrina Patterson and Catrina are three different people.

## 9. Episodes and hypotheses

- **The name clash:** the Brain's `episode` is one turn, but here an episode is a whole interaction.
- **Symmetric labelling:** the rows in a run must equal labels × participants. A short run is hidden.
- **Never on a person:**
  - `hypothesis` runs IN episode, OUT behavior_label.
  - No table pairs a person with a label.
- **For Matt (9.3):**
  - A (default): episode-only.
  - B: a pointer to the participation.
  - Either way, a per-person total amounts to a person label.

## 10. Moving between stages

**Context → analysis (`PromoteToAnalysis`, a Temporal workflow):**
1. Freeze the selection.
2. Upsert the stubs.
3. Copy the chunks in batches.
4. Copy the extractions: entities → mentions and proposals; facts → claims or events; Brain edges → `relates` per claim.
5. Stamp it complete.

**Analysis → evidence:**
- **Unit:** the whole package, taken from Studio plus the full context chunk set.
- **Boundary rule:** only records whose citations all lie inside the package cross over. Anything else becomes a key back to analysis.
- **Freezing:** the copy is frozen against a committed revision.
- **AI chats:** refused.
- **Checks and atomicity:** a count check, and one transaction per package.

## 11. Read queries [untested]

The adviser drafted SurrealQL for the Timeline (events by time window and person, with sources and episodes), the Graph tab (a person with accounts, `relates` in and out, events), and the Claims card (claims about a subject, with corroboration).
- Indexes: `event(occurred_start)`, `involved_in(out)`.
- Caps: 500 / 200 / 50.
- Expanding from Matt as a hub is filtered.

## 12. Open for Matt

1. Namespace: `analysis.graph` or `propria.analysis`.
2. The name of the evidence database.
3. Cards show both context and analysis, with the stage labelled.
4. How a hypothesis points at a participant: episode-only (A) or a pointer (B).
5. Per-person totals: not built.
6. Evidence custody byte hashes.
7. Where Chonkie chunks are stored in context. Answered since: `propria.platform.chunk`, per `PLATFORM-STORE-SPEC.md`.

## 13. Choices the adviser made (not Matt's)

- Own schema; the namespace default; removing the `analysis` users first.
- Same-key stubs; the `origin` object; Brain IDs as secondary.
- The chunk and account keys; turns embedded; the citation shape.
- Every table and field name, and every status vocabulary.
- The identity method order; the append-only decision log.
- One `relates` edge per claim.
- The episode definition; complete labelling runs; the label families.
- The promotion steps; the evidence rules.
- The backup and restore drill.
- The read queries, indexes and caps.
- The test list.
