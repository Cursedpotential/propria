### D-17 — Write protections

**Status: RESOLVED**

- Import services write only approved `ctx_*` objects.
- Analytical services write only `ana_*` drafts and revisions.
- Legal-research services write only `legal_*` research objects.
- Human-review services append review decisions.
- Candidate services write proposal records only.
- Only a restricted receipt synchronizer may write `completed_artifact_ref`.
- No table used by ordinary analytical credentials may contain a writable evidence-completed flag.
- Database and API rules must reject direct candidate-to-completed transitions.

