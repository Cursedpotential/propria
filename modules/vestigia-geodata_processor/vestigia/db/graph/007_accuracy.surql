-- Vestigia geo graph (analysis/geo2): the Accuracy screen. Compares each recorded spot with what each provider resolved it to,
-- and keeps the owner's checks. Nothing here changes a provider answer; checks are their own records.
-- Byline: Claude Code · Opus 5.5 · 2026-11-11 (owner 2026-11-11: "a view for checking accuracy that compares real geo locations
-- to resolved locations"; "an acceptable variance filter to clean noise and focus on larger anomalies, default 30ish m").
-- Looked up: functions/geo (geo::distance in metres), functions/array (filter, len, sort), statements/upsert.
-- Claude Code · Opus · 2026-11-13: reads now take their scope from fn::scope where they read an export's records
-- (fn::accuracy_spot's visit list). The spots, their provider answers and checks are shared by everyone and stay
-- unscoped; labels.spot_visits counts every person's visits (merge plan, design review: per-spot counts).
-- 4.0.1 note: parameters inside GROUP BY aggregates evaluate to nothing, so the summary is computed with array functions.

DEFINE TABLE OVERWRITE accuracy_check SCHEMAFULL
    COMMENT "The owner's check of one spot's resolved locations. id = the spot key (one current check per spot); a later check replaces the earlier one";
DEFINE FIELD OVERWRITE spot       ON accuracy_check TYPE record<location> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE verdict    ON accuracy_check TYPE 'correct' | 'wrong' | 'unsure';
DEFINE FIELD OVERWRITE provider   ON accuracy_check TYPE 'radar' | 'google' | 'both' | 'neither' DEFAULT 'both'
    COMMENT "Which provider the verdict is about";
DEFINE FIELD OVERWRITE use_hit    ON accuracy_check TYPE option<string> COMMENT "Id of another Radar hit the owner picked as the right one";
DEFINE FIELD OVERWRITE note       ON accuracy_check TYPE option<string>;
DEFINE FIELD OVERWRITE checked_at ON accuracy_check TYPE datetime DEFAULT ALWAYS time::now();

-- One row per spot: its point, both providers' answers and the metres between them. Computed on read.
DEFINE FUNCTION OVERWRITE fn::accuracy_spots() {
    -- Reads the spot label cache only (fn::build_location_labels keeps the Radar hit point and the visit count there), so it is fast.
    RETURN SELECT id AS spot, key AS loc_key, point,
                  labels.address AS radar_address, labels.place_name AS radar_label, labels.layer AS radar_layer, labels.hit_point AS radar_point,
                  labels.google_place_name AS google_name, labels.google_address AS google_address, labels.google_place.point AS google_point,
                  labels.google_place_url AS google_url,
                  IF labels.hit_point != NONE THEN math::fixed(geo::distance(point, labels.hit_point), 1) ELSE NONE END AS radar_m,
                  IF labels.google_place.point != NONE THEN math::fixed(geo::distance(point, labels.google_place.point), 1) ELSE NONE END AS google_m,
                  IF labels.hit_point != NONE AND labels.google_place.point != NONE THEN math::fixed(geo::distance(labels.hit_point, labels.google_place.point), 1) ELSE NONE END AS between_m,
                  labels.spot_visits ?? 0 AS visits, type::record('accuracy_check', key) AS check_id
           FROM location;
} COMMENT "Every spot with its Radar answer, its Google place, metres from the spot to each and between the two, and its visit count";

-- The worklist and the numbers above it. Options (all optional):
--   min_m   acceptable variance in metres, default 30: rows where every distance is within it are hidden as noise
--   only    'anomalies' (default: any distance over min_m), 'disagree' (providers more than min_m apart), 'unanswered',
--           'unchecked', 'checked', 'wrong', 'all'
--   sample  a random sample of this many rows instead of worst-first (for an honest accuracy estimate)
--   limit   rows returned, default 500
DEFINE FUNCTION OVERWRITE fn::accuracy($o: option<object>) {
    LET $min = $o.min_m ?? 30;
    LET $only = $o.only ?? 'anomalies';
    LET $all = fn::accuracy_spots();
    LET $rows0 = SELECT *, math::max([radar_m ?? 0, google_m ?? 0]) AS worst_m, check_id.verdict AS verdict, check_id.provider AS checked_provider,
                        check_id.note AS note, check_id.use_hit AS use_hit, check_id.checked_at AS checked_at
                 FROM $all;
    LET $rows = array::filter($rows0, |$r: any|
        IF $only = 'all' THEN true
        ELSE IF $only = 'disagree' THEN ($r.between_m ?? 0) > $min
        ELSE IF $only = 'unanswered' THEN $r.radar_point = NONE
        ELSE IF $only = 'unchecked' THEN $r.verdict = NONE AND $r.worst_m > $min
        ELSE IF $only = 'checked' THEN $r.verdict != NONE
        ELSE IF $only = 'wrong' THEN $r.verdict = 'wrong'
        ELSE $r.worst_m > $min OR $r.radar_point = NONE END);
    LET $picked = IF $o.sample != NONE THEN array::slice(array::shuffle($rows), 0, $o.sample)
                  ELSE array::slice((SELECT * FROM $rows ORDER BY worst_m DESC), 0, $o.limit ?? 500) END;
    LET $r = array::filter($rows0, |$x: any| $x.radar_m != NONE);
    LET $g = array::filter($rows0, |$x: any| $x.google_m != NONE);
    LET $b = array::filter($rows0, |$x: any| $x.between_m != NONE);
    LET $c = array::filter($rows0, |$x: any| $x.verdict != NONE);
    RETURN {
        min_m: $min, only: $only, spots: array::len($rows0), shown: array::len($picked), matching: array::len($rows),
        radar: { answered: array::len($r), unanswered: array::len($rows0) - array::len($r),
                 median_m: math::median($r.radar_m), within_25: array::len(array::filter($r, |$x: any| $x.radar_m <= 25)),
                 within_min: array::len(array::filter($r, |$x: any| $x.radar_m <= $min)), within_100: array::len(array::filter($r, |$x: any| $x.radar_m <= 100)) },
        google: { answered: array::len($g), median_m: math::median($g.google_m),
                  within_min: array::len(array::filter($g, |$x: any| $x.google_m <= $min)) },
        disagree: array::len(array::filter($b, |$x: any| $x.between_m > $min)), both_answered: array::len($b),
        checks: { checked: array::len($c), correct: array::len(array::filter($c, |$x: any| $x.verdict = 'correct')),
                  wrong: array::len(array::filter($c, |$x: any| $x.verdict = 'wrong')), unsure: array::len(array::filter($c, |$x: any| $x.verdict = 'unsure')) },
        rows: (SELECT loc_key, point.coordinates[1] AS lat, point.coordinates[0] AS lng, visits,
                      radar_address, radar_label, radar_layer, radar_m, google_name, google_address, google_m, between_m, worst_m,
                      verdict, checked_provider, use_hit, note, checked_at, fn::map_link(point) AS map_link FROM $picked)
    };
} COMMENT "Accuracy worklist and summary: spots whose resolved locations are further than the acceptable variance (min_m, default 30 m) from the recorded spot, worst first, or a random sample; Radar and Google within-variance shares, provider disagreements, and the owner's check counts";

-- Everything about one spot for the close-up map: every recorded visit point, every Radar hit of its call, its Google places, its check.
DEFINE FUNCTION OVERWRITE fn::accuracy_spot($key: string, $o: option<object>) {
    LET $loc = type::record('location', $key);
    LET $xs = fn::scope($o).exports;
    RETURN {
        loc_key: $key, point: $loc.point, labels: $loc.labels, check: type::record('accuracy_check', $key).*,
        visits: (SELECT start_et, end_et, point, semantic, place_id, IF point != NONE THEN math::fixed(geo::distance(point, $loc.point), 1) ELSE NONE END AS from_spot_m
                 FROM visited WHERE out = $loc AND record::id(id)[0] INSIDE $xs ORDER BY start LIMIT 200),
        radar: (SELECT out.request AS request, out.radar.call AS call, out.radar.hits AS hits, answer_m, request_m FROM resolved_to WHERE in = $loc AND provider = 'radar'),
        google: (SELECT out.name AS name, out.address AS address, out.point AS point, out.url AS url, visits,
                        IF out.point != NONE THEN math::fixed(geo::distance(out.point, $loc.point), 1) ELSE NONE END AS from_spot_m
                 FROM listed_as WHERE in = $loc ORDER BY visits DESC)
    };
} COMMENT "One spot in full for the close-up map: recorded visit points of the exports in scope ($o: export / person / format; every export when none) with their distance from the spot, every Radar hit the call returned, every Google place listed for it, and the current check";

-- Record or replace the owner's check of one spot. Returns the stored check.
DEFINE FUNCTION OVERWRITE fn::accuracy_mark($key: string, $verdict: string, $provider: option<string>, $use_hit: option<string>, $note: option<string>) {
    RETURN UPSERT ONLY type::record('accuracy_check', $key) CONTENT {
        spot: type::record('location', $key), verdict: $verdict, provider: $provider ?? 'both', use_hit: $use_hit, note: $note };
} COMMENT "Save the owner's verdict (correct, wrong, unsure) on one spot's resolved location, optionally naming the provider, another Radar hit, and a note; replaces any earlier check of that spot";

DEFINE FUNCTION OVERWRITE fn::geo_accuracy($src: record, $o: option<object>) { RETURN fn::accuracy($o); } COMMENT "API wrapper: fn::accuracy";
DEFINE FUNCTION OVERWRITE fn::geo_accuracy_spot($src: record, $o: option<object>) { RETURN fn::accuracy_spot($o.key, object::extend($o ?? {}, { export: record::id($src) })); } COMMENT "API wrapper: fn::accuracy_spot, visits of the export named by the source id";
