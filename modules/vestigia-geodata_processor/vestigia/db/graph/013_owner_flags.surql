-- Vestigia geo graph (analysis/geo2): trips the owner flagged by hand.
-- Byline: Claude Code · Opus 5.5 · 2026-11-11. Owner 17:02-17:04 on the three May 2024 overnight "drives" found by
-- fn::slow_trips: "Those three days are critical and there's a lot of fuckery going on in there. Just flag them" and "Those
-- are like three example days ... for analysis features and tools". The detection is not changed. Uses the existing
-- review_flag / flagged pattern (001, 002); ids are fixed so re-running changes nothing.
-- Claude Code · Opus · 2026-11-13 (step D): the three trips are trip:[...] (the driving_to table was merged into trip); the flags were re-keyed with it.

UPSERT rule:owner_flag CONTENT { value: true,
    description: 'Flagged by the owner by hand: a record that matters to the case and is a worked example for building analysis tools. detail.days = the Eastern dates it covers; note = the owner words' };

FOR $t IN [
    { trip: trip:['6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374', d'2024-05-02T03:01:25Z', 18580], days: ['2024-05-01', '2024-05-02'],
      route: '11057 Kasteel Ct, Clio -> 7127 N Dort Hwy, Mount Morris; 17h 32m against Radar 9m' },
    { trip: trip:['6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374', d'2024-05-08T03:33:32Z', 18689], days: ['2024-05-07', '2024-05-08'],
      route: '11081 Varna St, Clio -> 3133 W Wilson Rd, Clio; 16h 35m against Radar 1m' },
    { trip: trip:['6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374', d'2024-05-28T02:50:24Z', 19075], days: ['2024-05-27', '2024-05-28'],
      route: '11278 N Jennings Rd, Clio -> 11375 Colonial Woods Dr, Clio; 14h 52m against Radar 2m' }
] {
    LET $f = type::record('review_flag', ['owner_flag', $t.trip]);
    UPSERT $f MERGE { rule: rule:owner_flag, about: $t.trip, reviewed: false,
        detail: { days: $t.days, route: $t.route, found_by: 'fn::slow_trips (Radar ratio)', use: 'example day for building analysis tools',
                  verdict: 'Owner 2026-11-11 17:38: the trip is real; its long duration holds stops Google did not classify as visits (unclassified stops), not a data error' },
        note: 'Owner 2026-11-11: those three days are critical and there is a lot going on in there; she was up to something. Analyse the individual points later.' };
    LET $tr = $t.trip;
    IF array::len(SELECT VALUE id FROM flagged WHERE in = $tr AND out = $f) = 0 { RELATE $tr->flagged->$f; };
};
