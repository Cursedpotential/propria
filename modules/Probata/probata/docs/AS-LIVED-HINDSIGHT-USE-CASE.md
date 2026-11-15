---
title: "Hindsight and time labels: owner rule"
status: owner-rule
approved_on: 2026-11-15
supersedes: "the 2026-10-17 as-lived/hindsight/foreshadowing write-up (in Git history), which described agent walks"
scope: "time labels, graph labels and the hindsight flag on every Propria record"
implementation_status: "rule only; no claim that the labels are complete or correct today"
---

# Hindsight and time labels

> _Byline: Claude Code · Opus 5.5 · 2026-11-15, rewritten on Matt's order of 14:26–14:27 EST. The 2026-10-17 version is in Git history and no longer applies._

## The rule

**[owner 2026-11-15 14:26]** "Get rid of references to the walk situation through the walk process or the walk steps. The as-liv walks because it keeps fucking up the agents get fucking rid of it. We have a Tri temporal system that will allow us to run agents. With or without hindsight, based on a query filter, that's fucking it."

**[owner 2026-11-15 14:27]** "The only thing that needs to happen is proper Tri temporal fucking labeling. Accurately. And fucking proper graph labels."

- There are no walks, no as-lived walk process, no walk steps, no walk mode and no walk memory. Do not design or build any.
- Running an agent "with hindsight" or "without hindsight" is a query filter over the time labels. Nothing more.
- What the work needs is accurate time labels on every record and accurate graph labels.
- **The mode is horizon delta [owner 2026-11-15 14:28]**: "Horizon Delta I. Believe is the the correct mode that we are looking for."
  - It is a query-time analysis that compares what was knowable at a point in time with what is known now. The difference is the result.
  - It is described in `../AGENTS.md`, section "The horizon-delta analysis agent". That section is downstream of intake and owes intake nothing but proper dates.

## The hindsight flag

**[owner 2026-11-15 14:26]** "The hindsight flag is just so that down the road. Or an agent or a filter or fucking Duck DB, or what the fuck ever can pull. All of the situations that it happened to looked at at some point like, oh hey, you know what? That's a fucking thing for down the road and get it to fuck together."

- It is a quick saved flag on an item or passage, with an optional note.
- Later, any agent, filter or DuckDB query can pull together everything carrying it.
- The original source is never changed by the flag.

## What accurate time labelling means

- **[owner 2026-11-09]** The model is tri-temporal, "classified by when a thing was discovered. 'When it became known' and 'when it was discovered' are the same thing."
- **[code, 2026-11-15 review]** Today `occurred_at` carries when it happened.
  - The existing `knowledge_time` is stamped at ingest, so it is the recorded clock, not when the thing became known.
  - `disclosure_tier` is a category, not a clock.
  - The Brain's `knownAt` is its own record clock.
  - The proposed names and fixes for the three clocks are in `docs/planning/intermediate-intelligence-20261113/VOCABULARY.md`, awaiting Matt's approval (phase B2).
- **[owner 2026-11-15 14:21]** Proposed dates come from the file's creation date and the source's own dates, and Matt validates or changes them per file.
- Keep a plan apart from its outcome. "We are meeting next Friday" is known the day it was said; a later cancellation is known when that later message arrives.
- Unknown dates stay unknown. Never fill them with an import or processing time.

## What the review card can record

These come from **[owner 2026-10-17]** and are still wanted: observations, possible graph edges, schedule and event mentions, timeline additions or corrections, relationship significance and the hindsight flag. Each one keeps its source and can stay a possibility; nothing has to be declared a fact to be saved.
