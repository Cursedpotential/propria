**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# timesketch - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Timesketch is a view, annotation, filtering and bulk-curation surface over governed timeline projections, not the authority for the data.
- Approved evidence timelines may be visible. Annotations or modifications returning from the fork become candidates with provenance and must be reconciled and re-reviewed before canonical use.
- Timeline extraction may originate from any supported context, but each normalized event keeps lineage to its raw source and source metadata.
- Preserve useful upstream behavior while isolating product-specific changes in the fork.
- A rendered upstream page is not integrated proof. Verify projection import, annotation return, candidate creation and re-review receipts end to end.
