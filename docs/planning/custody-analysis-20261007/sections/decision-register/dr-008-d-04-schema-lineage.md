### D-04 — Schema lineage

**Status: RESOLVED**

The new `ctx_*`, `ana_*`, `legal_*`, and `handoff_*` model becomes canonical for analysis. Existing `conv_*` objects may coexist temporarily as an import/staging compatibility layer.

Required migration approach:

1. Inspect whether `conv_*` exists live.
2. Freeze its role as staging or legacy compatibility.
3. Map `conv_thread` and `conv_message` into `ctx_source`, `ctx_source_version`, `ctx_locator`, and `ctx_content_unit`.
4. Map extraction outputs into statements, event accounts, and identity assertions—not directly into findings.
5. Dual-read only during verification.
6. Switch analytical reads to the new schema.
7. Retain compatibility views or adapters for existing callers.
8. Do not delete legacy objects without separate approval and successful rollback testing.

The current parser/schema history contains multiple dead and live lineages and explicitly warns that repository design is not proof of live migration deployment.[^2][^1]

