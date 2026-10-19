# Automatic timeline population, conflicting accounts and relative time

Byline: Codex, 18 October 2026. Authority: direct owner clarifications at 11:05-11:06 EDT in chat `01a13a49-2627-7e40-809e-7d71d43177b6`, together with the confirmed Timesketch fork, ADR-0060/0062 and the retained graph/account model. This specifies the rebuild contract; it does not claim a live processing run or working deployment.

## Extraction populates the timeline

Timeline creation is a pipeline output, not a task the owner must reconstruct item by item. As the registered extraction tools produce events, schedule mentions, dated claims and time-linked interactions, the Go/Temporal workflow records their supported candidate/relationship products and populates the configured context timeline through the existing canonical membership, generation and Timesketch importer seams. No per-event human approval, Surreal selection or custody promotion is required to retain and view those context candidates.

People/entities become linked participants and graph records where source support exists; an entity name alone is not a dated event. Non-temporal relationships remain inspectable in the broad Neo4j graph. Event, schedule, person, entity, statement and relationship outputs stay separately typed and attributable, rather than being flattened into one generic timeline row. Preserve actual extracted timeline documents as complete created works in addition to extracting their supported event candidates.

The configured default context timeline receives newly extracted eligible time-bearing candidates automatically. Personal-history and relationship-timeline memberships keep their distinct meanings; no routing rule assumes that every narrated event was personally witnessed. Manual Add/link to timeline supplements extraction, adds missing observations and curates selected collections; it is not the only population path.

Each output family has a visible status and coverage: extracted, projection pending, populated, partial, failed or stale, with counts/locators for remaining or unplaced items. A successful entity extraction cannot conceal a failed event parser or Timesketch import. Unknown-time candidates remain visible in the event list even if they cannot yet be placed on the dated axis. Bounded batches and stable candidate/member identities make retry safe. Re-extraction creates attributable successor results and updates the affected projection without duplicating the same source/version result or erasing an owner correction.

Use separate atomic Activities for extraction, candidate persistence/membership, projection generation, Timesketch delivery and readback. Existing operational fingerprints protect generation reconciliation; they are not a formal custody treatment. PG may retain structured event/relationship candidates and projection metadata while AI-message bodies remain outside PG. Neo4j retains the broad extraction graph; Surreal remains deliberately curated.

## Conflicting recollections are a first-release priority

The same event may appear in several AI conversations, repeated retellings, documents and actual human messages, with different dates, participants, descriptions or recollections. Preserve each source account and each extractor assertion. Group probable references to the same event through supported identity/association candidates; do not collapse them merely because text is similar. Let the owner split a mistaken grouping, link another account, or leave identity unresolved.

An event is not identical to any one account of it. Retain:

- every original account's source/version/passage, speaker and stated wording;
- that account's event/date/participant/location interpretation and uncertainty;
- extraction/configuration lineage and whether the account repeats another source or has an independent origin;
- conflicting and supporting accounts and their exact field differences;
- the current working interpretation, its supporting basis, resolution status, actor/process and successor revision.

Several AI retellings of one recollection do not become several independent corroborating sources. An independently retrieved human message is its own source; determine which proposition it actually supports. A timestamp proves when the message was sent under its source basis, not automatically when a narrated event occurred. A message arranging a meeting supports a plan; a later cancellation or attendance account is a different assertion about its outcome.

Review and Timeline need a prominent **Conflicts** filter/queue, conflict counts and an expandable account comparison. Show dates, wording, sources and disputed fields side by side, with one-click original opening. Suggested matches and resolutions may assist the owner, but do not silently average dates, majority-vote repeated accounts, choose the latest retelling or overwrite alternatives. Independent per-field support can favor one date or participant while other aspects remain unresolved. No single universal truth/confidence score replaces those distinctions.

Resolution actions include keep alternatives/unresolved, use this account as the working interpretation, correct an attribution/date, link another supporting or contrary source, and split a mistaken event cluster. Record the chosen basis/source references automatically and allow an optional explanatory note. A working resolution is reversible, attributed contextual analysis; it is not a formal evidence decision. Ordinary extraction and other events continue while this event remains disputed.

The timeline displays the uncertainty/dispute rather than quietly drawing a single definitive timestamp. Disjoint alternatives remain alternatives, not an invented midpoint. Neo4j retains the account/conflict/interpretation lineage. The Surreal selection preview shows the event's current conflict state and applicable account/dependency scope; selecting an event does not silently remove its known contrary material or rewrite an interpretation as a fact. Corrections mark affected Neo4j, Timesketch and selected Surreal projections stale and reconcile each sink independently.

## Relative times and pointers are extracted, preserved and resolved transparently

Capture temporal relationships at extraction time while their source wording is available: before/after, same day, next morning, that weekend, around a month later, and references to another message/event such as a hearing. Retain the exact phrase and source span even when no exact date can be derived.

Each temporal assertion needs the existing supported equivalent of: subject account/event reference, relation, anchor/pointer identity or unresolved anchor description, offset/range and granularity where stated, applicable source/utterance clock and timezone basis, ambiguity, extractor/rule version and any derived bounds. Inspect `working.claim_temporal_edge` and `context.relative_time_anchor` contracts in ADR-0062 and actual current schemas before extending them. The historical ADR's no-projection-yet status is dated implementation history, not a prohibition on the newly required Neo4j/Timesketch projections.

A resolved anchor/date is a derived, versioned interpretation with its input constraints. Never replace or discard the original relative edge. A source-native utterance can bound a phrase like "last August"; import/index time cannot substitute for that utterance clock. Unknown anchor, missing year, ambiguous timezone and multiple possible references stay explicit. Avoid fabricating a universal midnight, a midpoint or a precise day when the source only supports a range.

Resolve consistent constraints through the bounded existing temporal tools where capable; otherwise identify the missing solver seam. Preserve chains and compute only what their supported anchors justify. Cycles, incompatible orderings, contradictory bounds and inconsistent offsets become inspectable conflicts. An anchor correction invalidates and recomputes dependent interpretations with a before/after preview, retaining prior versions and owner-reviewed choices rather than silently moving unrelated events.

Plain-language presentation is essential: for example, "The next morning after the hearing; exact hearing date unresolved," "Account A says Tuesday; Account B says Wednesday; no working date chosen," and "Date derived from this message and this anchor; open both." A Timesketch display anchor is identified as a projection choice alongside the supported range/alternatives. Undated events and unresolved pointers stay searchable and reviewable.

## Focused acceptance

A38 requires a controlled extraction to populate the context timeline automatically, including schedule candidates and linked people, with one Timesketch failure/resume and exact per-member readback. It must not require manual Add or Surreal selection for every event.

A39 uses repeated AI retellings plus independently sourced human messages with conflicting date/detail claims. Verify account grouping without false corroboration, side-by-side source opening, unresolved alternatives, split/correct/working-resolution actions and persistence/reprojection. No real case resolution is performed by this planning task.

A40 uses relative phrases, a chain with one dated anchor, ambiguous/unknown anchors, inconsistent bounds and a later corrected anchor. Verify exact phrase preservation, explainable derived intervals, conflict reporting, unplaced-item access, no invented precision and attributable dependency updates across canonical results, Neo4j and Timesketch; selected Surreal changes require their explicit curation contract.
