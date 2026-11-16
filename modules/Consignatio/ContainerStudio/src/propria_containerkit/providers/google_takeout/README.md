# google_takeout

> **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of the monorepo's `docs/OWNER-RULES.md`).**
> 1. **Never split a file**: one file is never cut into several packages or turned into many files.
> 2. **Dependent files stay with their file**: a package is a file plus the files and folders that depend on it.
>
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (S5: no zip:/ pointers; S5b: one package per part or product
> folder, detector 3.0.0)._

Native detector: `propria_containerkit.detectors.takeout:TakeoutDetector`.

- **The parts of one Takeout are stitched into one candidate container** (owner 2026-09-20: stitch the parts, no
  byte-joining): every `takeout-<stamp>-<job>-NNN.zip|tgz` part of the series, wherever each sits.
- **Each ZIP or TGZ part is ONE package, the whole part.** A ZIP is a file: it is never cut up, extracted or pointed
  into (no `zip:/` members). The Google products inside a ZIP are named from its central directory (names only) as
  package metadata (`identity.products`); the container lists all of them (`metadata.takeout_products`).
- **An extracted tree** (a `Takeout/` folder, a copy-named `Takeout (1)/`, or a scan from inside it) gives one
  package per product folder (`<product>/` with everything under it); a loose file such as `archive_browser.html` is
  its own package.
- Package names (`group_key`) are one folder or file name, never a path; the path is in `identity`.
- `archive_browser.html` is checked against the observed names (`takeout_export_index_unresolved`) and gives the
  account e-mail signals.
- Package kinds: `service_collection` (parts and product folders), `unresolved` (loose files).
- The same boundaries serve catalog-only discovery (`takeout.boundaries`); there, parts carry no product names
  because no bytes are read.

It emits reviewable candidates. It never modifies originals or auto-approves rules.
