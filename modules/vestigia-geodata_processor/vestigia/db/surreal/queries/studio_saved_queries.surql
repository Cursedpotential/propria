-- Surreal Studio saved queries for the Vestigia geo database. Each block is one saved query: paste it into
-- Studio's query view and save it under the name in its header. All logic lives in stored functions
-- (db/surreal/0002-0005), so these stay one or two lines and never go stale.
-- Byline: Claude Code · Opus 5.5 · 2026-11-09
-- Connection: ws://100.91.190.107:8479, NS analysis, DB geo.
-- $src: the loaded export. Today there is one, Katrina Kinzel's Google Timeline (sha256 6df477c7…).

-- ===== Geo · sources
SELECT id, subject, file_names, first_start, last_end, segment_count, point_count, loaded_at FROM geo_source;

-- ===== Geo · one day (Eastern): visits, activities and paths in order
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_day($src, <date> '2019-09-26');

-- ===== Geo · unique places
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_unique_places($src);

-- ===== Geo · unique GPS cells (more than 5 points)
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_unique_cells($src, 6);

-- ===== Geo · overnights away from home
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_overnights($src, true);

-- ===== Geo · late night (starts 23:00-04:59)
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_late_night($src);

-- ===== Geo · home bases
SELECT id, address, start_date, end_date, address_source, source_offset_m, radar_google_m FROM geo_home_base ORDER BY start_date;

-- ===== Geo · open review items by rule
SELECT * FROM geo_view_review_by_rule;

-- ===== Geo · open review items
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_review_open($src, NONE);

-- ===== Geo · parameters (edit a value here to retune)
SELECT id, value, description, plausible_range FROM geo_parameter ORDER BY id;

-- ===== Geo DRAFT · dual-device summary
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_dd_summary($src);

-- ===== Geo DRAFT · T1 off-visit points
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_dd_off_visit($src);

-- ===== Geo DRAFT · T5 visit flip-flop (3+ near and 3+ far)
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_dd_flip_flop($src, 3);

-- ===== Geo DRAFT · T2 A-B-A flips
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_dd_aba_flip($src);

-- ===== Geo DRAFT · T3 same-minute jumps
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_dd_same_minute_jump($src);

-- ===== Geo DRAFT · T4 two arrays, same minute, different places
LET $src = (SELECT VALUE id FROM geo_source)[0];
RETURN fn::geo_dd_cross_array($src);
