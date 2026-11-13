-- Vestigia geo graph (analysis/geo2): stored GPS steps, one row per consecutive pair of fixes inside one path.
-- Byline: Claude Code · Opus 5.5 · 2026-11-11 (next link added 2026-11-11); Claude Code · Opus · 2026-11-13 (step B: the
-- Claude Code · Opus · 2026-11-13 (step D): trips are read from the one trip relation (fn::mode_class for car, foot, bike).
-- range builder and fn::build_step_modes take the export and touch only its steps). Owner 14:18-14:19: haversine for point to point, no API calls, full
-- resolution. Replaces recomputing steps on every read (whole record hit the 16 MiB array limit, then a 900 s timeout).
-- Built per path (ORDER BY seq), so no step crosses two paths and no window boundary can drop one.
-- Looked up: functions/geo (geo::distance is haversine metres), functions/array (array::windows), statements/insert.

DEFINE TABLE OVERWRITE track_step SCHEMAFULL
    COMMENT "One step between two consecutive GPS fixes of one path. id = the later fix's id [sha, time, segment, seq]. Rows and path_mps by fn::build_track_steps; mode, mode_source and trip by fn::build_step_modes";
DEFINE FIELD OVERWRITE track       ON track_step TYPE record<track>;
DEFINE FIELD OVERWRITE prev        ON track_step TYPE record<track_point> COMMENT "Earlier fix";
DEFINE FIELD OVERWRITE cur         ON track_step TYPE record<track_point> COMMENT "Later fix";
DEFINE FIELD OVERWRITE t0          ON track_step TYPE datetime;
DEFINE FIELD OVERWRITE t1          ON track_step TYPE datetime;
DEFINE FIELD OVERWRITE p0          ON track_step TYPE geometry<point> COMMENT "Earlier fix, full resolution [lng, lat]";
DEFINE FIELD OVERWRITE p1          ON track_step TYPE geometry<point>;
DEFINE FIELD OVERWRITE m           ON track_step TYPE float COMMENT "Haversine metres between the two fixes";
DEFINE FIELD OVERWRITE s           ON track_step TYPE float COMMENT "Seconds between the two fixes, to the millisecond";
DEFINE FIELD OVERWRITE mps         ON track_step TYPE option<float> COMMENT "m / s; NONE when s = 0";
DEFINE FIELD OVERWRITE path_mps    ON track_step TYPE option<float> COMMENT "Median speed of this path's steps of 100 m or more (all its steps if none), used for the mode when no trip covers the step";
DEFINE FIELD OVERWRITE mode        ON track_step TYPE option<string> COMMENT "car | foot | bike";
DEFINE FIELD OVERWRITE mode_source ON track_step TYPE option<string> COMMENT "trip: the covering trip's mode; speed: path_mps over 3 m/s is car, else foot";
DEFINE FIELD OVERWRITE trip        ON track_step TYPE option<record<trip>> COMMENT "The trip whose start-end span contains the step";
DEFINE FIELD OVERWRITE next        ON track_step TYPE option<record<track_step>> COMMENT "The next step of the same path (the step leaving this one's later fix), in seq order; NONE on a path's last step. Set by fn::build_track_steps";
DEFINE FIELD OVERWRITE t0_et       ON track_step COMPUTED fn::et(t0);
DEFINE FIELD OVERWRITE t1_et       ON track_step COMPUTED fn::et(t1);
DEFINE INDEX OVERWRITE track_step_t0    ON track_step FIELDS t0;
DEFINE INDEX OVERWRITE track_step_track ON track_step FIELDS track;

