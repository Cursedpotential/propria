**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Backend scaffold instructions

This is inert integration material, not the runtime. The owner authorized scaffold and handoff, not production execution. Existing root/module instructions still govern.

- Implement only the assigned phase after reading EXECUTION-MAP.md and GOTCHAS.md.
- Use existing detectors and parsers; preserve source versions, occurrences, branches, and exact pointers.
- Never use path identity as lasting identity (S1); reconcile retries and commits (S2/S3).
- Stream and report coverage (A4); preserve unresolved attachments (A5).
- No evidence processing, new global context gate, silent dependency downgrade, permanent deletion, or host lifecycle action.
- New APIs/Activities/workflows need docstrings/comments describing inputs, outputs, side effects, and selection purpose.
- E: is the development/cache/temp location. No silent C: dependency cache fallback.

Kit checks: python -B scripts/validate_kit.py and python -B scaffold/backend/preview_existing_detector.py from kit root. Runtime checks are phase-specific in PROMPTS.backend.md. Do not replace those readback criteria with these kit checks.
