-- Vestigia geo: the trip graph. Places are nodes, a trip from one place to the next is a directed edge.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0002, 0004 (loc_key), 0007, 0009 (geo_location_stats).
--
-- Owner, 2026-11-10 18:15: "have enabled graph integration so we can start discovering patterns that way"; 18:44 "Yes,
-- build it". Shape taken from Liu et al. 2022 (Sci Rep 12:15769): place nodes, directed trip edges weighted by count,
-- duration and straight-line distance. Nothing is trained; one person's record cannot train that paper's model.
--
-- ONE DEFINITION, CALLED FROM EVERYWHERE (owner 15:39): a leg is two consecutive top-level visits. Which visit follows
-- which is a fact of the record, not a setting, so the legs are stored once as graph links (geo_leg: visit -> visit).
-- Every question is then an indexed, grouped read over those links that takes any dates and settings and writes nothing
-- (owner 18:53: memory-safe, never load everything). Only fn::geo_build_legs orders the whole record, once.
--   fn::geo_trip_legs   legs in time order
--   fn::geo_trips       legs grouped into place -> place edges, with how common each is from its start place
--   fn::geo_follows     for one place: where she goes next and where she comes from
--   fn::geo_sequences   runs of 2-5 consecutive places (home -> X -> home), counted
-- geo_trip (place -> place) is only a cache of fn::geo_trips over the whole record, kept so arrow traversal works between
-- places: SELECT ->geo_trip->geo_location_stats.address FROM geo_location_stats:[...].
--
-- Options, all optional (shared by every read function here):
--   from, to       datetimes (UTC) bounding when the leg DEPARTS (the end of the visit it leaves)
--   max_hours      drop legs with more than this many hours between leaving and arriving (none by default: a long
--                  stretch is usually a data gap, and it stays visible as a long duration)
--   include_same   true keeps legs that return to the same place (default false)
--   from_key, to_key   geo_trip_legs: only the legs of one edge (the trips behind a row of geo_trips)
--   min_trips      geo_trips / geo_follows: keep edges with at least this many trips
--   limit          rows returned (geo_trip_legs 2000, geo_trips 500, geo_sequences 200 by default; 0 = all for geo_trips)

USE NS analysis DB geo;

DEFINE TABLE IF NOT EXISTS geo_leg TYPE RELATION IN geo_visit OUT geo_visit SCHEMAFULL
    COMMENT 'One leg per pair of consecutive top-level visits (visit -> next visit), in time order; written by fn::geo_build_legs. The stored fact every trip function reads';
DEFINE FIELD IF NOT EXISTS source     ON geo_leg TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS seq        ON geo_leg TYPE int;
DEFINE FIELD IF NOT EXISTS from_key   ON geo_leg TYPE option<string> COMMENT 'loc_key of the place left';
DEFINE FIELD IF NOT EXISTS to_key     ON geo_leg TYPE option<string> COMMENT 'loc_key of the place reached';
DEFINE FIELD IF NOT EXISTS depart_utc ON geo_leg TYPE datetime COMMENT 'End of the visit left';
DEFINE FIELD IF NOT EXISTS arrive_utc ON geo_leg TYPE datetime COMMENT 'Start of the visit reached';
DEFINE FIELD IF NOT EXISTS between_s  ON geo_leg TYPE int COMMENT 'Seconds between leaving and arriving (travel plus any untracked time)';
DEFINE FIELD IF NOT EXISTS miles      ON geo_leg TYPE option<float> COMMENT 'Straight-line miles between the two visits';
DEFINE INDEX IF NOT EXISTS geo_leg_time ON geo_leg FIELDS source, depart_utc;
DEFINE INDEX IF NOT EXISTS geo_leg_from ON geo_leg FIELDS source, from_key;
DEFINE INDEX IF NOT EXISTS geo_leg_to   ON geo_leg FIELDS source, to_key;

