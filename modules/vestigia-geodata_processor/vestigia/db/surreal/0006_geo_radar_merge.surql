-- Vestigia geo: merge the old Radar answers held in PostgreSQL traceiq into geo_radar, with checks.
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004.
--
-- Owner, 2026-11-10 05:37: "Any existing Radar, good Radar or Google data that's available can be
-- merged into the database. All comes from the same place. So as long as it checks out, as long as
-- it's accurate. It can be used."
--
-- Source: traceiq geo.legacy_radar_cache (49,250 rows from 901 files), streamed verbatim into
-- geo_radar_stage by ops/merge_legacy_radar.sh on ovh-files. Four row shapes:
--   raw_response  {api_type, coordinates{lat,lng}, request_params, response_data{addresses}, ...}
--   csv           {request_lat, request_lng, response_lat, response_lng, formatted_address, ...}
--   cache_json    {key: "lat,lng", value: [address objects] | ""}
--   address_only  {lat, lng, address, label}  (request coordinate and Radar's address, no point)
-- Google needs nothing: the old google_place_cache is the same file already loaded (sha256 b34be550…).
--
-- Checks (Claude's proposal, not owner rules; thresholds in geo_parameter):
--   answered    the copy carries an address; an empty cache value is kept as 'no_answer', never merged
--   agree       a copy with a point lies within radar_copy_agree_m of the chosen answer's point AND
--               names the same address (case, punctuation and word order ignored); an address-only copy
--               must name the same address
--   chosen      a coordinate already in geo_radar (locations.db, checked against the raw API files on
--               2026-11-09) keeps that answer; a new coordinate takes its best copy:
--               raw_response > csv > cache_json > address_only
--   nothing is dropped: every copy stays in geo_radar_copy with its check; geo_radar.copies_agree
--   is false wherever any answered copy disagrees (view geo_view_radar_disagree)

USE NS analysis DB geo;

UPSERT geo_parameter:radar_copy_agree_m SET value = 5,
    description = 'Two Radar copies of one request agree when their points are within this many metres (and the address matches)',
    plausible_range = '1-25';

DEFINE FIELD OVERWRITE source_sha256 ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS origin       ON geo_radar TYPE option<string> COMMENT 'locations.db | traceiq.geo.legacy_radar_cache';
DEFINE FIELD IF NOT EXISTS fidelity     ON geo_radar TYPE option<string> COMMENT 'raw_response | csv | cache_json | address_only';
DEFINE FIELD IF NOT EXISTS copies       ON geo_radar TYPE option<int> COMMENT 'Answered copies seen in the old traceiq cache';
DEFINE FIELD IF NOT EXISTS copies_agree ON geo_radar TYPE option<bool> COMMENT 'False when any answered copy disagrees with the chosen answer';

DEFINE TABLE IF NOT EXISTS geo_radar_stage SCHEMALESS
    COMMENT 'traceiq geo.legacy_radar_cache rows verbatim: legacy_id, source_file, row';

DEFINE TABLE IF NOT EXISTS geo_radar_copy SCHEMAFULL
    COMMENT 'Every old Radar copy, normalised, with the check against the chosen answer for its request coordinate';
DEFINE FIELD IF NOT EXISTS legacy_id         ON geo_radar_copy TYPE int;
DEFINE FIELD IF NOT EXISTS source_file       ON geo_radar_copy TYPE string;
DEFINE FIELD IF NOT EXISTS fidelity          ON geo_radar_copy TYPE string;
DEFINE FIELD IF NOT EXISTS request           ON geo_radar_copy TYPE geometry<point>;
DEFINE FIELD IF NOT EXISTS radar             ON geo_radar_copy TYPE record<geo_radar> COMMENT 'Request coordinate key';
DEFINE FIELD IF NOT EXISTS result            ON geo_radar_copy TYPE option<geometry<point>>;
DEFINE FIELD IF NOT EXISTS formatted_address ON geo_radar_copy TYPE option<string>;
DEFINE FIELD IF NOT EXISTS address_label     ON geo_radar_copy TYPE option<string>;
DEFINE FIELD IF NOT EXISTS place_label       ON geo_radar_copy TYPE option<string>;
DEFINE FIELD IF NOT EXISTS layer             ON geo_radar_copy TYPE option<string>;
DEFINE FIELD IF NOT EXISTS answered          ON geo_radar_copy TYPE bool;
DEFINE FIELD IF NOT EXISTS address_key       ON geo_radar_copy TYPE option<string> COMMENT 'Address lowercased, letters and digits only';
DEFINE FIELD IF NOT EXISTS raw               ON geo_radar_copy TYPE option<object | array> FLEXIBLE;
DEFINE FIELD IF NOT EXISTS check             ON geo_radar_copy TYPE option<string> COMMENT 'agree | disagree | no_answer | chosen';
DEFINE FIELD IF NOT EXISTS check_distance_m  ON geo_radar_copy TYPE option<float> COMMENT 'This copy -> chosen answer, metres';
DEFINE INDEX IF NOT EXISTS geo_radar_copy_radar ON geo_radar_copy FIELDS radar;

DEFINE TABLE IF NOT EXISTS geo_view_radar_disagree AS
    SELECT radar, count() AS copies FROM geo_radar_copy
    WHERE check = 'disagree' GROUP BY radar
    COMMENT 'Request coordinates where an old Radar copy disagrees with the chosen answer';

DEFINE FUNCTION OVERWRITE fn::geo_addr_key($a: option<string>) {
    RETURN IF $a = NONE OR $a = '' THEN NONE
           ELSE array::join(array::sort(array::distinct(array::filter(
                string::split(string::replace(string::lowercase($a), /[^a-z0-9]+/, ' '), ' '), |$w| $w != ''))), ' ') END;
} COMMENT 'Address -> comparison key: lowercase words, letters and digits only, sorted, so "MI US 48458" = "MI 48458 US"';

DEFINE FUNCTION OVERWRITE fn::geo_pt($lat: any, $lng: any) {
    RETURN IF $lat = NONE OR $lng = NONE OR $lat = '' OR $lng = '' THEN NONE
           ELSE <geometry<point>> [<float> $lng, <float> $lat] END;
} COMMENT 'lat, lng (number or text) -> point';

DEFINE FUNCTION OVERWRITE fn::geo_radar_norm($s: object) {
    LET $r = $s.row;
    IF $r.response_data != NONE {
        LET $a = $r.response_data.addresses[0];
        RETURN { fidelity: 'raw_response', lat: $r.coordinates.lat, lng: $r.coordinates.lng,
                 result: IF $a != NONE THEN fn::geo_pt($a.latitude, $a.longitude) ELSE NONE END,
                 formatted_address: $a.formattedAddress, address_label: $a.addressLabel,
                 place_label: $a.placeLabel, layer: $a.layer, raw: $r.response_data };
    };
    IF $r.request_lat != NONE {
        RETURN { fidelity: 'csv', lat: $r.request_lat, lng: $r.request_lng,
                 result: fn::geo_pt($r.response_lat, $r.response_lng),
                 formatted_address: $r.formatted_address, address_label: $r.address_label,
                 place_label: $r.place_label, layer: $r.layer, raw: $r };
    };
    IF $r.key != NONE {
        LET $k = string::split($r.key, ',');
        LET $a = IF type::is_array($r.value) THEN $r.value[0] ELSE NONE END;
        RETURN { fidelity: 'cache_json', lat: $k[0], lng: $k[1],
                 result: IF $a != NONE THEN fn::geo_pt($a.latitude, $a.longitude) ELSE NONE END,
                 formatted_address: $a.formattedAddress, address_label: $a.addressLabel,
                 place_label: $a.placeLabel, layer: $a.layer,
                 raw: IF type::is_array($r.value) THEN $r.value ELSE NONE END };
    };
    RETURN { fidelity: 'address_only', lat: $r.lat, lng: $r.lng, result: NONE,
             formatted_address: $r.address, address_label: NONE,
             place_label: IF $r.label = '' THEN NONE ELSE $r.label END, layer: NONE, raw: $r };
} COMMENT 'One staged legacy Radar row -> normalised copy (shape detected from its keys)';

DEFINE FUNCTION OVERWRITE fn::geo_radar_stage_to_copy() {
    DELETE geo_radar_copy;
    FOR $s IN (SELECT legacy_id, source_file, row FROM geo_radar_stage) {
        LET $n = fn::geo_radar_norm($s);
        LET $lat = <float> $n.lat;
        LET $lng = <float> $n.lng;
        CREATE geo_radar_copy CONTENT {
            legacy_id: $s.legacy_id, source_file: $s.source_file, fidelity: $n.fidelity,
            request: <geometry<point>> [$lng, $lat], radar: type::record('geo_radar', [$lat, $lng]),
            result: $n.result, formatted_address: $n.formatted_address ?? NONE,
            address_label: $n.address_label ?? NONE, place_label: $n.place_label ?? NONE,
            layer: $n.layer ?? NONE,
            answered: ($n.formatted_address ?? '') != '',
            address_key: fn::geo_addr_key($n.formatted_address ?? NONE), raw: $n.raw ?? NONE
        };
    };
    RETURN {
        copies: (SELECT count() AS n FROM geo_radar_copy GROUP ALL)[0].n,
        by_fidelity: (SELECT fidelity, count() AS n, count(answered = true) AS answered FROM geo_radar_copy GROUP BY fidelity)
    };
} COMMENT 'Normalise every staged row into geo_radar_copy (re-runnable: clears geo_radar_copy first)';

DEFINE FUNCTION OVERWRITE fn::geo_fid_rank($f: string) {
    RETURN IF $f = 'raw_response' THEN 1 ELSE IF $f = 'csv' THEN 2 ELSE IF $f = 'cache_json' THEN 3 ELSE 4 END;
} COMMENT 'Copy fidelity -> preference rank (1 best)';

-- The merge runs as four set-based steps, each its own request and transaction (one transaction with a
-- loop per coordinate ran over an hour without committing, 2026-11-10). Run in order:
-- geo_radar_merge_reset, geo_radar_merge_new, geo_radar_merge_check, geo_radar_merge_finish.
DEFINE FIELD IF NOT EXISTS rank        ON geo_radar_copy TYPE option<int> COMMENT 'Fidelity preference, 1 best (fn::geo_fid_rank)';
DEFINE FIELD IF NOT EXISTS chosen_copy ON geo_radar TYPE option<record<geo_radar_copy>> COMMENT 'For a coordinate added from the old cache: the copy it was taken from';
DEFINE INDEX IF NOT EXISTS geo_radar_copy_check ON geo_radar_copy FIELDS check;

DEFINE FUNCTION OVERWRITE fn::geo_radar_merge_reset() {
    DELETE geo_radar WHERE origin = 'traceiq.geo.legacy_radar_cache';
    UPDATE geo_radar SET origin = 'locations.db', fidelity = 'raw_response' WHERE origin = NONE;
    UPDATE geo_radar_copy SET check = NONE, check_distance_m = NONE, rank = fn::geo_fid_rank(fidelity) RETURN NONE;
    RETURN { held: (SELECT count() AS n FROM geo_radar GROUP ALL)[0].n };
} COMMENT 'Merge step 1: remove coordinates a previous merge added, mark the held ones, clear checks, set ranks';

DEFINE FUNCTION OVERWRITE fn::geo_radar_merge_new() {
    -- worst copy first, so the best copy for each new coordinate is the last one written
    FOR $c IN (SELECT id, radar, request, result, formatted_address, address_label, place_label, layer, raw,
                      source_file, fidelity, rank FROM geo_radar_copy
               WHERE answered = true AND radar.request = NONE ORDER BY rank DESC) {
        UPSERT $c.radar CONTENT {
            request: $c.request, result: $c.result,
            result_distance_m: IF $c.result != NONE THEN math::fixed(geo::distance($c.request, $c.result), 1) ELSE NONE END,
            formatted_address: $c.formatted_address, address_label: $c.address_label,
            place_label: $c.place_label, layer: $c.layer, raw: $c.raw, source_file: $c.source_file,
            origin: 'traceiq.geo.legacy_radar_cache', fidelity: $c.fidelity, chosen_copy: $c.id
        } RETURN NONE;
    };
    RETURN { added: (SELECT count() AS n FROM geo_radar WHERE origin = 'traceiq.geo.legacy_radar_cache' GROUP ALL)[0].n ?? 0 };
} COMMENT 'Merge step 2: add every request coordinate the old cache has and geo_radar lacks, from its best copy';

DEFINE FUNCTION OVERWRITE fn::geo_radar_merge_check() {
    LET $agree_m = (SELECT VALUE value FROM ONLY geo_parameter:radar_copy_agree_m);
    UPDATE geo_radar_copy SET check = 'no_answer' WHERE answered = false RETURN NONE;
    -- keys are recomputed here so a change to fn::geo_addr_key applies to both sides
    UPDATE geo_radar_copy SET address_key = fn::geo_addr_key(formatted_address) WHERE answered = true RETURN NONE;
    UPDATE geo_radar_copy SET
        check_distance_m = IF result != NONE AND radar.result != NONE THEN math::fixed(geo::distance(result, radar.result), 1) ELSE NONE END
        WHERE answered = true RETURN NONE;
    UPDATE geo_radar_copy SET check =
        IF radar.chosen_copy = id THEN 'chosen'
        ELSE IF address_key = fn::geo_addr_key(radar.formatted_address) AND (check_distance_m = NONE OR check_distance_m <= $agree_m) THEN 'agree'
        ELSE 'disagree' END
        WHERE answered = true RETURN NONE;
    RETURN SELECT check, count() AS n FROM geo_radar_copy GROUP BY check;
} COMMENT 'Merge step 3: check every answered copy against the chosen answer for its coordinate (address and distance)';

DEFINE FUNCTION OVERWRITE fn::geo_radar_merge_finish() {
    FOR $a IN (SELECT radar, count() AS n, count(check = 'disagree') AS bad FROM geo_radar_copy WHERE answered = true GROUP BY radar) {
        UPDATE $a.radar SET copies = $a.n, copies_agree = $a.bad = 0 RETURN NONE;
    };
    DELETE geo_radar_cell;
    INSERT INTO geo_radar_cell (SELECT [math::round(request.coordinates[1] * 1000), math::round(request.coordinates[0] * 1000),
        request.coordinates[1], request.coordinates[0]] AS id, id AS of FROM geo_radar) RETURN NONE;
    RETURN {
        geo_radar: (SELECT count() AS n FROM geo_radar GROUP ALL)[0].n,
        by_origin: (SELECT origin, fidelity, count() AS n FROM geo_radar GROUP BY origin, fidelity),
        coordinates_with_copies: (SELECT count() AS n FROM geo_radar WHERE copies != NONE GROUP ALL)[0].n ?? 0,
        coordinates_disagreeing: (SELECT count() AS n FROM geo_radar WHERE copies_agree = false GROUP ALL)[0].n ?? 0,
        cells: (SELECT count() AS n FROM geo_radar_cell GROUP ALL)[0].n
    };
} COMMENT 'Merge step 4: copy counts and agreement per coordinate; rebuild the Radar cell lookup';

-- The single-transaction merge it replaces.
REMOVE FUNCTION IF EXISTS fn::geo_radar_merge;
