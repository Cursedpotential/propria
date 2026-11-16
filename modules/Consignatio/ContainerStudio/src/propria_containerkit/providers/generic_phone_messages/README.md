# generic_phone_messages

> **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of the monorepo's `docs/OWNER-RULES.md`).**
> 1. **Never split a file**: one file is never cut into several packages or turned into many files.
> 2. **Dependent files stay with their file**: a package is a file plus the files and folders that depend on it.
>
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5, detector 1.1.0; rule text S5b)._

Native detector: `propria_containerkit.detectors.phone:PhoneDetector`.

- **One package per number-named export set** (one interconnected set of dependent files for one conversation): `+<number>.zip`, `.txt`, `.pdf` and the `+<number> - Name/`
  folder, every file whole (unrecognized files ride along as `companion`).
- The number comes from file and folder names. The transcript text is never read. The ZIP's central directory is
  opened only to confirm the archive and count its entries; entries are never members.
- Package kind: `human_conversation`.

It emits reviewable candidates. It never modifies originals or auto-approves rules.