-- The one place the whole record is ordered. array::windows pairs each visit with the next; its result is a few MiB for
-- 6,584 visits, which is why surreal-analysis runs with SURREAL_GENERATION_ALLOCATION_LIMIT=24 (16 MiB).
DEFINE FUNCTION OVERWRITE fn::geo_build_legs($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $v = SELECT of AS visit, loc_key, start_local, of.start_utc AS s, of.end_utc AS e, of.location AS p
             FROM geo_visit_d WHERE source = $src AND level0 = true ORDER BY start_local;
    DELETE geo_leg WHERE source = $src RETURN NONE;
    INSERT RELATION INTO geo_leg (array::map(array::windows($v, 2), |$w, $i| ({
        id: type::record('geo_leg', [$sha, $i]), in: $w[0].visit, out: $w[1].visit, source: $src, seq: $i,
        from_key: $w[0].loc_key, to_key: $w[1].loc_key, depart_utc: $w[0].e, arrive_utc: $w[1].s,
        between_s: duration::secs($w[1].s - $w[0].e),
        miles: IF $w[0].p != NONE AND $w[1].p != NONE THEN math::fixed(geo::distance($w[0].p, $w[1].p) / 1609.344, 2) ELSE NONE END
    }))) RETURN NONE;
    RETURN (SELECT count() AS legs, count(from_key != to_key) AS to_another_place, count(from_key = to_key) AS same_place, math::max(between_s) AS longest_s
            FROM geo_leg WHERE source = $src GROUP ALL)[0];
} COMMENT 'Rebuild geo_leg (visit -> next visit) for one source. The only step that orders the whole record; run after visits or loc_keys change, then fn::geo_build_trips';

DEFINE FUNCTION OVERWRITE fn::geo_trip_legs($src: record<geo_source>, $opts: option<object>) {
    LET $o = $opts ?? {};
    LET $sha = record::id($src);
    RETURN SELECT seq, from_key, to_key, in AS from_visit, out AS to_visit, depart_utc, arrive_utc, between_s, miles,
                  fn::geo_et(fn::geo_local(depart_utc)) AS depart_et, fn::geo_et(fn::geo_local(arrive_utc)) AS arrive_et, fn::geo_hm(between_s) AS between_hm,
                  type::record('geo_location_stats', [$sha, from_key]).address AS from_address,
                  type::record('geo_location_stats', [$sha, from_key]).google_place_name AS from_place,
                  type::record('geo_location_stats', [$sha, to_key]).address AS to_address,
                  type::record('geo_location_stats', [$sha, to_key]).google_place_name AS to_place,
                  type::record('geo_location_stats', [$sha, to_key]).map_link AS to_map_link
           FROM geo_leg WHERE source = $src AND from_key != NONE AND to_key != NONE
             AND ($o.from = NONE OR depart_utc >= $o.from) AND ($o.to = NONE OR depart_utc < $o.to)
             AND ($o.from_key = NONE OR from_key = $o.from_key) AND ($o.to_key = NONE OR to_key = $o.to_key)
             AND ($o.include_same = true OR from_key != to_key) AND ($o.max_hours = NONE OR between_s <= $o.max_hours * 3600)
           ORDER BY depart_utc LIMIT ($o.limit ?? 2000);
} COMMENT 'Legs (visit -> next visit) for one source, in time order: both places (key, address, name), both visits, depart/arrive (UTC and Eastern), time between, straight-line miles. Options: from, to, from_key, to_key (one edge), max_hours, include_same, limit. Read-only';

