-- Vestigia geo: which coordinates still need a reverse-geocode call, as a function of how close an answer must be.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004 (cell4, radar_request_m, geo_radar).
--
-- Owner, 2026-11-10 19:11-19:15: "your matching is loose for geocoding ... we will make more api calls for missing and
-- more accurate results ... that's why so many were missing ... 40-50m max ... fourth decimal point i think".
-- Today a visit or point with no answer at its own coordinate takes the nearest answer in its 3-decimal cell (about
-- 110 m), so different places share an address. This file only LISTS what to request; nothing here calls Radar and
-- nothing here changes the matching. The request coordinate is the centre of the 4-decimal cell (about 11 m), so one
-- call serves every visit or point in that cell and lands within about 8 m of each.
--
--   fn::geo_radar_missing($src, { kind, max_m, limit })
--     kind    'visits' (top-level visits, default) | 'activities' (both ends of every activity) | 'points'
--     max_m   an existing answer counts only when it was requested within this many metres (default: the saved
--             radar_match_max_m). 10 is the fourth-decimal rule; 45 is the 40-50 m rule.
--     limit   rows returned (default 20000)
--   Cells already requested (a geo_radar row exists at the cell centre, with or without an address) are left out, so the
--   list shrinks as calls are stored and a stopped run resumes where it left off.

USE NS analysis DB geo;

INSERT IGNORE INTO geo_parameter [
    { id: 'radar_match_max_m', value: 45, description: 'A reverse-geocode answer may be used for a visit or point only when it was requested within this many metres (owner 2026-11-10: 40-50 m max). Not yet applied by fn::geo_radar_for', plausible_range: '10-50' }
];

-- Every answer traces back to its call (owner 2026-11-10 19:40: "each record should be able to be traced back to its call").
-- A visit, activity end or point links to the geo_radar row it uses (radar, start_radar, end_radar); that row holds the
-- raw response and, for calls made by ops/radar_reverse.py, the call itself. Answers loaded from the earlier databases
-- carry source_file and source_sha256 instead; these fields are NONE on them.
DEFINE FIELD IF NOT EXISTS called_at    ON geo_radar TYPE option<datetime> COMMENT 'When the API call was made (UTC)';
DEFINE FIELD IF NOT EXISTS request_url  ON geo_radar TYPE option<string> COMMENT 'The request sent, without the key';
DEFINE FIELD IF NOT EXISTS http_status  ON geo_radar TYPE option<int>;
DEFINE FIELD IF NOT EXISTS api_key_kind ON geo_radar TYPE option<string> COMMENT 'Which key made the call, by its public prefix (e.g. prj_test_pk)';

DEFINE FUNCTION OVERWRITE fn::geo_cell4_point($cell4: string) {
    LET $parts = string::split(string::replace($cell4, 'f', ''), ',');
    RETURN { lat: <float> $parts[0], lng: <float> $parts[1] };
} COMMENT 'A 4-decimal cell key "lat,lng" -> its centre as { lat, lng }';

DEFINE FUNCTION OVERWRITE fn::geo_radar_missing($src: record<geo_source>, $opts: option<object>) {
    LET $o = $opts ?? {};
    LET $max = $o.max_m ?? (SELECT VALUE value FROM ONLY geo_parameter:radar_match_max_m);
    LET $kind = $o.kind ?? 'visits';
    -- An activity has two ends; each is checked against the answer linked to it (the distance to that answer's request).
    LET $ends = IF $kind = 'activities' THEN array::concat(
            (SELECT fn::geo_cell4(of.start_location) AS cell4, IF start_radar != NONE THEN geo::distance(of.start_location, start_radar.request) END AS d
             FROM geo_activity_d WHERE source = $src AND of.start_location != NONE),
            (SELECT fn::geo_cell4(of.end_location) AS cell4, IF end_radar != NONE THEN geo::distance(of.end_location, end_radar.request) END AS d
             FROM geo_activity_d WHERE source = $src AND of.end_location != NONE)) ELSE [] END;
    LET $cells = IF $kind = 'activities'
        THEN (SELECT cell4, count() AS uses FROM $ends WHERE d = NONE OR d > $max GROUP BY cell4)
        ELSE IF $kind = 'points'
        THEN (SELECT cell4, count() AS uses FROM geo_point_d WHERE source = $src AND cell4 != NONE AND radar_match != 'exact'
                AND (radar_request_m = NONE OR radar_request_m > $max) GROUP BY cell4)
        ELSE (SELECT cell4, count() AS uses FROM geo_visit_d WHERE source = $src AND level0 = true AND cell4 != NONE AND radar_match != 'exact'
                AND (radar_request_m = NONE OR radar_request_m > $max) GROUP BY cell4) END;
    LET $rows = SELECT cell4, uses, fn::geo_cell4_point(cell4).lat AS lat, fn::geo_cell4_point(cell4).lng AS lng FROM $cells;
    LET $todo = SELECT cell4, uses, lat, lng FROM $rows WHERE type::record('geo_radar', [lat, lng]).request = NONE ORDER BY uses DESC, cell4;
    RETURN { kind: $kind, max_m: $max, cells: array::len($cells), already_requested: array::len($cells) - array::len($todo),
             calls: array::len($todo), rows: array::slice($todo, 0, $o.limit ?? 20000) };
} COMMENT 'Reverse-geocode calls still needed for one source: one per 4-decimal cell whose visits (or activity ends, or points) have no answer requested within max_m. Options: kind (visits | activities | points), max_m, limit. Read-only; cells already requested are left out, so it shrinks as answers are stored';
