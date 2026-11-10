-- Vestigia geo: data gaps between events ("dark" stretches with no recorded data), with the next event as a link.
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0002 (geo_next chain), 0007, 0012.
--
-- Owner, 2026-11-10 10:19-10:21: "look for anomalous behaviour where there's no data at all after a late event, as if the
-- phone were shut off, and then a gap before a next event in a different location… add the duration until the next
-- event, maybe a reference to the next event so it can be followed… run it both: the next point at a different location
-- versus the same or similar location."
--
-- The chain geo_next already orders every top-level visit, activity and path. A gap is a link whose time between the
-- end of one event and the start of the next is at least gap_min_min minutes. Points belong to paths, so a chain gap
-- has no recorded data; points_in_gap counts any point that does fall inside it as a check.
--   moved        the next event starts more than gap_same_place_mi from where the previous one ended
--   after_night  the event before the gap is a night event, overnight or late night, or the gap starts 22:00-07:00
--   dark_after_night_moved / _same   after_night with moved true / false (both kept; owner "run it both")
-- Thresholds are geo_parameter rows (Claude's proposal).

USE NS analysis DB geo;

INSERT IGNORE INTO geo_parameter [
    { id: 'gap_min_min', value: 60, description: 'A gap is at least this many minutes with no event between two events', plausible_range: '30-180' },
    { id: 'gap_same_place_mi', value: 0.25, description: 'The next event within this many miles of where the last one ended counts as the same place', plausible_range: '0.1-0.5' }
];

-- Where an event starts and ends (a path: its first and last point).
DEFINE FUNCTION OVERWRITE fn::geo_event_ends($e: record) {
    LET $tb = meta::tb($e);
    IF $tb = 'geo_visit' { RETURN { kind: 'visit', s: $e.location, f: $e.location }; };
    IF $tb = 'geo_activity' { RETURN { kind: 'activity', s: $e.start_location, f: $e.end_location }; };
    LET $sha = record::id($e)[0];
    LET $seg = record::id($e)[1];
    LET $pts = SELECT VALUE location FROM geo_point:[$sha, $seg]..=[$sha, $seg, 999999];
    RETURN { kind: 'path', s: $pts[0], f: $pts[array::len($pts) - 1] };
} COMMENT 'Kind, start point and end point of a visit, activity or path';

DEFINE FUNCTION OVERWRITE fn::geo_event_label($e: record) {
    LET $tb = meta::tb($e);
    LET $d = type::record(string::concat($tb, '_d'), record::id($e));
    RETURN IF $tb = 'geo_visit' THEN { address: $d.address, place: $d.google_place_name ?? $d.place_name, map_link: $d.map_link }
        ELSE IF $tb = 'geo_activity' THEN { address: $d.end_address, place: $d.end_place_name, map_link: $d.end_map_link }
        ELSE { address: NONE, place: NONE, map_link: NONE } END;
} COMMENT 'Address, place and Maps link shown for an event (an activity: its end; a path: none)';

DEFINE TABLE IF NOT EXISTS geo_gap SCHEMAFULL
    COMMENT 'Stretches with no recorded data between two consecutive events (geo_next), with both ends and the next event as links';
DEFINE FIELD IF NOT EXISTS source        ON geo_gap TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS link          ON geo_gap TYPE record<geo_next>;
DEFINE FIELD IF NOT EXISTS before        ON geo_gap TYPE record<geo_visit|geo_activity|geo_path>;
DEFINE FIELD IF NOT EXISTS before_kind   ON geo_gap TYPE string;
DEFINE FIELD IF NOT EXISTS after         ON geo_gap TYPE record<geo_visit|geo_activity|geo_path> COMMENT 'The next event: follow it';
DEFINE FIELD IF NOT EXISTS after_kind    ON geo_gap TYPE string;
DEFINE FIELD IF NOT EXISTS gap_start_et  ON geo_gap TYPE string COMMENT 'Eastern end of the event before';
DEFINE FIELD IF NOT EXISTS gap_end_et    ON geo_gap TYPE string COMMENT 'Eastern start of the next event';
DEFINE FIELD IF NOT EXISTS date_local    ON geo_gap TYPE string;
DEFINE FIELD IF NOT EXISTS gap_s         ON geo_gap TYPE int;
DEFINE FIELD IF NOT EXISTS gap_hm        ON geo_gap TYPE string VALUE fn::geo_hm(gap_s);
DEFINE FIELD IF NOT EXISTS gap_start_hour ON geo_gap TYPE int;
DEFINE FIELD IF NOT EXISTS points_in_gap ON geo_gap TYPE int;
DEFINE FIELD IF NOT EXISTS from_point    ON geo_gap TYPE option<geometry<point>>;
DEFINE FIELD IF NOT EXISTS to_point      ON geo_gap TYPE option<geometry<point>>;
DEFINE FIELD IF NOT EXISTS distance_mi   ON geo_gap TYPE option<float>;
DEFINE FIELD IF NOT EXISTS moved         ON geo_gap TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS before_address ON geo_gap TYPE option<string>;
DEFINE FIELD IF NOT EXISTS before_place  ON geo_gap TYPE option<string>;
DEFINE FIELD IF NOT EXISTS before_map_link ON geo_gap TYPE option<string>;
DEFINE FIELD IF NOT EXISTS after_address ON geo_gap TYPE option<string>;
DEFINE FIELD IF NOT EXISTS after_place   ON geo_gap TYPE option<string>;
DEFINE FIELD IF NOT EXISTS after_map_link ON geo_gap TYPE option<string>;
DEFINE FIELD IF NOT EXISTS before_night_event ON geo_gap TYPE bool;
DEFINE FIELD IF NOT EXISTS before_overnight   ON geo_gap TYPE bool;
DEFINE FIELD IF NOT EXISTS before_late_night  ON geo_gap TYPE bool;
DEFINE FIELD IF NOT EXISTS after_night   ON geo_gap TYPE bool COMMENT 'Event before was a night event, overnight or late night, or the gap starts 22:00-07:00';
DEFINE FIELD IF NOT EXISTS dark_after_night_moved ON geo_gap TYPE bool;
DEFINE FIELD IF NOT EXISTS dark_after_night_same  ON geo_gap TYPE bool;
DEFINE INDEX IF NOT EXISTS geo_gap_src ON geo_gap FIELDS source, gap_start_et;

-- The next event on every top-level visit (followable), with the time until it and the time since the previous one.
DEFINE FIELD IF NOT EXISTS next_event      ON geo_visit_d TYPE option<record<geo_visit|geo_activity|geo_path>>;
DEFINE FIELD IF NOT EXISTS next_kind       ON geo_visit_d TYPE option<string>;
DEFINE FIELD IF NOT EXISTS gap_to_next_s   ON geo_visit_d TYPE option<int>;
DEFINE FIELD IF NOT EXISTS gap_to_next_hm  ON geo_visit_d TYPE option<string> VALUE IF gap_to_next_s != NONE THEN fn::geo_hm(gap_to_next_s) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS prev_event      ON geo_visit_d TYPE option<record<geo_visit|geo_activity|geo_path>>;
DEFINE FIELD IF NOT EXISTS gap_from_prev_s ON geo_visit_d TYPE option<int>;
DEFINE FIELD IF NOT EXISTS gap_from_prev_hm ON geo_visit_d TYPE option<string> VALUE IF gap_from_prev_s != NONE THEN fn::geo_hm(gap_from_prev_s) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS gap_after       ON geo_visit_d TYPE option<record<geo_gap>> COMMENT 'The data gap right after this visit, if any';

DEFINE FUNCTION OVERWRITE fn::geo_build_gaps($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $min_s = (SELECT VALUE value FROM ONLY geo_parameter:gap_min_min) * 60;
    LET $same_mi = (SELECT VALUE value FROM ONLY geo_parameter:gap_same_place_mi);
    UPDATE geo_visit_d SET next_event = (of->geo_next)[0].out, next_kind = meta::tb((of->geo_next)[0].out),
        gap_to_next_s = (of->geo_next)[0].gap_s, prev_event = (of<-geo_next)[0].in, gap_from_prev_s = (of<-geo_next)[0].gap_s,
        gap_after = NONE
        WHERE source = $src AND level0 = true RETURN NONE;
    DELETE geo_gap WHERE source = $src;
    FOR $l IN (SELECT id, in, out, gap_s FROM geo_next WHERE source = $src AND gap_s >= $min_s) {
        LET $a = fn::geo_event_ends($l.in);
        LET $b = fn::geo_event_ends($l.out);
        LET $ad = type::record(string::concat(meta::tb($l.in), '_d'), record::id($l.in));
        LET $end_utc = IF meta::tb($l.in) = 'geo_path' THEN $ad.last_point_utc ELSE $l.in.end_utc END;
        LET $start_utc = $end_utc + type::duration(string::concat(<string> $l.gap_s, 's'));
        LET $n = (SELECT count() AS n FROM geo_point_t:[$sha, $end_utc + 1s]..[$sha, $start_utc] GROUP ALL)[0].n ?? 0;
        LET $mi = IF $a.f != NONE AND $b.s != NONE THEN math::fixed(geo::distance($a.f, $b.s) / 1609.344, 2) ELSE NONE END;
        LET $la = fn::geo_event_label($l.in);
        LET $lb = fn::geo_event_label($l.out);
        LET $h = time::hour(fn::geo_local($end_utc));
        LET $night = ($ad.night_event ?? false) OR ($ad.overnight ?? false) OR ($ad.late_night ?? false) OR $h >= 22 OR $h < 7;
        LET $moved = IF $mi != NONE THEN $mi > $same_mi ELSE NONE END;
        LET $gid = type::record('geo_gap', [$sha, $l.gap_s, record::id($l.id)[1]]);
        CREATE $gid CONTENT {
            source: $src, link: $l.id, before: $l.in, before_kind: $a.kind, after: $l.out, after_kind: $b.kind,
            gap_start_et: fn::geo_et($end_utc), gap_end_et: fn::geo_et($start_utc),
            date_local: time::format(fn::geo_local($end_utc), '%Y-%m-%d'), gap_s: $l.gap_s, gap_start_hour: $h,
            points_in_gap: $n, from_point: $a.f, to_point: $b.s, distance_mi: $mi, moved: $moved,
            before_address: $la.address, before_place: $la.place, before_map_link: $la.map_link,
            after_address: $lb.address, after_place: $lb.place, after_map_link: $lb.map_link,
            before_night_event: $ad.night_event ?? false, before_overnight: $ad.overnight ?? false, before_late_night: $ad.late_night ?? false,
            after_night: $night, dark_after_night_moved: $night AND $moved = true, dark_after_night_same: $night AND $moved = false
        } RETURN NONE;
        IF meta::tb($l.in) = 'geo_visit' { UPDATE $ad SET gap_after = $gid RETURN NONE; };
    };
    RETURN (SELECT count() AS gaps, count(moved = true) AS moved, count(moved = false) AS same_place,
                   count(after_night = true) AS after_night, count(dark_after_night_moved = true) AS after_night_moved,
                   count(dark_after_night_same = true) AS after_night_same, math::max(gap_s) AS longest_s,
                   count(points_in_gap > 0) AS with_points
            FROM geo_gap WHERE source = $src GROUP ALL)[0];
} COMMENT 'Rebuild the data gaps (>= gap_min_min) for one source and the next/previous event links on its visits';

DEFINE FUNCTION OVERWRITE fn::geo_gaps($src: record<geo_source>, $which: string, $limit: int) {
    LET $rows = SELECT record::id(id) AS key, gap_start_et, gap_end_et, gap_hm, gap_s, distance_mi, moved, after_night,
                       before_kind, before_address, before_place, before_map_link, before_night_event, before_overnight, before_late_night,
                       after_kind, after_address, after_place, after_map_link, points_in_gap, before, after
                FROM geo_gap WHERE source = $src ORDER BY gap_start_et;
    LET $f = IF $which = 'after_night_moved' THEN array::filter($rows, |$r| $r.after_night AND $r.moved = true)
        ELSE IF $which = 'after_night_same' THEN array::filter($rows, |$r| $r.after_night AND $r.moved = false)
        ELSE IF $which = 'moved' THEN array::filter($rows, |$r| $r.moved = true)
        ELSE IF $which = 'same' THEN array::filter($rows, |$r| $r.moved = false)
        ELSE $rows END;
    RETURN array::slice($f, 0, $limit);
} COMMENT 'Data gaps for one source: all, moved, same, after_night_moved or after_night_same; Eastern times, both ends, next event link';