DEFINE FUNCTION OVERWRITE fn::build_track_steps($tr: record<track>) {
    -- Read and clear by record-id range, never WHERE track = $tr: inside a function the 4.0.1 planner does not use an index
    -- on a parameter (EXPLAIN shows a TableScan), so a WHERE lookup scans the whole table and slows as it grows (live
    -- 2026-11-11: 4 s per path by 2022). Every fix lies inside its path's window (checked: 0 of 39,974 outside), and a
    -- fix id and a step id are both [sha, time, segment, seq], so the window range holds exactly this path's rows. The upper
    -- bound is inclusive on the exact end with maximal segment and seq; an exclusive end + 1ms missed a fix at the end
    -- (live test: 11 of 12), + 1s and the inclusive form found 12.
    -- step C: the window is the path's own first to last fix (Google's block is used nowhere)
    LET $x = record::id($tr)[0]; LET $w0 = $tr.derived.first_fix ?? record::id($tr)[1]; LET $w1 = $tr.derived.last_fix ?? $tr.end;
    LET $p = SELECT id, time, point, seq FROM track_point:[$x, $w0]..=[$x, $w1, 2147483647, 2147483647] WHERE track = $tr ORDER BY seq;
    DELETE track_step:[$x, $w0]..=[$x, $w1, 2147483647, 2147483647] WHERE track = $tr;
    IF array::len($p) < 2 { RETURN 0; };
    LET $raw = array::map(array::windows($p, 2), |$w: any| {
        LET $s = duration::millis($w[1].time - $w[0].time) / 1000f;
        LET $m = geo::distance($w[0].point, $w[1].point);
        RETURN { id: type::record('track_step', record::id($w[1].id)), track: $tr, prev: $w[0].id, cur: $w[1].id,
                 t0: $w[0].time, t1: $w[1].time, p0: $w[0].point, p1: $w[1].point, m: $m, s: $s,
                 mps: IF $s > 0 THEN $m / $s ELSE NONE END };
    });
    LET $long = array::filter($raw, |$r: any| $r.m >= 100 AND $r.mps != NONE).mps;
    LET $ok = array::filter($raw.mps, |$v: any| $v != NONE);
    LET $path_mps = IF array::len($long) > 0 THEN math::median($long) ELSE IF array::len($ok) > 0 THEN math::median($ok) ELSE NONE END;
    -- next: the following step of this path in seq order ($raw is in seq order; past the end the index gives NONE).
    -- Lets readers pair a step with the one leaving its later fix by a record link instead of a whole-window array.
    INSERT INTO track_step array::map($raw, |$r: any, $i: int| object::extend($r, { path_mps: $path_mps, next: $raw[$i + 1].id })) RETURN NONE;
    RETURN array::len($raw);
} COMMENT "Rebuild the stored steps of one path from its fixes in seq order: full-resolution haversine metres, seconds, speed, path median speed, link to the next step; returns the step count";

DEFINE FUNCTION OVERWRITE fn::build_track_steps_range($x: string, $from: datetime, $to: datetime) {
    LET $ids = SELECT VALUE id FROM track:[$x, $from]..[$x, $to];
    RETURN { tracks: array::len($ids), steps: math::sum(array::map($ids, |$t: record<track>| fn::build_track_steps($t))) };
} COMMENT "fn::build_track_steps for every path of export x (sha256 text) whose first fix (the time in its id) falls in [from, to)";

-- Mode: the trip whose span contains the step; first match kept, trips taken in the order the four trip tables were
-- read before step D (car, foot, bike, other; then by id), so a step two trips cover keeps the trip it had. Then, for steps
-- no trip covers, the path's own median speed decides (over 3 m/s: car, else foot). fn::mode_class: unknown modes are car.
DEFINE FUNCTION OVERWRITE fn::build_step_modes($x: string) {
    LET $a = d'1900-01-01T00:00:00Z'; LET $z = d'9999-01-01T00:00:00Z';
    UPDATE track_step:[$x, $a]..[$x, $z] SET mode = NONE, mode_source = NONE, trip = NONE RETURN NONE;
    LET $trips = SELECT id, start, end, fn::mode_class(mode) AS mode, fn::mode_rank(mode) AS rank FROM trip:[$x, $a]..[$x, $z] ORDER BY rank, id;
    FOR $t IN $trips {
        -- id range on the later fix's time (t1), for the same planner reason as in fn::build_track_steps
        LET $a = $t.start; LET $b = $t.end;
        UPDATE track_step:[$x, $a]..=[$x, $b, 2147483647, 2147483647] SET mode = $t.mode, mode_source = 'trip', trip = $t.id
            WHERE t0 >= $t.start AND t0 <= $t.end AND t1 <= $t.end AND trip = NONE RETURN NONE;
    };
    UPDATE track_step:[$x, $a]..[$x, $z] SET mode = IF path_mps > 3 THEN 'car' ELSE 'foot' END, mode_source = 'speed'
        WHERE trip = NONE AND path_mps != NONE RETURN NONE;
    RETURN SELECT mode, mode_source, count() AS steps FROM track_step:[$x, $a]..[$x, $z] GROUP BY mode, mode_source;
} COMMENT "Set mode on every stored step of export x (sha256 text): the covering trip's mode (trips of the same export), else the path's median speed (over 3 m/s car, else foot)";
