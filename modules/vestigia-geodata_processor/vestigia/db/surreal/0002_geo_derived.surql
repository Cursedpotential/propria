-- Vestigia geo tables: derived fields, parameters, path time correction, chain relations.
-- Byline: Claude Code · Fable 5.1 · 2026-11-05
-- Target: surreal-case, NS analysis, DB geo. Every statement IF NOT EXISTS;
-- a later change to a VALUE expression is a new file with OVERWRITE, stated to the owner first.
--
-- VALUE fields are row-local and recomputed on every write (durations, hours-and-minutes text,
-- miles to a tenth). SurrealDB has no IANA time zone conversion (time::timezone() is the server's
-- +00:00), so the Eastern (America/Detroit) fields, point-to-point gaps, path first/last point
-- times, path distances and the chain are computed by ops/load_timeline_surreal.py --derive and
-- stored. Owner, 2026-11-05: hours and minutes for the outward view (seconds kept), distances in
-- miles to a tenth, normalize to Eastern, no speed until a snap-to-road API validates the points.

USE NS analysis DB geo;

-- ---------------------------------------------------------------- hours-and-minutes text (seconds stay in the int fields)
DEFINE FUNCTION IF NOT EXISTS fn::geo_hm($s: int) {
    LET $sign = IF $s < 0 THEN '-' ELSE '' END;
    LET $a = math::abs($s);
    LET $h = math::floor($a / 3600);
    LET $m = math::floor(($a % 3600) / 60);
    RETURN IF $h > 0 THEN string::concat($sign, $h, 'h ', $m, 'm') ELSE string::concat($sign, $m, 'm') END;
} COMMENT 'Seconds -> "3h 20m" / "45m" / "-2m"';

-- ---------------------------------------------------------------- parameters (from vestigia 0001_init.sql ref.parameter)
DEFINE TABLE IF NOT EXISTS geo_parameter SCHEMAFULL COMMENT 'Named analysis parameters, judge-readable';
DEFINE FIELD IF NOT EXISTS value           ON geo_parameter TYPE any;
DEFINE FIELD IF NOT EXISTS description     ON geo_parameter TYPE string;
DEFINE FIELD IF NOT EXISTS plausible_range ON geo_parameter TYPE option<string>;
UPSERT geo_parameter:overnight_window SET value = { start: '22:00', end: '07:00' },
    description = 'Local-time (Eastern) window an event must touch, or cross midnight, to flag overnight',
    plausible_range = '21:00-23:00 start, 06:00-08:00 end';
UPSERT geo_parameter:multi_device_min_m SET value = 100,
    description = 'Min meters between same-timestamp points to declare physically-impossible dual device',
    plausible_range = '50-200 (urban vs rural)';
UPSERT geo_parameter:impossible_speed_mph SET value = 120,
    description = 'Speed above which travel is flagged impossible (not computed until snap-to-road validation)',
    plausible_range = '100-200';
UPSERT geo_parameter:dwell_threshold_min SET value = 15,
    description = 'Min minutes stationary inside a moving path to flag an unrecorded-stop candidate',
    plausible_range = '10-30';
UPSERT geo_parameter:cluster_radius_m SET value = 200,
    description = 'Radius for home-base / frequent-place candidate clustering',
    plausible_range = '100-500';
UPSERT geo_parameter:path_anchor_tolerance_min SET value = 5,
    description = 'Max minutes to attach a path to a neighbouring activity when their windows do not overlap',
    plausible_range = '3-10';

-- ---------------------------------------------------------------- visits
DEFINE FIELD IF NOT EXISTS duration_s      ON geo_visit TYPE int
    VALUE time::unix(end_utc) - time::unix(start_utc);
DEFINE FIELD IF NOT EXISTS duration_hm     ON geo_visit TYPE string
    VALUE fn::geo_hm(time::unix(end_utc) - time::unix(start_utc));
DEFINE FIELD IF NOT EXISTS start_eastern   ON geo_visit TYPE option<string> COMMENT 'YYYY-MM-DD HH:MM America/Detroit';
DEFINE FIELD IF NOT EXISTS end_eastern     ON geo_visit TYPE option<string>;
DEFINE FIELD IF NOT EXISTS date_eastern    ON geo_visit TYPE option<string>;
DEFINE FIELD IF NOT EXISTS weekday_eastern ON geo_visit TYPE option<string>;
DEFINE FIELD IF NOT EXISTS hour_eastern    ON geo_visit TYPE option<int>;
DEFINE FIELD IF NOT EXISTS overnight       ON geo_visit TYPE option<bool>
    COMMENT 'Touches geo_parameter:overnight_window or crosses Eastern midnight';
DEFINE INDEX IF NOT EXISTS geo_visit_date ON geo_visit FIELDS date_eastern;

-- ---------------------------------------------------------------- activities
DEFINE FIELD IF NOT EXISTS duration_s      ON geo_activity TYPE int
    VALUE time::unix(end_utc) - time::unix(start_utc);
DEFINE FIELD IF NOT EXISTS duration_hm     ON geo_activity TYPE string
    VALUE fn::geo_hm(time::unix(end_utc) - time::unix(start_utc));
DEFINE FIELD IF NOT EXISTS distance_mi     ON geo_activity TYPE option<float>
    VALUE IF distance_meters != NONE THEN math::fixed(distance_meters / 1609.344, 1) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS start_eastern   ON geo_activity TYPE option<string>;
