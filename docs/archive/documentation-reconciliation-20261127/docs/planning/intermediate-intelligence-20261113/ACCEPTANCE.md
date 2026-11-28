# Acceptance cases: action sequences with before/after state

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ These are written as sequences, as review F (Codex self-review, points 8 and 2) required.
>
> - Each runs on real data in the live system.
> - Seeded test rows, where a case needs them, are labelled as test rows and purged afterwards.
> - "Phase" names the first phase where the case can pass.

## A1. A hedged recollection survives as a claim, not an event (B10)

1. **Before:** a turn by Matt: "I remember waiting almost an hour at the exchange, maybe in June."
2. Run extraction (B9).
   - Expect a **recollection** candidate: speaker Matt, hedge "maybe", the duration "almost an hour" kept as said (not 60 minutes), remembered at = the turn's `occurred_at`.
   - Expect a linked **event** candidate with `occurred_at` precision `month` or `relative`, review state `held`.
3. Matt ticks the recollection and leaves the event unticked.
4. **After:** the recollection is `approved`. The event is still `held`. No fact says the wait happened.

## A2. A continuing idea across chats, with a distinct alternative kept (B12)

1. **Before:** three AI-chat conversations, months apart, discuss the same make-up-time strategy. A fourth proposes a different relief.
2. Run extraction.
   - Expect three strategy claims proposed as one continuing idea (a proposition-identity proposal).
   - Expect the fourth as a separate strategy.
3. Matt approves the identity for the three.
4. **After:** one strategy with three linked tellings, each keeping its own words and date. The alternative is still separate and its lifecycle unchanged.

## A3. Conflicting assessments and unknown or disputed conditions are kept (B10)

1. **Before:** chat X assesses the strategy "strong". Chat Y assesses it "weak, depends on the school records". The condition "school records show absences" has no source.
2. **After extraction:** two assessments are both present. The condition's state is `unknown`, not dropped and not defaulted.
3. Matt sets the condition to `disputed`.
4. **After:** both assessments remain, and the condition is `disputed`.

## A4. An explicit deferral survives re-extraction (B12)

1. **Before:** a turn: "Let's hold off on filing that motion until after the hearing."
2. **After extraction:** a decision `defer`, scoped to the exact strategy revision. Matt approves it.
3. Upgrade the ai_chat pack and force a Brain reindex.
4. **After:** the deferral is still `approved`, still scoped to the same revision. No duplicate decision is created.

## A5. Two draft branches recovered with ancestry, and a correction finds the affected draft (B12)

1. **Before:** a motion drafted in one conversation, revised in a second, and branched into a different version in a third.
2. **After processing:** three exact revisions, `branch_of` and `draft_of` ancestry, and each text reopens byte-identical.
3. Matt corrects the date of a source the third draft relied on (in another publication).
4. **After:** the change-impact traversal lists the third draft as affected, by its exact revision. No issued revision is rewritten.

## A6. Matt's correction survives a Brain reindex (B10)

1. **Before:** a claim candidate with speaker `unresolved: +1810…`.
2. Matt corrects the speaker to a named person and approves.
3. Force a reindex of that Brain document.
4. **After:** the fact shows the named person, with Matt's correction recorded as his and the original raw identifier kept. The new candidate from the reindex does not replace it.

## A7. Statement-made support is not event support, and retellings are one origin (B12)

1. **Before:** a filing states "Parent A voluntarily declined the visit". Three later AI chats retell Matt's account that he asked for make-up time.
2. **After analysis:**
   - the filing supports "the statement was made";
   - it gives no support to "Parent A declined";
   - the three retellings count as one origin, not three supports;
   - the contemporaneous request message `contradicts` the filing's characterisation.

## A8. An AI chat can never be promoted (B13)

1. Try to promote an AI-chat recollection to evidence.
2. **After:** refused. The system offers the matching original message, if found, and labels the item `needs_testimony`.

## A9. The hindsight filter (B11)

1. **Before:** a claim dated 2024-03 that Matt discovered in 2025-01, according to the `discovered_at` he approved in B5.
2. Query WP1 with horizon 2024-12-31.
3. **After:** the claim is absent. With horizon 2025-02-01 it is present. No walk, session or memory state is involved.
