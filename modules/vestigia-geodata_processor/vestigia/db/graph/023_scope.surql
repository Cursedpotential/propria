-- Vestigia geo graph (analysis/geo2): the one scope resolver every read uses (merge plan step A).
-- Byline: Claude Code · Opus · 2026-11-13. Owner 2026-11-13 04:05 EST: "Go ahead with the adviser's design"
-- (docs/plans/2026-11-13-one-geo-database.md, "How reads are scoped").
-- Reads now take their scope from fn::scope instead of the database-wide $subject, fn::export_sha() or
-- SELECT ... FROM ONLY export LIMIT 1, so a second export can be loaded without mixing people.
-- Read-only. The builders (fn::build_*) take the export since step B (003, 009, 011); $subject and fn::export_sha() are gone.
--
-- Rules every read follows:
--   * Records keyed [export sha, time, ...] (visited, the four trip tables, track, track_point, track_step, followed_by,
--     trip_memory) are scoped by the sha in their id: record::id(id)[0] INSIDE scope.exports, or one id range per
--     export. lived_at (homes) belongs to a person, not an export, and is scoped by scope.people.
--   * Not given is not the same as resolved to nothing: no export/person/format = every export; an export sha that
--     does not exist resolves to exports: [] and every read returns empty or zero, never the whole database.
--   * Several exports: results are read export by export (oldest loaded first) and joined; a read that already sorts
--     keeps sorting. A single value (summary source and subject, dd_window x) describes the first export in scope;
--     counts, medians and date spans cover every export in scope.
--   * Each read keeps its own date defaults; fn::scope's f/t are fn::win's (1970 to 2100) for reads that want them.

-- Claude Code · Opus · 2026-11-13 (step B): the builders derive the person of an export here, in one place.
DEFINE FUNCTION OVERWRITE fn::export_people($x: string) {
    LET $e = type::record('export', $x);
    RETURN array::distinct(array::filter(array::concat([$e.person], $e<-recorded<-person), |$p: any| $p != NONE));
} COMMENT 'The people who recorded export x (sha256 text): export.person and any person ->recorded-> it (step E: the field and the edge say the same), empty for an unknown export. Used by fn::scope and the builders';

DEFINE FUNCTION OVERWRITE fn::scope($o: option<object>) {
    LET $all = SELECT id, format, loaded_at FROM export ORDER BY loaded_at, id;
    LET $px = $o.person;
    LET $person = IF $px = NONE THEN NONE ELSE IF type::is_record($px) THEN $px
        ELSE type::record('person', string::replace(<string> $px, /^person:/, '')) END;
    LET $ex = $o.export;
    LET $sha = IF $ex = NONE THEN NONE ELSE IF type::is_record($ex) THEN <string> record::id($ex) ELSE <string> $ex END;
    LET $picked = array::filter($all, |$e: any|
        ($sha = NONE OR record::id($e.id) = $sha)
        AND ($o.format = NONE OR $e.format = $o.format)
        AND ($person = NONE OR $person INSIDE fn::export_people(record::id($e.id))));
    RETURN { exports: array::map($picked, |$e: any| record::id($e.id)),
             people: array::distinct(array::flatten(array::map($picked, |$e: any| fn::export_people(record::id($e.id))))),
             f: $o.from ?? d'1970-01-01T00:00:00Z', t: $o.to ?? d'2100-01-01T00:00:00Z' };
} COMMENT 'The scope of a read: options export (sha256 text or export record), person (record or id text), format, from, to -> { exports: [sha256 text, oldest loaded first], people: [person records who recorded them], f, t }. Nothing given = every export. An export, person or format that matches nothing gives exports: [] and people: [], and every read then returns empty or zero results. f and t are from and to, open-ended (1970 to 2100) when missing';
