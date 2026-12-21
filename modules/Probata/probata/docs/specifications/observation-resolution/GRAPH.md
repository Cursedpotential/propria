# Graph architecture decision brief

**Recommendation for research review · 21 December 2026 · Codex**

## One connected history with several views

Keep a single logical graph for information the same person is authorized to explore together. Use the existing shared identity authority, typed records and relationships. Workbench should retrieve a focused subgraph for each question. A person, an event and a disclosure each need their own stable identity. A different way of looking at them should not create a second owner of those records.

The [project graph design](../analysis-graph.md) places adopted-source indexing, Reference and Analysis in distinct tables in the shared database. Keep that design as the baseline. Verify the deployed layout and older schema streams before implementation. Original exports stay in their existing source system. Workbench follows revision-pinned references to them. Operational receipts, workflow execution, restricted source bytes and derived search indexes have their existing owners. There is no proposal to move all data into one database.

## A traversal the design must support

```text
Mention A ── reviewed alias ─┐
Mention B ── reviewed alias ─┴── Person P
                                    │ participant, role, source
                                    ▼
Source 1 ← Account 1 ── describes ─ Event E ── part of ── Episode
Source 2 ← Account 2 ── describes ───┤
Source 3 ← Account 3 ── describes ───┤
Source 4 ← Account 4 ── describes ───┤
Source 5 ← Account 5 ── describes ───┘
                 │
       details, times, sentiment,
       prompting context, revisions
```

The drawing shows a possible reviewed outcome. Before review, a proposed match cannot assert participation. A person mentioned while discussing an incident could be a reporter, witness, participant or someone discussed in passing. Keep those meanings distinct. Where the source supports only a mention, retain only that mention. An account may also describe other events.

**Count the correct thing.** In this illustration there is one resolved event, five accounts and two name references. The number of independent sources is unknown until provenance is assessed. Searching for either confirmed alias within scope should open the same person. Opening the event should reveal all five accounts, even where wording contradicts. Undoing a mistaken alias resolution must preserve the event and accounts and flag any dependent participation claim for review.

## What belongs together

| Concern | Authority or representation | What to avoid |
|---|---|---|
| Original words | Source owner, immutable occurrence coordinates and revision-safe reopening | Copying the transcript into each view or losing its branch |
| People, aliases, identifiers and places | Reference records with stable IDs and scoped identity decisions | New canonical nodes per spelling, source type, extraction run or year |
| Accounts and observations | Source-linked typed records with their own revisions and statuses | Collapsing disclosures into one current summary |
| Events and participants | Stable event IDs, reviewed roles, hierarchies and competing attributes supported by cited accounts | Inferring participation from mere mention or merging similar occurrences by score alone |
| Pending comparisons | Proposals with dependencies, competing targets, evidence, contrary details and review history | Letting an unreviewed candidate behave as an established relationship |
| Search and summaries | Replaceable lexical, vector, temporal or graph projections keyed to exact record revisions | Letting an index mint identities or own merge history |

Make a relationship independently addressable when it can be disputed, cited, dated, reviewed or reversed. An attributed participation claim may require a record with its own evidence and history. A simple stable reference may need only a typed link. Choose the physical representation using [the schema contract](../../contracts/analysis-schema.md) and real queries. Avoid creating an additional node for every scalar or all pairwise links between accounts. Five accounts can connect to one event with five membership relationships. Add account-to-account links only for meaningful changes such as a specific clarification.

## What the owner sees

| Starting question | Focused view | Scope and exclusions |
|---|---|---|
| What is connected to this person? | Identity, aliases, dated roles, reviewed events and associated accounts | Show possible matches in a separate review section. Keep namesakes separate. |
| What happened around this incident? | Event, participants by role, related occurrences and competing accounts | Distinguish an episode, its components, recurring instances and proposed actions. |
| How did my account develop? | Disclosures ordered by statement time with changed spans, emotion, prompts and later knowledge | Group repeated details visually while keeping each occurrence one click away. |
| What could I have known then? | Time-filtered history for the specified person, with occurrence and knowledge time visible together | Exclude unsupported later knowledge and explain uncertainty or missing dates. |
| Why does the system think these belong together? | Side-by-side sources, shared signals, conflicts, dependency paths, match rationale and decision history | Keep recommendations separate from confirmed links. |
| Which details still need support? | Leads, missing records, partial checks and independent versus dependent material | Distinguish support for a statement having been made from support for its contents. |

Begin from a selected record, relationship types, date scope, review status and user permissions. Expand neighbors on demand. Page large sets, show counts and expose omitted or unresolved material. Enforce access on the server for nodes, edges, source previews, search hits, aggregates, exports and cached results. Apply the same scope to every hop. UI filters do not provide isolation.

## When separate graphs make sense

| Option | Strength | Cost and decision |
|---|---|---|
| One typed logical graph, focused views | Shared identities and direct traversal across sources. One review history. | Recommended baseline. Requires strong type, revision, permission and traversal rules. |
| Independent graphs for AI chats, SMS, mail or years | Independent loading and local tuning | Duplicates resolution work and makes cross-source questions depend on synchronization. Avoid as independent authorities for this use case. |
| Derived subgraphs, snapshots or analytic projections | Fast bounded queries, reproducible past reports and safe experiments | Useful when measured. Carry source IDs, revision, access scope, build time and invalidation rules. Rebuild from authoritative records. |
| Physically isolated graphs | Independent access, retention, export, deletion, backup or residency boundaries | Use when isolation is required or measured capacity constraints cannot be solved within the existing layout. Cross-boundary linking needs explicit authority. |

A new case or collection may warrant a scoped view or genuine isolation. Decide from access, purpose and retention obligations. A shared identity must never disclose a restricted matter through names, existence, counts, suggestions or inferred connections. If security domains cannot share an identity authority, separate them and require explicit authorized crosswalks. Do not introduce a universal cross-client identity graph.

## Research and release test

Compare the baseline against isolated source graphs and a derived read model on identical authorized queries. Measure candidate recall, false merges and splits, fan-out, latency distributions, update and invalidation lag, storage amplification, operator burden, undo fidelity and unauthorized disclosure. Include a high-degree person, repeated episodes, a scoped alias collision, one old report and a corrected identity. Prove that all views converge on the same stable records after a reviewed merge, split and reversal. Verify that users without access cannot discover linked records through any view. Do not choose a database split solely from node count.

## Technical sources and limits

- [SurrealDB relationship documentation](https://surrealdb.com/docs/reference/query-language/statements/relate) describes record-to-record edges and traversal. [Table definitions](https://surrealdb.com/docs/reference/query-language/statements/define/table) describe schema, view and permission mechanisms. Validate exact behavior with the deployed version and nonprivileged application identities.
- [SurrealDB tenancy and isolation options](https://surrealdb.com/docs/learn/schema-management/multi-tenancy/namespace-and-database-architecture) distinguish database, namespace and instance boundaries. These are physical and administrative choices separate from Workbench views.
- [W3C PROV-DM](https://www.w3.org/TR/prov-dm/) supplies concepts for derivation, attribution and revision. Use it to compare provenance options. No adoption of a new graph format is assumed.

These sources inform the recommendation. They do not validate the current deployment or establish that this design is the fastest option.
