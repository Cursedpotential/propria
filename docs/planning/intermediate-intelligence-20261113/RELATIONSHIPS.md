# Relationship mapping

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ Every relationship the eight work products need, with where it lives.
>
> **Rule [Claude].** The Brain holds a relationship when its edge or fact can carry it, after Brain changes 1–4: spans, qualifiers in `objectMeta`, the review hold, and corrections that survive. Otherwise the Brain holds a fact pointing to a **full record** in namespace `propria`, database `platform` (`meta.record_ref`, with a JSONL copy in the case vault), and the full record holds the typed fields. No relationship is dropped or flattened into a passage string; that was the fault in `brain_adapter.py:133`, which always sent `relations: []`.
>
> Columns:
> - **Rev:** every reference pins an exact revision.
> - **Time:** which clock from `VOCABULARY.md` §2 applies.
> - **Review:** the state from §5.
> - **Names:** every name is in the `VOCABULARY.md` §4 registry.
> - **Package graph:** packages and their members are not in this content graph. Package-to-package links (by fingerprint or template) form a separate package graph **[owner 2026-11-15 09:37, OpenCode e24f]**.

| Relationship | Endpoints and direction | Source support | Time meaning | Review | Lives in | Stage |
|---|---|---|---|---|---|---|
| **said_by** | claim → person | exact span of the turn | claim `occurred_at` = when said | proposed → held → approved | Brain edge | S4 |
| **describes** | claim → event | the claim's span | event `occurred_at` (may be unknown or a range) | held | Brain edge plus fact qualifiers | S4 |
| **recollects** | person → event, as a recollection claim | span; hedge in `objectMeta` | remembered at (claim `occurred_at`) vs event time | held | Brain fact (`recollects`) | S4 |
| **participated_in** | person → event | span | event time | held | Brain edge | S4 |
| **occurred_before** | event → event | the spans that order them, or a stated relation | event clocks | held | Brain edge | S4 / S6 |
| **same_event_as / related_event / split** | event ↔ event (proposal) | match evidence and conflict evidence | both events' clocks | Matt decides; reversible | full record (event reconciliation); Brain merge log for the applied identity | S6 |
| **supports / contradicts / qualifies / context_for / repeats** | source → one exact claim or event | the source span, an evaluated question, independence, origin chain | the support is judged as of a stated horizon (`discovered_at` filter) | held → approved | full record (`support_link`) plus Brain `memory_support` edge pointing to it | S6 |
| **episode_member** | turn / claim → episode | turn range | episode span | automatic; Matt can correct | Brain document `meta` plus a full episode record | S3 |
| **exhibits_pattern** | episode set → `ep_*` hypothesis | quoted spans, counter-readings, comparison episodes, contrary episodes | episode clocks | `held` (shown as "hypothesis") until Matt reviews | Brain facts (`ep_*`) plus a full pattern record at S6 | S4 / S6 |
| **condition_of** | condition → strategy | the condition's source span | applicability time | state is satisfied, unsatisfied, unknown or disputed; unknown and disputed are kept | full record | S4 recovers / S6 evaluates |
| **decides / defers / rejects** | decision → exact strategy revision | the decision's span, its scope, explicit or ambiguous | when decided | ambiguous stays unresolved | full record; Brain fact points to it | S4 / S6 |
| **draft_of / branch_of** | draft revision → work; revision → parent revision | the exact text span | drafted at | status latest / approved / sent / filed kept separate | full record (created work) | S3 |
| **depends_on** | any analysis record → its input revisions | input manifest | as of the input snapshot | — | full record (dependency index) | S6 |
| **reported_to** (information path) | person → person, about a claim | the message that transmits it, never later agreement | when transmitted | held | Brain edge | S4 / S6 |
| **holder_of** | person → device or account | package metadata | acquisition time | Matt approves at S2b | full record (package) plus Brain entity | S1 / S2b |
| **custodian_of** | person or organization → record type | source or lead | applicability | held | full record (lead) | S6 |
| **governs** (order → obligation → event) | order clause → obligation → parenting-time event | the order's text span | the order's effective period | Matt approves | full records (order, obligation) plus Brain facts (`legal` pack, to extend) | S2 / S4 / S6 |
| **promoted_as** | primary source → evidence item | the original file and its hash | `recorded_at` of the promotion | Matt only | evidence namespace | S7 |
| **testifies_to** | person → claim / exhibit foundation | the person's own knowledge basis | — | Matt only | full record (to design in B12) | S6 / S8 |

**Proposition identity [Claude].**

- Two claims make the same proposition only when Matt approves the identity at S5 or S6, after the full-record proposal. Similar wording alone is not enough.
- Each telling keeps its own claim record: "the fortieth telling is as important as the first" **[owner 2026-08-30]**.
- Repeated retellings by one narrator are one origin. `repeats` is never support.
