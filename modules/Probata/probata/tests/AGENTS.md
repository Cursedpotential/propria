# tests - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Tests describe the load-bearing contract: success shape, failure behavior, ordering, lineage, authority boundaries and fail-closed behavior.
- Use `uv run` for Python checks. A unit test is a fast validation layer, not production proof.
- Live integration tests are required before calling an integrated capability done, but only a dated receipt proves the exact environment and interaction exercised.
- Root and legacy Workbench test suites may have conflicting `tests.conftest` packages; run them in their documented boundaries instead of reading import collisions as product failures.
- Fixtures and design ingests are disposable; never let test data become canonical.
