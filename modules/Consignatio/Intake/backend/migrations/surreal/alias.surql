-- alias: projection of si.si_alias from the Case Bible catalog (casebible on casebible-pg), which holds the main copy.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Owner: Superindex tables drop the si_ prefix when they reach SurrealDB.
-- Applied to surreal-intake consignatio/intake on 2026-11-02.
DEFINE TABLE IF NOT EXISTS alias SCHEMALESS;
DEFINE INDEX IF NOT EXISTS alias_normalized ON alias FIELDS normalized;
DEFINE INDEX IF NOT EXISTS alias_person ON alias FIELDS person;
DEFINE INDEX IF NOT EXISTS alias_dmeta ON alias FIELDS dmeta;