DEFINE FUNCTION OVERWRITE fn::geo_trips($src: record<geo_source>, $opts: option<object>) {
    LET $o = $opts ?? {};
    LET $sha = record::id($src);
    LET $edges = SELECT from_key, to_key, count() AS trips, <int> math::round(math::mean(between_s)) AS avg_s, <int> math::round(math::median(between_s)) AS median_s,
                        math::fixed(math::mean(miles), 2) AS avg_mi, time::min(depart_utc) AS first_utc, time::max(depart_utc) AS last_utc
                 FROM geo_leg WHERE source = $src AND from_key != NONE AND to_key != NONE
                   AND ($o.from = NONE OR depart_utc >= $o.from) AND ($o.to = NONE OR depart_utc < $o.to)
                   AND ($o.include_same = true OR from_key != to_key) AND ($o.max_hours = NONE OR between_s <= $o.max_hours * 3600)
                 GROUP BY from_key, to_key;
    LET $left = object::from_entries((SELECT VALUE [from_key, n] FROM (SELECT from_key, math::sum(trips) AS n FROM $edges GROUP BY from_key)));
    LET $rows = SELECT from_key, to_key, trips, math::fixed(trips * 100.0 / $left[from_key], 1) AS share_pct,
                       avg_s, fn::geo_hm(avg_s) AS avg_hm, median_s, fn::geo_hm(median_s) AS median_hm, avg_mi,
                       fn::geo_et(fn::geo_local(first_utc)) AS first_et, fn::geo_et(fn::geo_local(last_utc)) AS last_et,
                       type::record('geo_location_stats', [$sha, from_key]).address AS from_address,
                       type::record('geo_location_stats', [$sha, from_key]).google_place_name AS from_place,
                       type::record('geo_location_stats', [$sha, to_key]).address AS to_address,
                       type::record('geo_location_stats', [$sha, to_key]).google_place_name AS to_place,
                       type::record('geo_location_stats', [$sha, to_key]).map_link AS to_map_link
                FROM $edges WHERE trips >= ($o.min_trips ?? 1) ORDER BY trips DESC, from_key, to_key;
    RETURN { legs: math::sum($edges.trips), places_left: array::len(object::keys($left)), edges: array::len($rows),
             rows: IF $o.limit = 0 THEN $rows ELSE array::slice($rows, 0, $o.limit ?? 500) END };
} COMMENT 'The trip graph for one source in any dates: place -> place edges with trips, share_pct (of all departures from the start place; a low share is an unusual trip), average and median time between, average straight-line miles, first and last date. Options: from, to, max_hours, include_same, min_trips, limit (0 = all). Read-only';

DEFINE FUNCTION OVERWRITE fn::geo_follows($src: record<geo_source>, $loc_key: string, $opts: option<object>) {
    LET $o = object::extend($opts ?? {}, { limit: 0 });
    LET $sha = record::id($src);
    LET $all = fn::geo_trips($src, $o).rows;
    LET $p = type::record('geo_location_stats', [$sha, $loc_key]);
    RETURN { loc_key: $loc_key, address: $p.address, place: $p.google_place_name, visits: $p.visits,
             next: array::filter($all, |$r| $r.from_key = $loc_key), previous: array::filter($all, |$r| $r.to_key = $loc_key) };
} COMMENT 'For one place: next = where she goes from it, previous = where she comes to it from; each an edge row of fn::geo_trips, most frequent first. Same options. Read-only';

