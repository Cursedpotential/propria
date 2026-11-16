# generic_unknown

> **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of the monorepo's `docs/OWNER-RULES.md`).**
> 1. **Never split a file**: one file is never cut into several packages or turned into many files.
> 2. **Dependent files stay with their file**: a package is a file plus the files and folders that depend on it.
>
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval.

> _Byline: rule text, Claude Code · Opus 5.5 · 2026-11-16 (tasks S5, S5b)._

Native detector: `propria_containerkit.detectors.unknown:UnknownDetector`.

Package kinds: none. Strategy: never_classify_without_review. It reports the count of unrecognized files.

It emits reviewable candidates. It never modifies originals or auto-approves rules.
