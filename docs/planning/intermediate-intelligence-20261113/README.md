# Intermediate intelligence: build kit

> _Byline: Claude Code · Opus 5.5 · 2026-11-15. Rebuilt in full on Matt's order of 14:46 ("Start at the top… recreate our plan according to the App Planning & Handoff skill. And let's get moving."). The 2026-11-13/14 kit is in Git history._

**Read first:** [BUILD_GUIDE.md](BUILD_GUIDE.md), then [REEVALUATION-20261115.md](REEVALUATION-20261115.md), which records every owner decision and correction with its date.

## What is true today (verified receipts)

- One `chatgpt` package went through the existing transport: 225 canonical records, 4 conversations, 217 messages and 61 exact created-work revisions, all independently compared. See [LIVE-READBACK-20261114.md](LIVE-READBACK-20261114.md), [FIRST-PACKAGE.md](FIRST-PACKAGE.md) and [EXECUTION-20261114.md](EXECUTION-20261114.md). These receipts are kept unchanged.
- **No extraction has run:** zero model calls. The Brain tenant `context` holds no documents or facts from this package (A2, 2026-11-15).
- `docs/planning/brain-consolidation-plan-20261114.md` claims "implementation complete". That is false: its Brain calls are stubs, and the Python file it names does not exist.

## The kit

| File | What it holds |
|---|---|
| [BUILD_GUIDE.md](BUILD_GUIDE.md) | One paragraph and the architecture diagram |
| [STACK.md](STACK.md) | Components, versions, rejected alternatives |
| [SPLIT.md](SPLIT.md) | Frontend/backend contract and synchronization points |
| [VOCABULARY.md](VOCABULARY.md) | The one target vocabulary: kinds, three clocks, people, graph labels, review states, behaviour labels |
| [IDENTITY.md](IDENTITY.md) | Matter, tenant, container, package, document, run and revision, verified once |
| [RELATIONSHIPS.md](RELATIONSHIPS.md) | Every required relationship and where it lives |
| [WORK-PRODUCTS.md](WORK-PRODUCTS.md) | What each of the eight products must answer, show and do |
| [CAPABILITY-MAP.md](CAPABILITY-MAP.md) | The 110 capabilities as 26 operations |
| [GOTCHAS.md](GOTCHAS.md) | Ranked traps with files |
| [PHASES.backend.md](PHASES.backend.md), [PHASES.frontend.md](PHASES.frontend.md) | B0–B13 and F0–F4, each with a hard exit |
| [PROMPTS.backend.md](PROMPTS.backend.md), [PROMPTS.frontend.md](PROMPTS.frontend.md) | Ready briefs per phase |
| [ACCEPTANCE.md](ACCEPTANCE.md) | Action sequences with before/after state |
| [GAPS.md](GAPS.md) | Open gaps and owner questions, with defaults |
| [TOOL-CATALOG.md](TOOL-CATALOG.md) | Services, credentials, tools |
| [INTEGRATION-DELTA.md](INTEGRATION-DELTA.md) | What changes in each module |
| [PIPELINE.md](PIPELINE.md), [RECONCILIATION.md](RECONCILIATION.md) | Stage ownership; owner rulings against existing code |
| [TASKS.md](TASKS.md), [IMPLEMENTATION.md](IMPLEMENTATION.md) | Task status; what the 2026-11-14 code is and how it is now used |

Evidence base: `docs/reviews/2026-11-15-vocabulary-alignment/`, which holds reviews A, A2, B, C, D and E, and F (Codex's self-review). The external proposals are in `docs/transcripts/2026-11-13-external-model-*.md`.

The input ZIP's SHA-256 is `fb6183261d7b65eb4d8b45043b97d65923f34028575fd731ec1a88d2dafeae9c`. It is design input, not owner rulings.