DEFINE FUNCTION OVERWRITE fn::geo_sequences($src: record<geo_source>, $opts: option<object>) {
    LET $o = $opts ?? {};
    LET $sha = record::id($src);
    LET $n = math::clamp($o.length ?? 3, 2, 5);
    -- A run of N places is N-1 legs in a row: follow the graph from each leg (visit -> leg -> visit -> leg ...).
    LET $chains = SELECT depart_utc, from_key, to_key, arrive_utc,
                         IF $n >= 3 THEN (out->geo_leg)[0] END AS l2,
                         IF $n >= 4 THEN (out->geo_leg->geo_visit->geo_leg)[0] END AS l3,
                         IF $n >= 5 THEN (out->geo_leg->geo_visit->geo_leg->geo_visit->geo_leg)[0] END AS l4
                  FROM geo_leg WHERE source = $src AND ($o.from = NONE OR depart_utc >= $o.from) AND ($o.to = NONE OR depart_utc < $o.to);
    LET $runs = SELECT array::slice([from_key, to_key, l2.to_key, l3.to_key, l4.to_key], 0, $n) AS seq, depart_utc AS first_utc,
                       [arrive_utc, l2.arrive_utc, l3.arrive_utc, l4.arrive_utc][$n - 2] AS last_utc
                FROM $chains;
    LET $kept = SELECT seq, first_utc, duration::secs(last_utc - first_utc) AS span_s FROM $runs
                WHERE last_utc != NONE AND NONE NOTINSIDE seq
                  AND array::all(array::windows(seq, 2), |$p| $p[0] != $p[1])
                  AND ($o.through = NONE OR $o.through INSIDE seq)
                  AND ($o.max_hours = NONE OR duration::secs(last_utc - first_utc) <= $o.max_hours * 3600);
    LET $g = SELECT seq, count() AS times, <int> math::round(math::median(span_s)) AS median_span_s, time::min(first_utc) AS first_utc, time::max(first_utc) AS last_utc
             FROM $kept GROUP BY seq;
    LET $rows = SELECT seq, times, fn::geo_hm(median_span_s) AS median_span_hm,
                       fn::geo_et(fn::geo_local(first_utc)) AS first_et, fn::geo_et(fn::geo_local(last_utc)) AS last_et,
                       array::map(seq, |$k| type::record('geo_location_stats', [$sha, $k]).address ?? type::record('geo_location_stats', [$sha, $k]).google_place_name ?? $k) AS places
                FROM $g WHERE times >= ($o.min_times ?? 2) ORDER BY times DESC, seq;
    RETURN { length: $n, runs: array::len($kept), distinct: array::len($g), rows: array::slice($rows, 0, $o.limit ?? 200) };
} COMMENT 'Runs of N consecutive places (length 2-5, default 3) and how many times each run happened, with the median time from leaving the first to reaching the last, and its first and last date. Options: from, to, length, through (a loc_key the run must include), max_hours (whole run), min_times (default 2), limit. Read-only';

-- The cache: one edge per place pair over the whole record, as a graph relation between the place-statistics rows.
DEFINE TABLE IF NOT EXISTS geo_trip TYPE RELATION IN geo_location_stats OUT geo_location_stats SCHEMAFULL
    COMMENT 'Trip graph cache: place -> place edges over the whole record, written by fn::geo_build_trips from fn::geo_trips. Ask fn::geo_trips for other dates or settings';
DEFINE FIELD IF NOT EXISTS source    ON geo_trip TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS trips     ON geo_trip TYPE int;
DEFINE FIELD IF NOT EXISTS share_pct ON geo_trip TYPE float COMMENT 'Percent of all departures from the start place that go to this place';
DEFINE FIELD IF NOT EXISTS avg_s     ON geo_trip TYPE int;
DEFINE FIELD IF NOT EXISTS avg_hm    ON geo_trip TYPE string VALUE fn::geo_hm(avg_s);
DEFINE FIELD IF NOT EXISTS median_s  ON geo_trip TYPE int;
DEFINE FIELD IF NOT EXISTS median_hm ON geo_trip TYPE string VALUE fn::geo_hm(median_s);
DEFINE FIELD IF NOT EXISTS avg_mi    ON geo_trip TYPE option<float>;
DEFINE FIELD IF NOT EXISTS first_et  ON geo_trip TYPE string;
DEFINE FIELD IF NOT EXISTS last_et   ON geo_trip TYPE string;
DEFINE INDEX IF NOT EXISTS geo_trip_src ON geo_trip FIELDS source, trips;

DEFINE FUNCTION OVERWRITE fn::geo_build_trips($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $rows = fn::geo_trips($src, { limit: 0 }).rows;
    DELETE geo_trip WHERE source = $src RETURN NONE;
    INSERT RELATION INTO geo_trip (SELECT type::record('geo_trip', [$sha, from_key, to_key]) AS id,
            type::record('geo_location_stats', [$sha, from_key]) AS in, type::record('geo_location_stats', [$sha, to_key]) AS out,
            $src AS source, trips, share_pct, <int> avg_s AS avg_s, <int> median_s AS median_s, avg_mi, first_et, last_et
        FROM $rows) RETURN NONE;
    RETURN (SELECT count() AS edges, math::sum(trips) AS trips, math::max(trips) AS most_trips FROM geo_trip WHERE source = $src GROUP ALL)[0];
} COMMENT 'Rebuild the geo_trip cache for one source from fn::geo_trips over the whole record (run after fn::geo_build_legs or when place statistics change)';
