-- Vestigia geo graph (analysis/geo2): expected trip times from Radar routing, stored whole (owner 2026-11-11 14:18-14:20:
-- "for paths or activities we could utilize Radar"; "yes approve" the 5,886 calls on the test key).
-- Byline: Claude Code · Opus 5.5 · 2026-11-11; Claude Code · Opus · 2026-11-13 (reads now take their scope from
-- fn::scope: fn::route_orders takes an optional $o with export / person / format). Looked up: docs.radar.com/api Routing > Distance (origin, destination,
-- modes, units, departureTime for historical traffic; duration.value is minutes, distance.value metres with units=metric).

DEFINE TABLE IF NOT EXISTS route_estimate SCHEMAFULL
    COMMENT "One Radar route/distance answer. id = [from key, to key, mode, Eastern hour 0-23]; keys are the 4-decimal text sent. Written by ops/radar_route.py";
DEFINE FIELD OVERWRITE sent        ON route_estimate TYPE object FLEXIBLE COMMENT "origin, destination, modes, units, departureTime exactly as sent";
DEFINE FIELD OVERWRITE status      ON route_estimate TYPE int;
DEFINE FIELD OVERWRITE called_at   ON route_estimate TYPE datetime;
DEFINE FIELD OVERWRITE raw         ON route_estimate TYPE option<object> FLEXIBLE COMMENT "The whole response";
DEFINE FIELD OVERWRITE duration_s  ON route_estimate TYPE option<float> COMMENT "Radar duration for the mode, in seconds (Radar returns minutes)";
DEFINE FIELD OVERWRITE distance_m  ON route_estimate TYPE option<float> COMMENT "Radar route distance for the mode, metres";
DEFINE FIELD OVERWRITE geodesic_m  ON route_estimate TYPE option<float> COMMENT "Radar straight-line distance, metres";

-- The trips the caller asks about: one row per distinct [from key, to key, mode, hour], with the first trip's start as the
-- departure time sent. Mode: driving and unknown trips -> car, walking -> foot, cycling -> bike.
DEFINE FUNCTION OVERWRITE fn::route_orders($o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $sel = |$t: string, $mode: string| (SELECT fn::key4(from_point ?? from.point) AS a, fn::key4(to_point ?? out.point) AS b, $mode AS mode,
                                                   time::hour(fn::local(start)) AS h, start, distance_m
                                            FROM type::table($t) WHERE record::id(id)[0] INSIDE $xs AND (from_point ?? from.point) != NONE AND (to_point ?? out.point) != NONE AND (distance_m ?? 0) >= 200);
    LET $all = array::concat(array::concat($sel('driving_to', 'car'), $sel('walking_to', 'foot')), array::concat($sel('cycling_to', 'bike'), $sel('travelled_to', 'car')));
    RETURN SELECT a, b, mode, h, time::min(start) AS departure, count() AS trips FROM $all GROUP BY a, b, mode, h;
} COMMENT "Distinct trip start/end key pairs by mode and Eastern hour (trips of 200 m or more) of the exports in scope ($o: export / person / format; every export when none), with the earliest trip start as the departure time to send";
