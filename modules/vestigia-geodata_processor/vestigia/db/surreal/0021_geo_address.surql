-- Vestigia geo: one read that returns every address provider's answer for a record, side by side.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004 (geo_place), 0020 (geo_radar parts, match table).
--
-- Owner, 2026-11-10 20:18-20:19: the old tools were CSV based, so display and priority choices were hard coded; here
-- they "can be joined by query or function on demand ... that way i can [show] one or all address providers for
-- comparison and validation".
-- So nothing about which provider wins, how an address is displayed, or what counts as a disagreement is stored. The
-- stored facts are the calls (geo_radar), the Google place details (geo_place) and the match rows (geo_radar_match).
-- This function joins them when asked. The address columns on geo_visit_d / geo_point_d / geo_activity_d are a cache of
-- the Radar block at default settings, kept only so tables and the map read fast.
--
--   fn::geo_address($rec, { role, providers, prefer, confirm_m, disagree_m })
--     $rec        a geo_visit, geo_activity or geo_point record
--     role        'visit' | 'point' | 'activity_start' | 'activity_end' (default: by table; an activity defaults to its start)
--     providers   which to return, default ['radar', 'google']
--     prefer      'radar' | 'google': also return that provider's block (or the other when it has none) as `preferred`.
--                 No default: without it nothing is preferred.
--     confirm_m   a Radar match counts as confirmed when the record is within this many metres of the coordinate sent (default 20)
--     disagree_m  providers disagree when their returned points are further apart than this (default 50)
-- Adding a provider means storing its answers and adding its block here; no stored row changes.

USE NS analysis DB geo;

DEFINE FUNCTION OVERWRITE fn::geo_address($rec: record, $opts: option<object>) {
    LET $o = $opts ?? {};
    LET $tb = meta::tb($rec);
    LET $role = $o.role ?? (IF $tb = 'geo_visit' THEN 'visit' ELSE IF $tb = 'geo_point' THEN 'point' ELSE 'activity_start' END);
    LET $at = IF $role = 'activity_start' THEN $rec.start_location ELSE IF $role = 'activity_end' THEN $rec.end_location ELSE $rec.location END;
    LET $want = $o.providers ?? ['radar', 'google'];
    LET $m = fn::geo_match_of($rec, $role);
    LET $c = $m.out;
    LET $radar = IF 'radar' INSIDE $want AND $c != NONE THEN {
        call_id: $m.call_id, call: $c, called_at: $c.called_at, source: $c.source_file,
        sent_for: $c.request, record_to_sent_m: $m.request_m, confirmed: $m.request_m <= ($o.confirm_m ?? 20),
        returned_point: $c.result, record_to_returned_m: $m.answer_m, layer: $c.layer,
        place_label: $c.place_label, address_label: $c.address_label, number: $c.number, street: $c.street,
        street_address: IF $c.number != NONE AND $c.street != NONE THEN string::concat($c.number, ' ', $c.street) ELSE $c.address_label END,
        city: $c.city, county: $c.county, state_code: $c.state_code, postal_code: $c.postal_code, formatted_address: $c.formatted_address
    } ELSE NONE END;
    LET $p = IF $tb = 'geo_visit' AND $rec.place_id != NONE THEN type::record('geo_place', $rec.place_id) ELSE NONE END;
    LET $google = IF 'google' INSIDE $want AND $p != NONE AND $p.source_file != NONE AND $p.empty != true THEN {
        place_id: $rec.place_id, place: $p, name: $p.name, formatted_address: $p.address, types: $p.types, url: $p.url,
        returned_point: $p.location,
        record_to_returned_m: IF $p.location != NONE AND $at != NONE THEN math::fixed(geo::distance($at, $p.location), 1) ELSE NONE END
    } ELSE NONE END;
    LET $apart = IF $radar != NONE AND $google != NONE AND $c.result != NONE AND $p.location != NONE
        THEN math::fixed(geo::distance($c.result, $p.location), 1) ELSE NONE END;
    RETURN { record: $rec, role: $role, at: $at,
             providers: { radar: $radar, google: $google },
             compare: { radar_to_google_m: $apart, disagree: IF $apart != NONE THEN $apart > ($o.disagree_m ?? 50) ELSE NONE END },
             preferred: IF $o.prefer = NONE THEN NONE ELSE IF $o.prefer = 'google' THEN ($google ?? $radar) ELSE ($radar ?? $google) END };
} COMMENT 'Every address provider for one record, side by side: the Radar call it matches (UUID, parts, both distances, confirmed within confirm_m) and, for a visit, the Google place details, with the distance between their points and a disagree flag. Options: role, providers, prefer, confirm_m, disagree_m. Read-only; nothing about priority or display is stored';

DEFINE FUNCTION OVERWRITE fn::geo_address_check($src: record<geo_source>, $opts: option<object>) {
    LET $o = $opts ?? {};
    LET $rows = SELECT of AS visit, date_local, fn::geo_address(of, $o) AS a FROM geo_visit_d
                WHERE source = $src AND level0 = true
                  AND ($o.from = NONE OR of.start_utc >= $o.from) AND ($o.to = NONE OR of.start_utc < $o.to);
    LET $flat = SELECT visit, date_local, a.providers.radar.formatted_address AS radar_address, a.providers.radar.place_label AS radar_place,
                       a.providers.google.name AS google_name, a.providers.google.formatted_address AS google_address,
                       a.providers.radar.record_to_returned_m AS radar_m, a.providers.google.record_to_returned_m AS google_m,
                       a.compare.radar_to_google_m AS apart_m, a.compare.disagree AS disagree,
                       a.providers.radar = NONE AS no_radar, a.providers.google = NONE AS no_google FROM $rows;
    RETURN { visits: array::len($flat), no_radar: array::len(array::filter($flat, |$r| $r.no_radar)), no_google: array::len(array::filter($flat, |$r| $r.no_google)),
             both: array::len(array::filter($flat, |$r| !$r.no_radar AND !$r.no_google)),
             disagree: array::len(array::filter($flat, |$r| $r.disagree = true)),
             rows: array::slice(IF $o.only = 'disagree' THEN array::filter($flat, |$r| $r.disagree = true)
                                ELSE IF $o.only = 'missing' THEN array::filter($flat, |$r| $r.no_radar OR $r.no_google) ELSE $flat END, 0, $o.limit ?? 500) };
} COMMENT 'Top-level visits in any dates with both providers side by side and how far apart their points are: counts of visits with no Radar match, no Google place, both, and disagreeing; rows optionally only the disagreeing or the missing. Options: from, to, only (disagree | missing), limit, plus the fn::geo_address options. Read-only';
