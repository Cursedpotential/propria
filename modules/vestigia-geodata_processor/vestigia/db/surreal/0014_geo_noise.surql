-- Vestigia geo: noise flags on GPS points (soft: flagged, never deleted; the map hides them unless "show noise" is on).
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0002, 0004, 0007.
--
-- Owner, 2026-11-10 10:22-10:25: "a function that detects noise and removes it from the visible data… research the best
-- way (Dawarich has a feature)… combine the logic… when they're at a location but it kind of moves around outside of a
-- path… 150 m, make adjustable." Dawarich (PR #2402) soft-flags speed outliers with a sandwich check; here that is one
-- rule beside stationary-jitter rules, because most noise in this export is drift while she is staying somewhere.
--
-- Noise reasons, in priority order (one per point):
--   duplicate          the same fix copied at an array edge (geo_point_d.duplicate_of)
--   stay_jitter_visit  inside a top-level visit and within noise_stay_radius_m of the visit's place
--   stay_jitter_between  between two top-level visits at the same place (within the radius of each other) and within
--                      the radius of it: Google split one stay because the fix drifted (found at 11090 Varna St)
--   stay_jitter_edge   outside a visit but within the radius of the place she just left or is about to arrive at
--                      (47 of the 95 points left near Varna St in April 2024 were these)
--   stay_jitter_cluster  every point within +-noise_stay_window_min is within noise_stay_radius_m of their median (a stay
--                      Google did not label)
-- Never noise: a point inside a visit but farther than dd_far_m (500 m): a DRAFT dual-device candidate, kept visible.
-- stay_center is where the map draws the stay instead of the jittering points.
--
-- Twins (owner 2026-11-10 10:29: "dual device where she has both phones on her… both readings will track within just a
-- few meters, maybe 15-20 meters… will pretty much look like duplicates"). Checked on her export the same day: the two
-- phones do not write separate tracks (3 minutes of 35,629 have points from two arrays); near-copies sit inside one
-- array as two fixes in the same minute a few metres apart (84 pairs at 0-20 m, 27 at 20-50 m). A point whose previous
-- fix in its array is within twin_window_s and 0 < distance <= twin_max_m gets twin_of / twin_m. Twin is its own label,
-- independent of noise: a twin may also be stay jitter (hidden on the map), but it stays counted and queryable as a
-- dual-device signal. Exact 0 m copies stay 'duplicate' (3,156, all within one array).
--
-- Flips are not noise (owner 10:33: "the far apart ones will be when she left the other phone with our daughter. That is
-- the significant part"). Dawarich's sandwich check (impossible speed into and out of a point, normal speed between its
-- neighbours) finds a fix that jumps away and back; in a two-phone file that is the other phone. It sets flip = true and
-- flip_m (the jump), never noise. Time steps under a minute count as one minute (the export records minutes).

USE NS analysis DB geo;

INSERT IGNORE INTO geo_parameter [
    { id: 'noise_stay_radius_m', value: 150, description: 'Stationary jitter: points within this many metres of the stay are drift (owner 2026-11-10: 150 m, adjustable)', plausible_range: '50-300' },
    { id: 'noise_stay_window_min', value: 10, description: 'Stationary jitter outside visits: minutes either side a point is compared with', plausible_range: '5-20' },
    { id: 'noise_stay_min_points', value: 3, description: 'Stationary jitter outside visits: points needed in the window to call it a stay', plausible_range: '3-6' },
    { id: 'noise_spike_min_m', value: 300, description: 'Flip: the jump to and from the point must be at least this many metres', plausible_range: '200-1000' },
    { id: 'twin_max_m', value: 20, description: 'Twin (both phones on her): the previous fix within this many metres (owner 2026-11-10: 15-20 m)', plausible_range: '10-50' },
    { id: 'twin_window_s', value: 0, description: 'Twin: seconds between the two fixes (0 = the same minute; the export records minutes)', plausible_range: '0-60' }
];

DEFINE FIELD IF NOT EXISTS noise        ON geo_point_d TYPE option<bool> COMMENT 'Soft noise flag (hidden on the map unless shown); never deleted';
DEFINE FIELD IF NOT EXISTS noise_reason ON geo_point_d TYPE option<string> COMMENT 'duplicate | stay_jitter_visit | stay_jitter_between | stay_jitter_edge | stay_jitter_cluster';
DEFINE FIELD IF NOT EXISTS flip         ON geo_point_d TYPE option<bool> COMMENT 'Jumps away and back at impossible speed: likely the other phone (dual-device signal, never noise)';
DEFINE FIELD IF NOT EXISTS flip_m       ON geo_point_d TYPE option<float> COMMENT 'Metres the flip jumps from the previous fix';
DEFINE FIELD IF NOT EXISTS stay_center  ON geo_point_d TYPE option<geometry<point>> COMMENT 'Where the stay is drawn instead of this jittering point';
DEFINE FIELD IF NOT EXISTS twin_of      ON geo_point_d TYPE option<record<geo_point>> COMMENT 'Near-copy of this earlier fix (both phones on her); a dual-device signal, never noise';
DEFINE FIELD IF NOT EXISTS twin_m       ON geo_point_d TYPE option<float> COMMENT 'Metres to twin_of';
DEFINE INDEX IF NOT EXISTS geo_point_d_twin ON geo_point_d FIELDS source, twin_of;
DEFINE FIELD IF NOT EXISTS noise_m      ON geo_point_d TYPE option<float> COMMENT 'Smallest same-place radius (metres) at which this point counts as noise: 0 for an exact copy, else its distance from the stay it belongs to; NONE = never noise';
DEFINE INDEX IF NOT EXISTS geo_point_d_noise ON geo_point_d FIELDS source, noise;

-- One test for "the same place" (owner 2026-11-10 12:33: home matching "should use the same function" as the jitter
-- switch). The noise rules and the at-home flag both call it, so one radius (noise_stay_radius_m) decides both.
DEFINE FUNCTION OVERWRITE fn::geo_place_radius_m() {
    RETURN (SELECT VALUE value FROM ONLY geo_parameter:noise_stay_radius_m);
} COMMENT 'Metres within which two fixes count as the same place (geo_parameter:noise_stay_radius_m)';

DEFINE FUNCTION OVERWRITE fn::geo_same_place($a: option<geometry<point>>, $b: option<geometry<point>>) {
    RETURN $a != NONE AND $b != NONE AND geo::distance($a, $b) <= fn::geo_place_radius_m();
} COMMENT 'True when two points are within the place radius: used by the noise rules and the at-home flag';

-- fn::geo_apply_home (recompute home and at_home with this test) is in 0017_geo_home_fixes.surql.

DEFINE FUNCTION OVERWRITE fn::geo_mph($a: geometry<point>, $b: geometry<point>, $dt_s: number) {
    RETURN geo::distance($a, $b) / 1609.344 / (math::max([60, $dt_s]) / 3600.0);
} COMMENT 'Miles per hour between two fixes; a step under a minute counts as one minute (minute-resolution export)';

DEFINE FUNCTION OVERWRITE fn::geo_detect_noise($src: record<geo_source>, $from: datetime, $to: datetime) {
    LET $sha = record::id($src);
    LET $r = fn::geo_place_radius_m();
    LET $win = type::duration(string::concat(<string> (SELECT VALUE value FROM ONLY geo_parameter:noise_stay_window_min), 'm'));
    LET $minpts = (SELECT VALUE value FROM ONLY geo_parameter:noise_stay_min_points);
    LET $vmax = (SELECT VALUE value FROM ONLY geo_parameter:impossible_speed_mph);
    LET $jump = (SELECT VALUE value FROM ONLY geo_parameter:noise_spike_min_m);
    LET $far = (SELECT VALUE value FROM ONLY geo_parameter:dd_far_m);
    LET $tmax = (SELECT VALUE value FROM ONLY geo_parameter:twin_max_m);
    LET $twin_s = (SELECT VALUE value FROM ONLY geo_parameter:twin_window_s);
    LET $back = fn::geo_max_span($src, 'geo_visit');
    FOR $p IN (SELECT VALUE of FROM geo_point_t:[$sha, $from]..[$sha, $to]) {
        LET $d = type::record('geo_point_d', record::id($p));
        LET $t = $p.time_utc;
        LET $loc = $p.location;
        LET $seg = $p.segment_index;
        LET $prev = type::record('geo_point', [$sha, $seg, $p.seq - 1]);
        LET $next = type::record('geo_point', [$sha, $seg, $p.seq + 1]);
        LET $spike = $prev.location != NONE AND $next.location != NONE
            AND geo::distance($prev.location, $loc) >= $jump AND geo::distance($loc, $next.location) >= $jump
            AND fn::geo_mph($prev.location, $loc, time::unix($t) - time::unix($prev.time_utc)) > $vmax
            AND fn::geo_mph($loc, $next.location, time::unix($next.time_utc) - time::unix($t)) > $vmax
            AND fn::geo_mph($prev.location, $next.location, time::unix($next.time_utc) - time::unix($prev.time_utc)) <= $vmax;
        LET $visit = (SELECT VALUE of FROM geo_visit_t:[$sha, $t - $back]..=[$sha, $t, 999999]
                      WHERE level0 = true AND end_utc >= $t ORDER BY id DESC LIMIT 1)[0];
        LET $vdist = IF $visit != NONE THEN geo::distance($loc, $visit.location) ELSE NONE END;
        LET $pv = (SELECT VALUE of FROM geo_visit_t:[$sha, $t - $back]..=[$sha, $t, 999999] WHERE level0 = true ORDER BY id DESC LIMIT 1)[0];
        LET $nv = (SELECT VALUE of FROM geo_visit_t:[$sha, $t]..[$sha, $t + $back] WHERE level0 = true LIMIT 1)[0];
        LET $between = $visit = NONE AND $pv != NONE AND $nv != NONE AND fn::geo_same_place($pv.location, $nv.location)
            AND fn::geo_same_place($loc, $pv.location);
        LET $edge_p = $visit = NONE AND $pv != NONE AND fn::geo_same_place($loc, $pv.location);
        LET $edge_n = $visit = NONE AND $nv != NONE AND fn::geo_same_place($loc, $nv.location);
        LET $w = SELECT VALUE of.location FROM geo_point_t:[$sha, $t - $win]..=[$sha, $t + $win, 999999, 999999];
        LET $center = IF array::len($w) >= $minpts
            THEN <geometry<point>> [math::median(array::map($w, |$q| $q.coordinates[0])), math::median(array::map($w, |$q| $q.coordinates[1]))]
            ELSE NONE END;
        LET $pd = IF $prev.location != NONE THEN geo::distance($prev.location, $loc) ELSE NONE END;
        LET $twin = $pd != NONE AND $pd > 0 AND $pd <= $tmax AND time::unix($t) - time::unix($prev.time_utc) <= $twin_s;
        LET $cluster = $center != NONE AND math::max(array::map($w, |$q| geo::distance($q, $center))) <= $r;
        -- noise_m: the radius at which this point becomes noise, so the radius can be changed without re-running this
        -- (owner 13:33: "that should have been a function so I could adjust the parameters").
        LET $edge = array::filter([IF $pv != NONE THEN geo::distance($loc, $pv.location) ELSE NONE END, IF $nv != NONE THEN geo::distance($loc, $nv.location) ELSE NONE END], |$x| $x != NONE);
        LET $stay_m = IF $visit != NONE THEN $vdist ELSE IF array::len($edge) > 0 THEN math::min($edge) ELSE NONE END;
        LET $cluster_m = IF $center != NONE AND ($vdist = NONE OR $vdist <= $far) THEN math::max(array::map($w, |$q| geo::distance($q, $center))) ELSE NONE END;
        LET $cand = array::filter([$stay_m, $cluster_m], |$x| $x != NONE AND $x <= $far);
        LET $noise_m = IF $d.duplicate_of != NONE THEN 0 ELSE IF array::len($cand) > 0 THEN math::fixed(math::min($cand), 1) ELSE NONE END;
        LET $reason = IF $d.duplicate_of != NONE THEN 'duplicate'
            ELSE IF $visit != NONE AND fn::geo_same_place($loc, $visit.location) THEN 'stay_jitter_visit'
            ELSE IF $between THEN 'stay_jitter_between'
            ELSE IF $edge_p OR $edge_n THEN 'stay_jitter_edge'
            ELSE IF ($vdist = NONE OR $vdist <= $far) AND $cluster THEN 'stay_jitter_cluster'
            ELSE NONE END;
        UPDATE $d SET noise = $reason != NONE, noise_reason = $reason, noise_m = $noise_m,
            stay_center = IF $reason = 'stay_jitter_visit' THEN $visit.location ELSE IF $reason = 'stay_jitter_between' THEN $pv.location ELSE IF $reason = 'stay_jitter_edge' THEN (IF $edge_p THEN $pv.location ELSE $nv.location END) ELSE IF $reason = 'stay_jitter_cluster' THEN $center ELSE NONE END,
            twin_of = IF $twin THEN $prev ELSE NONE END, twin_m = IF $twin THEN math::fixed($pd, 1) ELSE NONE END,
            flip = $spike, flip_m = IF $spike THEN math::fixed($pd, 1) ELSE NONE END
            RETURN NONE;
    };
    RETURN {
        reasons: (SELECT noise_reason, count() AS n FROM geo_point_d WHERE source = $src AND of.time_utc >= $from AND of.time_utc < $to GROUP BY noise_reason),
        twins: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND twin_of != NONE AND of.time_utc >= $from AND of.time_utc < $to GROUP ALL)[0].n ?? 0,
        flips: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND flip = true AND of.time_utc >= $from AND of.time_utc < $to GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Flag noise and twins on the points of one source in [from, to) (one transaction; run month by month)';

DEFINE FUNCTION OVERWRITE fn::geo_noise_points($src: record<geo_source>, $from: datetime, $to: datetime, $radius_m: number) {
    LET $sha = record::id($src);
    LET $r = math::min([$radius_m, (SELECT VALUE value FROM ONLY geo_parameter:dd_far_m)]);
    LET $rows = SELECT of AS point, code, fn::geo_et(of.time_utc) AS time_et, noise_m, noise_m != NONE AND noise_m <= $r AS noise, noise_reason AS reason_at_default,
                       twin_m, flip, address, place_name, map_link
                FROM geo_point_d WHERE source = $src AND of.time_utc >= $from AND of.time_utc < $to ORDER BY time_et;
    RETURN { radius_m: $r, points: array::len($rows), hidden: array::len(array::filter($rows, |$p| $p.noise)),
             kept: array::len(array::filter($rows, |$p| !$p.noise)), rows: $rows };
} COMMENT 'The noise switch as a function: points of a source in [from, to) with noise decided by the radius you pass (metres; capped at dd_far_m so far-off dual-device fixes are never hidden). Nothing is written';

DEFINE FUNCTION OVERWRITE fn::geo_noise_summary($src: record<geo_source>) {
    RETURN {
        reasons: (SELECT noise_reason, count() AS points FROM geo_point_d WHERE source = $src GROUP BY noise_reason),
        twins: (SELECT count() AS n, count(noise = true) AS also_noise FROM geo_point_d WHERE source = $src AND twin_of != NONE GROUP ALL)[0],
        flips: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND flip = true GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Points per noise reason (NONE = kept) and twin counts';

DEFINE FUNCTION OVERWRITE fn::geo_twins($src: record<geo_source>, $limit: int) {
    RETURN SELECT of AS point, twin_of, twin_m, fn::geo_et(of.time_utc) AS time_et, address, place_name, map_link, noise_reason
           FROM geo_point_d WHERE source = $src AND twin_of != NONE ORDER BY time_et LIMIT $limit;
} COMMENT 'Twin fixes (both phones on her): time, distance to the earlier fix, address and Maps link'; 
