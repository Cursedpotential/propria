-- si_alias: every known name, number, email, handle, pet name and phonetic spelling, one row per alias and person.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Owner: "compile all of the contact lists into an alias table".
-- Applied to surreal-intake consignatio/intake on 2026-11-02. Joined into the Intake catalog when the owner is ready.
DEFINE TABLE IF NOT EXISTS si_alias SCHEMALESS;
DEFINE INDEX IF NOT EXISTS si_alias_normalized ON si_alias FIELDS normalized;
DEFINE INDEX IF NOT EXISTS si_alias_person ON si_alias FIELDS person;
DEFINE INDEX IF NOT EXISTS si_alias_dmeta ON si_alias FIELDS dmeta;