DEFINE FIELD IF NOT EXISTS end_eastern     ON geo_activity TYPE option<string>;
DEFINE FIELD IF NOT EXISTS date_eastern    ON geo_activity TYPE option<string>;
DEFINE FIELD IF NOT EXISTS weekday_eastern ON geo_activity TYPE option<string>;
DEFINE FIELD IF NOT EXISTS hour_eastern    ON geo_activity TYPE option<int>;
DEFINE FIELD IF NOT EXISTS overnight       ON geo_activity TYPE option<bool>;
DEFINE INDEX IF NOT EXISTS geo_activity_date ON geo_activity FIELDS date_eastern;

-- ---------------------------------------------------------------- paths (times corrected from points, as t004)
DEFINE FIELD IF NOT EXISTS path_time_source ON geo_path TYPE option<string>
    COMMENT 'points_first_last | points_single; Google container times kept in container_*_utc';
DEFINE FIELD IF NOT EXISTS container_start_utc ON geo_path TYPE option<datetime>
    COMMENT 'Google startTime of the timelinePath segment, verbatim (the ~2-hour window)';
DEFINE FIELD IF NOT EXISTS container_end_utc   ON geo_path TYPE option<datetime>
    COMMENT 'Google endTime of the timelinePath segment, verbatim';
DEFINE FIELD IF NOT EXISTS duration_s      ON geo_path TYPE int
    VALUE time::unix(end_utc) - time::unix(start_utc);
DEFINE FIELD IF NOT EXISTS duration_hm     ON geo_path TYPE string
    VALUE fn::geo_hm(time::unix(end_utc) - time::unix(start_utc));
DEFINE FIELD IF NOT EXISTS distance_m      ON geo_path TYPE option<float> COMMENT 'Sum of point-to-point haversine steps';
DEFINE FIELD IF NOT EXISTS distance_mi     ON geo_path TYPE option<float>
    VALUE IF distance_m != NONE THEN math::fixed(distance_m / 1609.344, 1) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS activity        ON geo_path TYPE option<record<geo_activity>>
    COMMENT 'The activity this path rides inside';
DEFINE FIELD IF NOT EXISTS anchor          ON geo_path TYPE option<string> COMMENT 'overlap | nearest | none';
DEFINE FIELD IF NOT EXISTS start_eastern   ON geo_path TYPE option<string>;
DEFINE FIELD IF NOT EXISTS end_eastern     ON geo_path TYPE option<string>;
DEFINE FIELD IF NOT EXISTS date_eastern    ON geo_path TYPE option<string>;
DEFINE FIELD IF NOT EXISTS weekday_eastern ON geo_path TYPE option<string>;
DEFINE FIELD IF NOT EXISTS hour_eastern    ON geo_path TYPE option<int>;
DEFINE FIELD IF NOT EXISTS overnight       ON geo_path TYPE option<bool>;
DEFINE INDEX IF NOT EXISTS geo_path_activity ON geo_path FIELDS activity;
DEFINE INDEX IF NOT EXISTS geo_path_date     ON geo_path FIELDS date_eastern;

-- ---------------------------------------------------------------- points
DEFINE FIELD IF NOT EXISTS gap_prev_s   ON geo_point TYPE option<int> COMMENT 'Seconds since the previous point of the path';
DEFINE FIELD IF NOT EXISTS gap_prev_hm  ON geo_point TYPE option<string>
    VALUE IF gap_prev_s != NONE THEN fn::geo_hm(gap_prev_s) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS step_m       ON geo_point TYPE option<float> COMMENT 'Haversine metres from the previous point';
DEFINE FIELD IF NOT EXISTS step_mi      ON geo_point TYPE option<float>
    VALUE IF step_m != NONE THEN math::fixed(step_m / 1609.344, 1) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS time_eastern ON geo_point TYPE option<string>;

-- ---------------------------------------------------------------- chain: each level-0 segment to the next in time
DEFINE TABLE IF NOT EXISTS geo_next TYPE RELATION IN geo_visit|geo_activity|geo_path OUT geo_visit|geo_activity|geo_path
    SCHEMAFULL COMMENT 'Timeline order: visit -> activity -> path -> ... ; gap_s = next start - previous end (signed)';
DEFINE FIELD IF NOT EXISTS source ON geo_next TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS seq    ON geo_next TYPE int;
DEFINE FIELD IF NOT EXISTS gap_s  ON geo_next TYPE int;
DEFINE FIELD IF NOT EXISTS gap_hm ON geo_next TYPE string VALUE fn::geo_hm(gap_s);
DEFINE INDEX IF NOT EXISTS geo_next_source ON geo_next FIELDS source;
DEFINE INDEX IF NOT EXISTS geo_next_seq    ON geo_next FIELDS source, seq;

-- nested (hierarchy_level 1) visits sit inside their level-0 parent, off the chain
DEFINE TABLE IF NOT EXISTS geo_within TYPE RELATION IN geo_visit OUT geo_visit
    SCHEMAFULL COMMENT 'Nested visit -> the level-0 visit whose window contains it';
DEFINE FIELD IF NOT EXISTS source ON geo_within TYPE record<geo_source>;
DEFINE INDEX IF NOT EXISTS geo_within_source ON geo_within FIELDS source;

