-- Vestigia geo: calendar days stored as plain text YYYY-MM-DD instead of the 4.0 `date` type.
-- SurrealDB 4.0.1 refuses a narrowing type change on a SCHEMAFULL table with rows unless the definition says how to
-- migrate them: MIGRATE EXISTING ROWS AS <name> USING <expr> FALLBACK <value> (tested in an in-memory 4.0.1, 2026-11-10).
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Owner, 2026-11-10 10:14: "make date local NOT show the time as it's wrong". Surreal Studio shows a `date` as midnight UTC
-- converted to the browser's zone, so an Eastern day showed as 8:00 PM the evening before. Text cannot be shifted.
-- One-time migration; the field definitions in 0002, 0003 and 0004 now say string, and the builds write text.
-- Views that read these fields are dropped first and redefined by re-applying 0003 and 0004 afterwards.

USE NS analysis DB geo;

REMOVE TABLE IF EXISTS geo_view_visit_day;
REMOVE TABLE IF EXISTS geo_view_overnight_visit;
REMOVE TABLE IF EXISTS geo_view_late_night_visit;
REMOVE TABLE IF EXISTS geo_view_overnight_activity;
REMOVE TABLE IF EXISTS geo_view_late_night_activity;
REMOVE TABLE IF EXISTS geo_view_night_event_visit;
REMOVE TABLE IF EXISTS geo_view_late_start_visit;

-- SurrealDB 4 (compatibility level 4) refuses to narrow a field's type while rows hold the old type, so each field is
-- widened to accept both, converted, then narrowed to text.
DEFINE FIELD OVERWRITE date_local ON geo_visit_d TYPE option<string | date>;
DEFINE FIELD OVERWRITE date_local ON geo_activity_d TYPE option<string | date>;
DEFINE FIELD OVERWRITE date_local ON geo_path_d TYPE option<string | date>;
UPDATE geo_visit_d SET date_local = time::format(start_local, '%Y-%m-%d') RETURN NONE;
UPDATE geo_activity_d SET date_local = time::format(start_local, '%Y-%m-%d') RETURN NONE;
UPDATE geo_path_d SET date_local = time::format(start_local, '%Y-%m-%d') RETURN NONE;
DEFINE FIELD OVERWRITE date_local ON geo_visit_d TYPE string MIGRATE EXISTING ROWS AS date_text USING string::slice(<string> $value, 0, 10) FALLBACK '' COMMENT 'Eastern calendar day YYYY-MM-DD (text: a date type showed as the evening before in Studio)';
DEFINE FIELD OVERWRITE date_local ON geo_activity_d TYPE string MIGRATE EXISTING ROWS AS date_text USING string::slice(<string> $value, 0, 10) FALLBACK '' COMMENT 'Eastern calendar day YYYY-MM-DD';
DEFINE FIELD OVERWRITE date_local ON geo_path_d TYPE string MIGRATE EXISTING ROWS AS date_text USING string::slice(<string> $value, 0, 10) FALLBACK '' COMMENT 'Eastern calendar day YYYY-MM-DD';

DEFINE FIELD OVERWRITE date_local ON geo_review TYPE option<string | date> VALUE time::format(fn::geo_local(start_utc), '%Y-%m-%d');
UPDATE geo_review SET start_utc = start_utc RETURN NONE;
DEFINE FIELD OVERWRITE date_local ON geo_review TYPE string VALUE time::format(fn::geo_local(start_utc), '%Y-%m-%d') MIGRATE EXISTING ROWS AS date_text USING string::slice(<string> $value, 0, 10) FALLBACK '' COMMENT 'Eastern calendar day YYYY-MM-DD';

DEFINE FIELD OVERWRITE start_date ON geo_home_base TYPE string | date;
DEFINE FIELD OVERWRITE end_date ON geo_home_base TYPE option<string | date>;
UPDATE geo_home_base SET start_date = string::slice(<string> start_date, 0, 10),
    end_date = IF end_date != NONE THEN string::slice(<string> end_date, 0, 10) ELSE NONE END RETURN NONE;
DEFINE FIELD OVERWRITE start_date ON geo_home_base TYPE string MIGRATE EXISTING ROWS AS date_text USING string::slice(<string> $value, 0, 10) FALLBACK '' COMMENT 'YYYY-MM-DD';
DEFINE FIELD OVERWRITE end_date ON geo_home_base TYPE option<string> MIGRATE EXISTING ROWS AS date_text USING string::slice(<string> $value, 0, 10) FALLBACK NONE COMMENT 'YYYY-MM-DD; NONE = still current';

RETURN [
    (SELECT VALUE date_local FROM geo_visit_d LIMIT 1)[0],
    (SELECT VALUE date_local FROM geo_review LIMIT 1)[0],
    (SELECT VALUE [start_date, end_date] FROM geo_home_base ORDER BY start_date LIMIT 2)
];
