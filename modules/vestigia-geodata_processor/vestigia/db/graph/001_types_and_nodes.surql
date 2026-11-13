-- Timeline graph, fresh build: named types and the nodes. NS analysis, DB geo2 (beside the old geo).
-- Byline: Claude Code · Fable 5.1 · 2026-11-10; Claude Code · Opus · 2026-11-13 (step C: track ids keyed on the first point's time; step D: semantic and movement open; step E: export format, person and device, bare points)
-- Design: docs/design/2026-11-10-timeline-graph.md (owner rulings 22:51-23:10). SurrealDB 4.0.1.
-- Every construct below names the doc page it rests on (surrealdb.com/docs/reference/query-language/..., read 2026-11-10):
--   DEFINE TYPE (named union / object types, since 4.0)      statements/define/type
--   DEFINE FIELD nested objects (parent first), FLEXIBLE,
--     option<T>, COMPUTED, REFERENCE (top-level record only)   statements/define/field, language-primitives/record-references
--   geometry<point> as [lng, lat], SPATIAL index              language-primitives/data-types/geometries, statements/define/indexes#spatial-index
--   record ids: text id = the key; array ids [export, seg]    language-primitives/data-types/record-ids
--   object keys come back sorted (tested live 23:16: {zeta, alpha} -> {alpha, zeta}), so related fields are grouped
--     in nested objects rather than relying on column order.

USE NS analysis DB geo2;

-- ---------------------------------------------------------------- named types (values read from the export, not invented)
DEFINE TYPE OVERWRITE layer AS 'address' | 'place' | 'postalCode'
    COMMENT 'Radar reverse-geocode layer of one hit (docs: api.radar.com reverse geocode; postalCode only from older calls without layers)';
-- Step D (Claude Code · Opus · 2026-11-13): semantic and movement are open text, so a value her export does not hold (another
-- person's IN_BUS or FLYING, a new semanticType) loads as written instead of being rejected. Reads show it as written;
-- fn::mode_class puts an activity type it does not know with car for the speed detectors.
DEFINE TYPE OVERWRITE semantic AS string
    COMMENT 'Google Timeline semanticType of a visit, as written in the export. Seen in her export (2026-11-10): HOME 1118, INFERRED_HOME 1057, WORK 74, INFERRED_WORK 217, SEARCHED_ADDRESS 190, UNKNOWN 4580; any other value is kept as written';
DEFINE TYPE OVERWRITE movement AS string
    COMMENT 'Google activity type of a trip, as written in the export. Seen in her export: IN_PASSENGER_VEHICLE 6218, WALKING 111, CYCLING 8, UNKNOWN_ACTIVITY_TYPE 38; any other value (IN_BUS, FLYING, ...) is kept as written';
DEFINE TYPE OVERWRITE provenance AS { file: string, sha256: option<string> }
    COMMENT 'Where a loaded record came from';

-- ---------------------------------------------------------------- person: the subject of the timeline
DEFINE TABLE OVERWRITE person SCHEMAFULL
    COMMENT 'The subject. person:katrina_kinzel. Edges: person->recorded->export, ->visited->location, ->trip->location, ->lived_at->location';
DEFINE FIELD OVERWRITE name ON person TYPE string;

-- ---------------------------------------------------------------- export: one Google Timeline export file
DEFINE TABLE OVERWRITE export SCHEMAFULL
    COMMENT 'One location source file (a Google Timeline export, or later a Snapchat or other source). id = sha256 of the file. Every record from it carries export = this record and an id that starts with this sha256. format says what kind of file it is, person whose record it is, device the device when the source names one (step E, 2026-11-13)';
DEFINE FIELD OVERWRITE subject       ON export TYPE string;
DEFINE FIELD OVERWRITE file_names    ON export TYPE array<string>;
DEFINE FIELD OVERWRITE format        ON export TYPE string COMMENT 'What kind of file: google_timeline_semantic_segments for her export; another source names its own format';
DEFINE FIELD OVERWRITE person        ON export TYPE option<record<person>> COMMENT 'Whose record it is. person ->recorded-> export says the same as an edge; fn::export_people reads both';
DEFINE FIELD OVERWRITE device        ON export TYPE option<string> COMMENT 'The device, only when the source names one (her Google export does not)';
DEFINE FIELD OVERWRITE bytes         ON export TYPE int;
DEFINE FIELD OVERWRITE segment_count ON export TYPE int;
DEFINE FIELD OVERWRITE point_count   ON export TYPE int;
DEFINE FIELD OVERWRITE first_start   ON export TYPE datetime COMMENT 'Earliest segment start (UTC)';
DEFINE FIELD OVERWRITE last_end      ON export TYPE datetime COMMENT 'Latest segment end (UTC)';
DEFINE FIELD OVERWRITE loaded_at     ON export TYPE datetime;
DEFINE FIELD OVERWRITE loader        ON export TYPE string;

-- ---------------------------------------------------------------- location: one 4-decimal spot on the map
DEFINE TABLE OVERWRITE location SCHEMAFULL
    COMMENT 'One spot, id = the 4-decimal key text "lat,lng" (what is sent to a geocoder). Edges in: person->visited, ->trip, ->lived_at. Edges out: ->resolved_to->address, ->listed_as->place, ->grouped_as->semantic_group, ->trips_to->location';
DEFINE FIELD OVERWRITE key   ON location COMPUTED record::id(id) COMMENT 'The id as text';
DEFINE FIELD OVERWRITE point ON location TYPE geometry<point> COMMENT 'Centre of the spot, [lng, lat]';
DEFINE FIELD OVERWRITE labels ON location TYPE option<object> FLEXIBLE COMMENT 'Cache rebuilt by fn::build_location_labels: the Radar hit this spot resolved to (address, place_name, layer) and its Google place (name, address, url), visits. Read by fn::spot_labels';
DEFINE INDEX OVERWRITE location_point ON location FIELDS point SPATIAL;

-- ---------------------------------------------------------------- address: the resolved name or address for a spot, per provider
DEFINE TABLE OVERWRITE address SCHEMAFULL
    COMMENT 'What a geocoder answered for one key. id = the key text sent. One nested object per provider that was called (radar; opencage/nominatim when they answer); under it the call and every hit, whole, as returned, each hit with its own id. Reached by location->resolved_to->address and track_point->resolved_to->address; the edge names the call and hit used';
DEFINE FIELD OVERWRITE key     ON address COMPUTED record::id(id);
DEFINE FIELD OVERWRITE request ON address TYPE geometry<point> COMMENT 'The coordinate sent, as a point [lng, lat]';
DEFINE FIELD OVERWRITE radar   ON address TYPE option<object> COMMENT 'Radar reverse geocode: call + hits';
DEFINE FIELD OVERWRITE radar.call ON address TYPE object;
DEFINE FIELD OVERWRITE radar.call.id          ON address TYPE uuid COMMENT 'UUID of the call (v7)';
DEFINE FIELD OVERWRITE radar.call.at          ON address TYPE option<datetime> COMMENT 'When the call was made (UTC); NONE for answers loaded from older caches';
DEFINE FIELD OVERWRITE radar.call.url         ON address TYPE option<string> COMMENT 'Request URL without the key';
DEFINE FIELD OVERWRITE radar.call.layers_sent ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.call.status      ON address TYPE option<int>;
DEFINE FIELD OVERWRITE radar.call.key_kind    ON address TYPE option<string> COMMENT 'Public prefix of the API key used, e.g. prj_test_pk';
DEFINE FIELD OVERWRITE radar.call.answered    ON address TYPE bool COMMENT 'True when at least one hit has formattedAddress, latitude and longitude';
DEFINE FIELD OVERWRITE radar.call.raw         ON address TYPE object FLEXIBLE COMMENT 'The whole response as received';
DEFINE FIELD OVERWRITE radar.call.source      ON address TYPE provenance;
DEFINE FIELD OVERWRITE radar.hits ON address TYPE array<object> FLEXIBLE COMMENT 'Every address object Radar returned, in order, whole, plus id and point';
DEFINE FIELD OVERWRITE radar.hits.*.id          ON address TYPE uuid COMMENT 'UUID of this hit (v7); resolved_to.hit_id points at it';
DEFINE FIELD OVERWRITE radar.hits.*.point       ON address TYPE option<geometry<point>> COMMENT 'The hit geometry as a point';
DEFINE FIELD OVERWRITE radar.hits.*.distance_m  ON address TYPE option<float> COMMENT 'Request -> hit point, metres (our measure; Radar also returns distance)';
DEFINE FIELD OVERWRITE radar.hits.*.layer       ON address TYPE option<layer>;
DEFINE FIELD OVERWRITE radar.hits.*.formattedAddress ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.placeLabel  ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.addressLabel ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.number      ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.street      ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.city        ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.county      ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.state       ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.stateCode   ON address TYPE option<string>;
DEFINE FIELD OVERWRITE radar.hits.*.postalCode  ON address TYPE option<string>;
DEFINE INDEX OVERWRITE address_request ON address FIELDS request SPATIAL;

-- ---------------------------------------------------------------- place: Google Place Details for one place id
DEFINE TABLE OVERWRITE place SCHEMAFULL
    COMMENT 'Google Place Details, id = the Google place id. Reached by location->listed_as->place';
DEFINE FIELD OVERWRITE name         ON place TYPE option<string>;
DEFINE FIELD OVERWRITE address      ON place TYPE option<string> COMMENT 'Google formatted address (one string; Google returned no parts here)';
DEFINE FIELD OVERWRITE types        ON place TYPE option<array<string>>;
DEFINE FIELD OVERWRITE primary_type ON place COMPUTED types[0];
DEFINE FIELD OVERWRITE point        ON place TYPE option<geometry<point>>;
DEFINE FIELD OVERWRITE url          ON place TYPE option<string>;
DEFINE FIELD OVERWRITE empty        ON place TYPE bool COMMENT 'The cache held this place id with no details';
DEFINE FIELD OVERWRITE raw          ON place TYPE option<object> FLEXIBLE;
DEFINE FIELD OVERWRITE source       ON place TYPE provenance;

-- ---------------------------------------------------------------- semantic_group: Google's tag for what a spot was
DEFINE TABLE OVERWRITE semantic_group SCHEMAFULL
    COMMENT 'One Google semanticType: semantic_group:HOME, :WORK, :INFERRED_HOME, :INFERRED_WORK, :SEARCHED_ADDRESS, :UNKNOWN. Reached by location->grouped_as->semantic_group';
DEFINE FIELD OVERWRITE tag ON semantic_group COMPUTED record::id(id);

-- ---------------------------------------------------------------- track and track_point: GPS tracks
DEFINE TABLE OVERWRITE track SCHEMAFULL
    COMMENT 'A Timeline path segment: a GPS track. id = [export sha, time of its first point (lowest seq), segment] (merge plan step C, 2026-11-13; was the start of Google two-hour block). Its fixes are track_point records (track_point.track references this, so points COMPUTED <~track_point lists them)';
DEFINE FIELD OVERWRITE export      ON track TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE segment     ON track TYPE int;
DEFINE FIELD OVERWRITE start       ON track TYPE datetime COMMENT 'Google container window start (UTC), kept as exported for provenance only: no read or builder uses it for times, sorting or filtering (owner 2026-11-13 03:12-03:14); the path runs from derived.first_fix to derived.last_fix';
DEFINE FIELD OVERWRITE end         ON track TYPE datetime COMMENT 'Google container window end (UTC), provenance only, as start';
DEFINE FIELD OVERWRITE line        ON track TYPE option<geometry<line>> COMMENT 'NONE on the few paths the export gave no line for';
DEFINE FIELD OVERWRITE point_count ON track TYPE int;
DEFINE FIELD OVERWRITE raw         ON track TYPE option<object> FLEXIBLE COMMENT 'NONE: the 2026-11-10 load of the old geo_path rows kept no raw segment';
DEFINE FIELD OVERWRITE points      ON track COMPUTED <~(track_point FIELD track);
DEFINE FIELD OVERWRITE derived     ON track TYPE option<object> FLEXIBLE COMMENT 'Rebuilt by function: first and last fix, trip link, alignment, night flags';
DEFINE FIELD OVERWRITE start_et    ON track COMPUTED fn::et(derived.first_fix ?? start);
DEFINE FIELD OVERWRITE end_et      ON track COMPUTED fn::et(derived.last_fix ?? end);
DEFINE FIELD OVERWRITE date        ON track COMPUTED fn::date_et(derived.first_fix ?? start);
DEFINE INDEX OVERWRITE track_export_start ON track FIELDS export, start;

DEFINE TABLE OVERWRITE track_point SCHEMAFULL
    COMMENT 'One GPS fix (GPX trkpt), on a track or, from a source without paths, on its own. id = [export sha, time, segment, seq]. Edge out: ->resolved_to->address when its key was asked';
DEFINE FIELD OVERWRITE track   ON track_point TYPE option<record<track>> REFERENCE ON DELETE REJECT ASSERT $value = NONE OR record::exists($value) COMMENT 'The track the fix belongs to; NONE for a bare point from a source without paths (step E)';
DEFINE FIELD OVERWRITE seq     ON track_point TYPE int;
DEFINE FIELD OVERWRITE time    ON track_point TYPE datetime;
DEFINE FIELD OVERWRITE point   ON track_point TYPE geometry<point>;
DEFINE FIELD OVERWRITE accuracy_m ON track_point TYPE option<float> COMMENT 'Horizontal accuracy in metres when the source gives one (step E; her Google export gives none)';
DEFINE FIELD OVERWRITE raw     ON track_point TYPE option<object> FLEXIBLE COMMENT 'The verbatim source row of a bare point (a source with no paths); NONE for her Google points, whose path keeps the segment (step E)';
DEFINE FIELD OVERWRITE derived ON track_point TYPE option<object> FLEXIBLE COMMENT 'Rebuilt by function: the previous fix, gap and step to it, noise verdict, twin, flip, code';
DEFINE FIELD OVERWRITE time_et ON track_point COMPUTED fn::et(time);
DEFINE INDEX OVERWRITE track_point_track_seq ON track_point FIELDS track, seq;
DEFINE INDEX OVERWRITE track_point_time ON track_point FIELDS time;
DEFINE INDEX OVERWRITE track_point_point ON track_point FIELDS point SPATIAL;

-- ---------------------------------------------------------------- parse_error, rule, review_flag
DEFINE TABLE OVERWRITE parse_error SCHEMAFULL COMMENT 'A segment the loader could not read; kept whole';
DEFINE FIELD OVERWRITE export  ON parse_error TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE segment ON parse_error TYPE int;
DEFINE FIELD OVERWRITE reason  ON parse_error TYPE string;
DEFINE FIELD OVERWRITE raw     ON parse_error TYPE object FLEXIBLE;

DEFINE TABLE OVERWRITE rule SCHEMAFULL COMMENT 'A named analysis setting (was geo_parameter). id = the name; value is read by the functions';
DEFINE FIELD OVERWRITE value           ON rule TYPE any;
DEFINE FIELD OVERWRITE description     ON rule TYPE string;
DEFINE FIELD OVERWRITE plausible_range ON rule TYPE option<string>;

DEFINE TABLE OVERWRITE review_flag SCHEMAFULL COMMENT 'One finding a review rule raised about one record. Reached by <record>->flagged->review_flag';
DEFINE FIELD OVERWRITE rule      ON review_flag TYPE record<rule> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE about     ON review_flag TYPE record;
DEFINE FIELD OVERWRITE detail    ON review_flag TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE raised_at ON review_flag TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE reviewed  ON review_flag TYPE bool DEFAULT false;
DEFINE FIELD OVERWRITE note      ON review_flag TYPE option<string>;
