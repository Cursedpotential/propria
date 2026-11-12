# forks - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Preserve upstream provenance and licenses. Do not reformat third-party code merely to satisfy platform lint rules.
- Wrap reusable capability behind platform-owned contracts instead of letting donor architecture become canonical by accident.
- `server/vendored/` is import-oriented third-party Python. Root `vendored/` holds non-Python projects that may be developed under their own instructions.
- Keep upstream behavior and platform-specific changes distinguishable for future merges.
