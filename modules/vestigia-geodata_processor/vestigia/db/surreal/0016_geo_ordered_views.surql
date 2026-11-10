-- Vestigia geo: read-only views with numbered column names, so Surreal Studio shows the columns in a logical order.
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0015.
--
-- Owner, 2026-11-10 10:40, on geo_visit_d in Studio: "the end time is like the 4th column and the start time is like the
-- last column". SurrealDB returns every object's keys in alphabetical order (tables, views and query results alike), so
-- the only way to fix the column order is the column names. These views prefix each name with its position. The
-- underlying tables keep their plain names for code. Ids are the source ids, so ORDER BY id is time order for events.
-- Order (owner 10:41, "a logical flow… beginning, end, location, date, time, duration, address and place name"): what,
-- when (date, weekday, start, end, duration), where it started, where it ended (place, address, Google place, Maps
-- link), then labels and links.
-- Studio: SELECT * FROM geo_view_events_ordered WHERE `02_date` = '2021-06-04' ORDER BY id;

USE NS analysis DB geo;

REMOVE TABLE IF EXISTS geo_view_events_ordered;
DEFINE TABLE geo_view_events_ordered AS SELECT
        code AS `00_code`, kind AS `01_kind`, date_local AS `02_date`, weekday AS `03_weekday`, start_et AS `04_start`, end_et AS `05_end`,
        duration_hm AS `06_duration`,
        from_place AS `07_from_place`, from_address AS `08_from_address`, from_map_link AS `09_from_map_link`,
        place_name AS `10_place`, address AS `11_address`, google_place AS `12_google_place`, map_link AS `13_map_link`,
        distance_mi AS `14_miles`, type AS `15_type`, level AS `16_level`,
        at_home AS `17_at_home`, home_distance_mi AS `18_home_miles`, home_unknown AS `18b_home_unknown`,
        night_event AS `19_night_event`, overnight AS `20_overnight`, late_night AS `21_late_night`, late_start AS `22_late_start`,
        gap_to_next_hm AS `23_gap_to_next`, next_event AS `24_next_event`, gap_moved AS `25_gap_moved`,
        gap_after_night AS `26_gap_after_night`, points AS `27_points`, twin_points AS `28_twin_points`,
        flip_points AS `29_flip_points`, noise_points AS `30_noise_points`, google_address AS `31_google_address`,
        google_place_url AS `32_google_url`, lat AS `33_lat`, lng AS `34_lng`, probability AS `35_probability`, ref AS `36_ref`
    FROM geo_event
    COMMENT 'geo_event in a logical column order: what, when, where it started, where it ended, labels, links; read-only';

REMOVE TABLE IF EXISTS geo_view_visits_ordered;
DEFINE TABLE geo_view_visits_ordered AS SELECT
        fn::geo_code(of.start_utc, IF level0 THEN 'V' ELSE string::concat('V', <string> of.hierarchy_level) END) AS `00_code`,
        date_local AS `01_date`, weekday AS `02_weekday`, fn::geo_et(start_local) AS `03_start`, fn::geo_et(end_local) AS `04_end`,
        duration_hm AS `05_duration`,
        place_name AS `06_place`, address AS `07_address`, google_place_name AS `08_google_place`, map_link AS `09_map_link`,
        of.semantic_type AS `10_type`, (IF level0 THEN 0 ELSE of.hierarchy_level END) AS `11_level`,
        at_home AS `12_at_home`, home_distance_mi AS `13_home_miles`, home_unknown AS `13b_home_unknown`,
        night_event AS `14_night_event`, overnight AS `15_overnight`, late_night AS `16_late_night`, late_start AS `17_late_start`,
        gap_from_prev_hm AS `18_gap_from_prev`, gap_to_next_hm AS `19_gap_to_next`, next_kind AS `20_next_kind`,
        next_event AS `21_next_event`, radar_request_m AS `22_radar_request_m`, radar_answer_m AS `23_radar_answer_m`,
        google_address AS `24_google_address`, google_place_url AS `25_google_url`, loc_key AS `26_loc_key`, of AS `27_visit`
    FROM geo_visit_d
    COMMENT 'geo_visit_d in a logical column order: when, where, labels, links; read-only';
