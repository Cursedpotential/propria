# Archived code snippets

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ Asked for by Matt on 2026-11-15 at 17:00: "a document or a file that's got old archived code snippets put it there."

This file holds code that has been removed from Propria, so it can be read or brought back without digging through Git.

**How it works**
- Before any code is removed, it is copied in here first, and only then deleted.
- One entry per removed workflow, Activity group, binary or file.
- Nothing here runs or compiles. To bring something back, copy it out into the module again.
- Git history keeps the full files too. Each entry names the last commit that still had the code.

**Where removals come from:** `docs/planning/intermediate-intelligence-20261113/REEVALUATION-20261115.md` §5d (Matt's 16:59 ruling) and `E1-ENGINE-DESIGN.md` §4. Removals happen during the E1 build.

## Index

| Entry | Was at | Group | Removed (date, commit) | Last commit with it |
|---|---|---|---|---|
| _none yet_ | | | | |

## Entry format

Copy this block for each removal:

````markdown
### <registered name or file>

- **Was at:** `<path>:<lines>`
- **Group:** old ingest / retired / maintenance (removed)
- **What it did:** <one sentence>
- **Why removed:** <Matt's ruling, with date>
- **Removed in:** `<commit>` on <date>. **Last commit with it:** `<commit>`.
- **Depended on:** <Activities, tables, settings it used>

```go
// the removed code, unchanged
```
````

## Entries

_None yet._
