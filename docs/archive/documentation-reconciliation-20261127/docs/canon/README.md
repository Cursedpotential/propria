# Propria canon: index

> **DRAFT — awaiting Matt's approval; not in force.** Until Matt approves, the in-force sources are the ones named in each file's "In force today" line. Nothing here overrides them.
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_
>
> Seeded from commit `c7599488a` (plan files `VOCABULARY.md`, `IDENTITY.md`, `RELATIONSHIPS.md`, `docs/OWNER-RULES.md`: clean at that commit). `GOTCHAS.md` was read from the working tree (another session has uncommitted edits). `docs/planning/json-first-durability-20261114.md` is untracked (not in Git).

## Why this exists

**[owner 2026-11-15 15:45]** "We need to start canonical documents for vocabularies and file conventions and all of the things that need to align from beginning to end so that there's no more deviation and drift."

## Labels used in every file

| Label | Meaning |
|---|---|
| **[owner date time]** | Matt's ruling. In force. |
| **[Claude·plan]** | Proposed by Claude in the build plan (`docs/planning/intermediate-intelligence-20261113/`). Not approved. |
| **[Claude·new]** | Proposed for the first time in this draft. Not approved. |
| **OPEN** | Records disagree, or Matt has not ruled. Matt decides. |

A [Claude] label is never upgraded to [owner] without Matt's words and date. The label scheme itself is [Claude·new].

**Stage codes** (S0 detect · S1 package · S2 parse and normalize · S2b per-file metadata review · S3 chunk into Brain documents · S4 extraction · S5 midpoint review · S6 analysis · S7 evidence promotion · S8 legal work products) are the plan's stage key, `VOCABULARY.md` header; what each stage must hand the next is its §7 [Claude·plan].

## The set

| # | File | Covers |
|---|---|---|
| 1 | [vocabulary.md](vocabulary.md) | Kinds of thing, entity types, party and device fields, review states, flags, behaviour labels, retired words |
| 2 | [time.md](time.md) | The three clocks, precision, timezone, hindsight |
| 3 | [graph-labels.md](graph-labels.md) | The one edge and relationship label registry |
| 4 | [identity.md](identity.md) | Matter → tenant → container → package → conversation → Brain document → run → revision → generation |
| 5 | [format-registry.md](format-registry.md) + [format-registry.yaml](format-registry.yaml) | The one format and schema registry (data file) |
| 6 | [storage-and-files.md](storage-and-files.md) | B2 prefixes, `.propria/`, JSON-first copies, file, folder and package naming |
| 7 | [code-conventions.md](code-conventions.md) | Field naming, enums, no `self`/`me`, streaming and memory rule, language rule |
| 8 | [enforcement.md](enforcement.md) | Checks that fail on drift, the AGENTS.md pointer, and the edits other docs need on approval |

## What already claims to be canonical (inventory, 2026-11-15)

| Doc | Covers | Current? | Relation to this set |
|---|---|---|---|
| `docs/OWNER-RULES.md` | Matt's product, data and storage rulings | Yes; one stale paragraph (volumes, see `storage-and-files.md`) | Stays the ruling log; canon files cite it |
| ADR-0101 | Container, package, party, device | §1, §3, §5 superseded (OWNER-RULES 2026-11-09) | §7–9 seed `vocabulary.md` §4 |
| plan `VOCABULARY.md`, `IDENTITY.md`, `RELATIONSHIPS.md`, `GOTCHAS.md` | Target terms, crosswalk, identity, edges | Newest (2026-11-15); mostly [Claude] proposals | The seed; becomes pointers plus the crosswalk source |
| reviews A–G (`docs/reviews/2026-11-15-vocabulary-alignment/`) | What the code says today | Yes, as findings | Evidence for the crosswalk; not canon. Read in full: A (parts), G §A2–A3; B–E headings only; A2 by search; F not read |
| Probata `PROJECT_CANON.md`, `INDEX.md` | Probata architecture routing | Reconciled 2026-10-17, updated 2026-11-15 | Add a pointer |
| Probata `NAMING.md`, `CONVENTIONS.md`, `glossary.md` | Product names; code style; glossary | Partly stale (see `enforcement.md`) | Product names stay in `NAMING.md`; alignment rules move here |
| Probata `DECISION_LOG.md` | Decision history | History | Not a source |
| `scripts/check_naming.py` (two copies) | Retired product names gate | Only 2026-09 product names | Extended by `enforcement.md` E1 |
| `docs/agents/*.md` | Generated context tree | Stale in places | Fixed through its generator |
| `design-contract/`, `docs/DONORS.md` | UI tokens; donor per surface | Header read only | Outside this set |
| `modules/Consignatio/LEVEL-2-ARCHITECTURE.md`, `CASE-BIBLE-CATALOG-GUIDE.md` | Old case-vault layout; old catalog | Superseded as homes and catalog | Source-material history |
| `docs/planning/json-first-durability-20261114.md` (untracked) | JSON copies of records | Conflicts with `IDENTITY.md` and "jsonl" | Correct before commit |

## Where the canon should live (Matt picks one)

| Option | Location | For | Against |
|---|---|---|---|
| **A (default)** | `docs/canon/` at the monorepo root, this index plus one short file per topic, with data files next to them | Cross-module; one place; separate from dated plans and from owner-ruling logs | A new folder: every older doc that asserts the same facts must become a pointer |
| B | Extend `docs/OWNER-RULES.md` | Already read first | Mixes Matt's rulings with Claude proposals and tables; already 111 lines of dense rules |
| C | Promote the plan's `VOCABULARY.md`, `IDENTITY.md`, `RELATIONSHIPS.md` in place | No copy | A dated build-plan folder is not a permanent home; the plan's other files are history once built |
| D | Probata `docs/PROJECT_CANON.md`, `NAMING.md`, `CONVENTIONS.md` | Existing "canon" names | Module-scoped; Container Studio, Advocatio and the engine are outside Probata |

One place per fact: when Matt approves option A, each fact here is deleted from the older doc and replaced by a pointer (list in [enforcement.md](enforcement.md)). Until then this draft is a copy, and the older docs win.
