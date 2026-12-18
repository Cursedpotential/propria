**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# docs - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Hindsight and time: read `AS-LIVED-HINDSIGHT-USE-CASE.md` (owner rule 2026-11-15). There are no walks. Hindsight is a query filter over accurate tri-temporal labels, and the hindsight flag is for pulling flagged items together later.
- `docs/INDEX.md` routes current truth. A document merely existing under `docs/` does not make it current.
- Persist material findings and verification with a byline and an honest validation boundary.
- Use the [current decision register](../../../../docs/decisions/README.md). Historical ADRs and mixed decision logs are archive-only audit inputs; awaiting-verification material is explicitly unverified.
- Keep historical corrections visible and dated; never silently rewrite history into apparent contemporaneous truth.
- Complex architecture reports should include a viewable HTML or diagram when it helps; Markdown remains the durable source.
- Do not treat a stale handoff instruction as current when its header or a later note supersedes it. Do not copy canon into notes; link to the controlling section or decision ID. Do not claim live completion from local or static checks.
