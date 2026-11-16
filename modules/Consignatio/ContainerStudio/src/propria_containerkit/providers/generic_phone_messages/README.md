# generic_phone_messages

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; full text at the top of the
> monorepo's `docs/OWNER-RULES.md`). A detector reads a file, fingerprints it, says what it is and recommends a
> package, then it stops. It never splits a file, never extracts members, never stores normalized messages, parsed
> text or chunks. A package keeps its files, folders, ZIPs and folder structure together, exactly as they arrived.
> One source file or one export is one package, never one per thread, contact, conversation or message.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5, detector 1.1.0)._

Native detector: `propria_containerkit.detectors.phone:PhoneDetector`.

- **One package per number-named export set**: `+<number>.zip`, `.txt`, `.pdf` and the `+<number> - Name/`
  folder, every file whole (unrecognized files ride along as `companion`).
- The number comes from file and folder names. The transcript text is never read. The ZIP's central directory is
  opened only to confirm the archive and count its entries; entries are never members.
- Package kind: `human_conversation`.

It emits reviewable candidates. It never modifies originals or auto-approves rules.
