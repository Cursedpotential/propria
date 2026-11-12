# Where the duplicate sources went

> _Byline: Claude Code · Sonnet · 2026-11-12_

Eight files that used to sit in this folder were byte-identical to copies that a live app serves, so they were removed from here (repo cleanup, 2026-11-12). The kept copies are in:

`modules/Probata/probata/deploy/docker/family-court-console/src/content/custody-guide/sources/primary/`

Removed from here (same git blob hash as the kept copy):

- `2025-michigan-child-support-formula_eff-2025-01-01.md`
- `local-court-rules-circuit_2025-06-01.md`
- `michigan-court-rules_2026-07-31.md`
- `michigan-rules-of-evidence_2026-01-28.md`
- `mji-domestic-violence-benchbook.md`
- `mji-domestic-violence-benchbook.pdf`
- `mji-evidence-benchbook.md`
- `mji-evidence-benchbook.pdf`

Still only in this folder (no identical copy exists there): the `.pdf` files for the child support formula, local court rules, Michigan court rules and rules of evidence, and `SHA256SUMS` (it differs from the kept one). Git history holds the removed files.
