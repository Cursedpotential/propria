-- Vestigia geo: normalization functions. One per address provider; each turns that provider's raw response into the
-- same set of fields, so providers can be shown side by side and compared field by field.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10; status line Claude Code · Opus 5.5 · 2026-11-16
-- STATUS 2026-11-16: NOT installed on live analysis/geo (INFO FOR DB read back: no fn::geo_norm*). Written and validated
-- 2026-11-11, never applied; nothing calls these. Apply only with Matt's go-ahead.
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0020 (fn::geo_radar_address).
--
-- Owner, 2026-11-10 20:21: "write normalization functions ... but radar is stupid easy as it gives individual fields".
-- Nothing is stored by these: they are pure functions of a raw response. The common shape:
--   { provider, place_name, number, street, street_address, city, county, state_code, postal_code, country_code,
--     formatted_address, point, kind, types, parts_from }
--   parts_from = 'provider_fields'           the provider returned each part as its own field (Radar, OpenCage)
--              = 'parsed_formatted_address'  the stored response holds one address string only, so the parts were read
--                                            out of it (the stored Google place details: name, address, geometry, types, url)
-- A part the provider did not return is NONE; nothing is guessed.

USE NS analysis DB geo;

DEFINE FUNCTION OVERWRITE fn::geo_norm_radar($raw: any) {
    LET $a = fn::geo_radar_address($raw);
    RETURN IF $a = NONE THEN NONE ELSE {
        provider: 'radar', place_name: $a.placeLabel, number: $a.number, street: $a.street,
        street_address: $a.addressLabel ?? (IF $a.number != NONE AND $a.street != NONE THEN string::concat($a.number, ' ', $a.street) ELSE NONE END),
        city: $a.city, county: $a.county, state_code: $a.stateCode, postal_code: $a.postalCode, country_code: $a.countryCode,
        formatted_address: $a.formattedAddress, point: $a.geometry, kind: $a.layer, types: NONE, parts_from: 'provider_fields' } END;
} COMMENT 'A Radar reverse-geocode response in the common address shape. Every part is the field Radar returned';

DEFINE FUNCTION OVERWRITE fn::geo_norm_google($raw: any) {
    IF $raw = NONE OR $raw.address = NONE AND $raw.name = NONE { RETURN NONE; };
    -- The stored place details hold one address string: "<street line>, <city>, <ST> <zip>, <country>".
    LET $parts = IF $raw.address != NONE THEN array::map(string::split($raw.address, ','), |$s| string::trim($s)) ELSE [] END;
    LET $n = array::len($parts);
    LET $sz = IF $n >= 2 THEN array::filter(string::split($parts[$n - 2], ' '), |$s| $s != '') ELSE [] END;
    LET $line = IF $n >= 4 THEN array::join(array::slice($parts, 0, $n - 3), ', ') ELSE NONE END;
    LET $words = IF $line != NONE THEN string::split($line, ' ') ELSE [] END;
    LET $numbered = array::len($words) > 1 AND string::matches($words[0], '^[0-9]+[A-Za-z]?$');
    LET $loc = $raw.geometry.location;
    RETURN {
        provider: 'google', place_name: $raw.name,
        number: IF $numbered THEN $words[0] ELSE NONE END,
        street: IF $numbered THEN array::join(array::slice($words, 1), ' ') ELSE $line END,
        street_address: $line,
        city: IF $n >= 3 THEN $parts[$n - 3] ELSE NONE END, county: NONE,
        state_code: $sz[0], postal_code: $sz[1],
        country_code: IF $n >= 1 THEN (IF $parts[$n - 1] = 'USA' THEN 'US' ELSE $parts[$n - 1] END) ELSE NONE END,
        formatted_address: $raw.address,
        point: IF $loc != NONE THEN <geometry<point>> { type: 'Point', coordinates: [$loc.lng, $loc.lat] } ELSE NONE END,
        kind: $raw.types[0], types: $raw.types, parts_from: 'parsed_formatted_address' };
} COMMENT 'A stored Google place-details record in the common address shape. Google returned one address string here, so number, street, city, state and postal code are read out of it (parts_from says so); name, point and types are Google fields';

DEFINE FUNCTION OVERWRITE fn::geo_norm_opencage($raw: any) {
    LET $r = $raw.results[0];
    LET $c = $r.components;
    RETURN IF $r = NONE THEN NONE ELSE {
        provider: 'opencage', place_name: $c[$c._type] ?? NONE, number: $c.house_number, street: $c.road,
        street_address: IF $c.house_number != NONE AND $c.road != NONE THEN string::concat($c.house_number, ' ', $c.road) ELSE $c.road END,
        city: $c.city ?? $c.town ?? $c.village ?? $c.hamlet, county: $c.county, state_code: $c.state_code, postal_code: $c.postcode,
        country_code: IF $c.country_code != NONE THEN string::uppercase($c.country_code) ELSE NONE END,
        formatted_address: $r.formatted,
        point: IF $r.geometry != NONE THEN <geometry<point>> { type: 'Point', coordinates: [$r.geometry.lng, $r.geometry.lat] } ELSE NONE END,
        kind: $c._type, types: NONE, parts_from: 'provider_fields' } END;
} COMMENT 'An OpenCage response in the common address shape, from its components object. NOT YET RUN against a real OpenCage response: no OpenCage answer is stored';

DEFINE FUNCTION OVERWRITE fn::geo_norm($provider: string, $raw: any) {
    RETURN IF $provider = 'radar' THEN fn::geo_norm_radar($raw)
        ELSE IF $provider = 'google' THEN fn::geo_norm_google($raw)
        ELSE IF $provider = 'opencage' THEN fn::geo_norm_opencage($raw)
        ELSE NONE END;
} COMMENT 'A raw provider response in the common address shape: provider is radar | google | opencage';

DEFINE FUNCTION OVERWRITE fn::geo_norm_compare($a: any, $b: any, $disagree_m: option<number>) {
    IF $a = NONE OR $b = NONE { RETURN NONE; };
    LET $same = |$x: any, $y: any| IF $x = NONE OR $y = NONE THEN NONE ELSE string::lowercase(<string> $x) = string::lowercase(<string> $y) END;
    LET $apart = IF $a.point != NONE AND $b.point != NONE THEN math::fixed(geo::distance($a.point, $b.point), 1) ELSE NONE END;
    RETURN { a: $a.provider, b: $b.provider, points_apart_m: $apart,
             disagree: IF $apart != NONE THEN $apart > ($disagree_m ?? 50) ELSE NONE END,
             same_number: $same($a.number, $b.number), same_street: $same($a.street, $b.street),
             same_city: $same($a.city, $b.city), same_postal_code: $same($a.postal_code, $b.postal_code) };
} COMMENT 'Two normalized addresses compared: metres between their points, a disagree flag at disagree_m (default 50), and whether number, street, city and postal code are the same (NONE when either side lacks the part)';
