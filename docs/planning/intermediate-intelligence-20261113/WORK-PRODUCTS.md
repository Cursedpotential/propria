# The eight living work products: what each one must do

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ The eight homes were chosen by Matt; the specifications below are **[Claude]** proposals.
>
> A work product is a **view over stored records and relationships**: Brain facts and edges plus full records (`RELATIONSHIPS.md`). It is not a bucket of record types.
>
> Shared rules:
> - Every row shows its kind label (`claim`, `recollection`, `event`, `primary_source`, `ai_context`, `needs_testimony`), its stage (context, analysis or evidence) and its review state.
> - Every row opens the exact source.
> - No view needs a model to render.
> - **"All eight names appear" is not an acceptance test.**

## WP1 Evidence and Assertion Ledger

- **Answers:** who said what, when, how they knew it, and what supports or contradicts it.
- **Rows:** claims and recollections. Columns: speaker (named), exact words, `occurred_at` (when said), knowledge basis (firsthand, reported, inferred, unknown), stance (affirmed, denied, qualified, uncertain), hedge, kind label, support and contradiction counts, relevance, review state.
- **Relationships:** said_by, describes, supports / contradicts / repeats, origin chain.
- **Actions:**
  - Approve or correct the speaker, words, stance and hedge.
  - Set the relevance flag.
  - Open the source.
  - Filter by speaker, kind and stage.
  - Apply the hindsight filter (a `discovered_at` horizon).
- **Updates:** a new source adds rows; a correction updates the row in place, keeps history and flags dependants (`depends_on`).
- **Acceptance example:**
  - Before: one turn where Matt says "I think she cancelled because of the hearing."
  - After extraction: one claim, speaker Matt, stance uncertain, hedge "I think", kind `claim`, stage context.
  - After Matt approves it: review state `approved`, unchanged by a re-extraction.

## WP2 Master Chronology and Event Dossiers

- **Answers:** what happened, in what order, according to whom, and where the accounts disagree.
- **Rows:** events. Columns: description, `occurred_at` with precision and relative anchor, participants, place, the accounts describing it, disputed attributes, identity state (proposed, same, related, split).
- **Relationships:** describes, participated_in, occurred_before, same_event_as.
- **Actions:**
  - Merge or split proposals; both are reversible.
  - Correct a date and its anchor.
  - Open each account side by side (the Conflicts queue).
- **Updates:** a corrected anchor visibly moves every event that depends on it.
- **Acceptance example:**
  - Two accounts of the June 17 exchange: one says it was cancelled, one says it happened two hours late. They stay as two claims on one event with a disputed outcome.
  - A third, similar Friday exchange stays a separate event, because no identity evidence links it.

## WP3 People, Witnesses and Knowledge

- **Answers:** who each person is, what they personally know, what they only heard, who told whom, who holds which records, and what each knew at a given time.
- **Columns:** named person, aliases and raw identifiers, `unresolved: <raw id>` placeholders, device holder of which packages, firsthand vs reported claims, reporting chains, custodian of what, and knowledge at a horizon (`discovered_at` filter).
- **Relationships:** said_by, reported_to, holder_of, custodian_of, testifies_to (phase B12).
- **Actions:**
  - Merge or split identities (reversible, logged).
  - Resolve a placeholder.
  - Flag a person as a witness.
- **Updates:** resolving a placeholder relabels every message from that identifier.
- **Acceptance example:**
  - An unknown number becomes `unresolved: +1810…`. Matt names it.
  - All of that number's messages show the person, with the raw identifier kept.
  - A claim Katrina Kinzel reported from a third person shows a reporting chain of length 2.

## WP4 Parenting Time and Court Orders

- **Answers:** what each operative order requires, from when to when, with which exceptions, and how each scheduled time actually went.
- **Rows:** orders, obligations and parenting-time occurrences.
  - Order columns: court, date, effective period, superseded by.
  - Obligation columns: clause text, responsible party, conditions, exceptions.
  - Occurrence columns: scheduled, requested, offered, exercised, made-up or missed, each with its source.
- **Relationships:** governs (order → obligation → occurrence), describes, supports / contradicts.
- **Actions:**
  - Approve the extracted order terms.
  - Link an occurrence to its clause.
  - Correct a state.
- **Updates:** a new order supersedes the clauses it replaces without deleting history.
- **Acceptance example:**
  - One order PDF yields its clauses.
  - A message thread yields one scheduled exchange.
  - The view shows the exchange as scheduled, then cancelled, with both messages, under the right clause.
  - Needs: an order extractor and the `legal` pack extended (phase B12). The new view does not use the topic-tag filter in `views.py`; what happens to `views.py` is Matt's call (GAPS Q11).

## WP5 Issues, Allegations and Proof

- **Answers:** for each issue (for example each MCL 722.23 factor), what is alleged, what the response is, what supports or contradicts it, what is missing and what is adverse.
- **Columns:** issue, allegation (a claim with stance), response (a claim), support and contradiction with independence, gaps, adverse items, candidate contradictions.
- **Relationships:** describes, supports / contradicts, an issue link.
- **Actions:**
  - Link a claim to an issue.
  - Approve or reject a proposed contradiction.
  - Flag an item as adverse.
- **Updates:** new support re-scores the issue's open gaps.
- **Acceptance example:** a filing claim "Parent A declined the visit" sits beside the contemporaneous request for make-up time as a proposed contradiction. It is not labelled a lie.

## WP6 Investigation and Discovery Plan

- **Answers:** what is unknown, what would settle it, who holds it, and how to get it.
- **Columns:** question, the claim or event it would settle, the discriminating outcome, likely custodian, acquisition route, closure basis, state.
- **Relationships:** custodian_of; question → target.
- **Actions:** open, close or block a question. Closing records the source that settled it.
- **Updates:** a new source that answers a question proposes closure; Matt confirms.
- **Acceptance example:** "Did the June 17 exchange happen?" closes when the later message arrives, and links it.

## WP7 Case Strategy

- **Answers:** every theory and strategy over two years, with its conditions, assessments and decisions, and every draft branch.
- **Columns:** theory or strategy, assumptions, support and contrary items, conditions (satisfied, unsatisfied, unknown or disputed, all kept), assessments (conflicting ones kept), decisions (select, defer or reject, scoped to an exact revision), draft branches with ancestry. Lifecycle and viability are independent of each other.
- **Relationships:** condition_of, decides / defers, draft_of / branch_of, depends_on.
- **Actions:**
  - Approve a recovered strategy.
  - Record a decision.
  - Compare branches.
- **Updates:** a source correction flags every dependent strategy and draft, including drafts in other publications.
- **Acceptance example:** see `ACCEPTANCE.md` A2–A5.

## WP8 Litigation and Hearing Package

- **Answers:** for a stated purpose, which promoted primary sources prove each point, and what testimony and foundation each needs.
- **Columns:** point, promoted exhibit (primary source only), the testimony needed (who, and what from their own knowledge), foundation, readiness.
- **Relationships:** promoted_as, testifies_to, supports.
- **Actions:**
  - Select items for a purpose.
  - Assign testimony.
  - Release.
- **Updates:** an issued package is never rewritten. A correction makes a new revision.
- **Acceptance example:** an AI-chat recollection cannot be added as an exhibit. The system offers the matching original message instead, and Matt's own testimony to the event.
