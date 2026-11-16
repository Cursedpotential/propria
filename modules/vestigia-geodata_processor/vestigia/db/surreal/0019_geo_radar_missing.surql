-- Vestigia geo: which coordinates still need a reverse-geocode call. One call per 4-decimal request key.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004, 0007 (radar links), 0020 (fn::geo_r4, r4 keys).
--
-- Owner, 2026-11-10 19:11-20:09: the matching was too loose; make more calls for what is missing; "round the source to
-- that 4th decimal but keep full resolution in the data and record the actual full res response".
-- This file only LISTS what to request; nothing here calls an API. The coordinate sent is the record's own coordinate
-- rounded to 4 decimals, so one call serves every record under that key. A key that already has a cached call (with or
-- without an address) is left out, so the list shrinks as calls are stored and a stopped run resumes.
--
--   fn::geo_radar_missing($src, { kind, limit })
--     kind    'visits' (default) | 'activities' (both ends of every activity) | 'points'
--     limit   rows returned (default 20000)
-- A record counts as missing when it has no radar link (0020 match, then 0004/0007 link and label); run those first so
-- the list is current.

USE NS analysis DB geo;

-- Every answer traces back to its call (owner 2026-11-10 19:40: "each record should be able to be traced back to its call").
-- Live analysis/geo holds these four fields (read back 2026-11-16, INFO FOR TABLE geo_radar); this file is their only source.
DEFINE FIELD IF NOT EXISTS called_at    ON geo_radar TYPE option<datetime> COMMENT 'When the API call was made (UTC)';
DEFINE FIELD IF NOT EXISTS request_url  ON geo_radar TYPE option<string> COMMENT 'The request sent, without the key';
DEFINE FIELD IF NOT EXISTS http_status  ON geo_radar TYPE option<int>;
DEFINE FIELD IF NOT EXISTS api_key_kind ON geo_radar TYPE option<string> COMMENT 'Which key made the call, by its public prefix (e.g. prj_test_pk)';

-- fn::geo_radar_missing below is superseded: 0020 removes it and fn::geo_r4 (live has neither, 2026-11-16).
REMOVE FUNCTION IF EXISTS fn::geo_cell4_point;

DEFINE FUNCTION OVERWRITE fn::geo_radar_missing($src: record<geo_source>, $opts: option<object>) {
    LET $o = $opts ?? {};
    LET $kind = $o.kind ?? 'visits';
    LET $keys = IF $kind = 'activities' THEN array::concat(
            (SELECT VALUE fn::geo_r4(of.start_location) FROM geo_activity_d WHERE source = $src AND of.start_location != NONE AND start_radar = NONE),
            (SELECT VALUE fn::geo_r4(of.end_location) FROM geo_activity_d WHERE source = $src AND of.end_location != NONE AND end_radar = NONE))
        ELSE IF $kind = 'points' THEN (SELECT VALUE fn::geo_r4(of.location) FROM geo_point_d WHERE source = $src AND radar = NONE)
        ELSE (SELECT VALUE fn::geo_r4(of.location) FROM geo_visit_d WHERE source = $src AND radar = NONE) END;
    LET $cells = SELECT r4, count() AS uses FROM (SELECT VALUE { r4: $this } FROM $keys) GROUP BY r4;
    LET $todo = SELECT r4, uses, r4[0] / 10000.0 AS lat, r4[1] / 10000.0 AS lng,
                       string::concat(<string> r4[0], ',', <string> r4[1]) AS cell4
                FROM $cells WHERE array::len((SELECT id FROM geo_radar WHERE r4 = $parent.r4 LIMIT 1)) = 0 ORDER BY uses DESC, r4;
    RETURN { kind: $kind, cells: array::len($cells), already_requested: array::len($cells) - array::len($todo),
             calls: array::len($todo), records: math::sum($todo.uses), rows: array::slice($todo, 0, $o.limit ?? 20000) };
} COMMENT 'Reverse-geocode calls still needed for one source: one per 4-decimal key whose visits (or activity ends, or points) have no radar link and no cached call. Options: kind (visits | activities | points), limit. Read-only';
