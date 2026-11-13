-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): address search for the radius picker. Searches every address any recorded point,
-- visit spot or Google place resolved to, not only visited places (owner 2026-11-11: the radius must work for points;
-- "5109 Blue Water Ct" was a GPS fix's address and the visited-places search could not find it).
-- Byline: Claude Code · Opus 5.5 · 2026-11-11. Looked up: functions/string (string::lowercase, string::contains).

DEFINE FUNCTION OVERWRITE fn::address_search($q: string, $limit: option<int>, $o: option<object>) {
    LET $n = string::lowercase(string::trim($q));
    IF string::len($n) < 3 { RETURN []; };
    -- Radar answers: one row per distinct formatted address, with the point Radar gave and how many records resolved to it
    LET $radar = SELECT radar.hits[0].formattedAddress AS address, radar.hits[0].point AS point, count(<-resolved_to) AS records, 'radar' AS source
                 FROM address WHERE radar.hits[0].formattedAddress != NONE AND string::contains(string::lowercase(radar.hits[0].formattedAddress), $n);
    -- Google places: name or address
    LET $google = SELECT string::concat(name ?? '', IF address != NONE THEN string::concat(' · ', address) ELSE '' END) AS address, point, count(<-listed_as) AS records, 'google' AS source
                  FROM place WHERE point != NONE AND (string::contains(string::lowercase(name ?? ''), $n) OR string::contains(string::lowercase(address ?? ''), $n));
    LET $known = IF fn::location_overlay_active($o) THEN (SELECT place_id, label, address, <geometry<point>> point AS point, records FROM fn::location_search_places($o)
        WHERE string::contains(string::lowercase(label ?? ''), $n) OR string::contains(string::lowercase(address ?? ''), $n)) ELSE [] END;
    LET $verified = SELECT place_id, string::concat(label, IF address != NONE THEN string::concat(' · ', address) ELSE '' END) AS address,
                           point, records, ['verified'] AS sources FROM $known;
    LET $all = array::concat($radar, $google);
    -- one row per address text, keeping the most-used point
    LET $sorted = SELECT * FROM $all ORDER BY records DESC;
    LET $recorded_results = array::slice((SELECT address, array::first(array::group([point])) AS point, math::sum(records) AS records, array::distinct(array::group([source])) AS sources
                         FROM $sorted GROUP BY address ORDER BY records DESC), 0, $limit ?? 15);
    RETURN fn::location_result((array::slice(array::concat($verified, $recorded_results), 0, $limit ?? 15)), $o);
} COMMENT 'Addresses and Google places whose text contains the query (3+ characters): every address any GPS fix, visit spot or trip end resolved to, with its point and how many records resolved there, most-used first';
