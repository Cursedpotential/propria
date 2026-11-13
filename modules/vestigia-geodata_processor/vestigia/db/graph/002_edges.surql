-- Timeline graph, fresh build: the edges (verbs). NS analysis, DB geo2. Needs 001.
-- Byline: Claude Code · Fable 5.1 · 2026-11-10; Claude Code · Opus · 2026-11-13 (step B: listed_as, grouped_as and trips_to are kept per export, with export and person)
-- Doc pages (read 2026-11-10):
--   TYPE RELATION FROM a TO b|c, ENFORCED (endpoints must exist)      statements/define/table#using-enforced-to-ensure-that-related-records-exist
--   an edge record can be the endpoint of another edge                 statements/relate ("An edge is a record, so it can be the in or out of another edge";
--                                                                       "A TYPE RELATION table can name an edge table as its endpoint")
--   RELATE ... SET id = ... creates the edge with that id               statements/relate (note on existing ids)
--   REFERENCE only on a top-level record field                          language-primitives/record-references
--   unique (in, out) index to stop duplicate edges                      statements/relate#using-indexes-to-prevent-duplicate-relations
-- Time on an edge is the Timeline's own start/end (valid time, as lived). Nothing here is ever deleted on correction.

USE NS analysis DB geo2;

-- person ->recorded-> export
DEFINE TABLE OVERWRITE recorded TYPE RELATION FROM person TO export ENFORCED SCHEMAFULL COMMENT 'The person this export is about';
DEFINE INDEX OVERWRITE recorded_unique ON recorded FIELDS in, out UNIQUE;

-- person ->lived_at-> location { from, to }
DEFINE TABLE OVERWRITE lived_at TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL
    COMMENT 'A home base with its dates (owner: the six actual homes). to = d"9999-12-31T00:00:00Z" while current, so range filters index';
DEFINE FIELD OVERWRITE from       ON lived_at TYPE datetime;
DEFINE FIELD OVERWRITE to         ON lived_at TYPE datetime;
DEFINE FIELD OVERWRITE address    ON lived_at TYPE string;
DEFINE FIELD OVERWRITE confidence ON lived_at TYPE option<float>;
DEFINE FIELD OVERWRITE note       ON lived_at TYPE option<string>;
DEFINE FIELD OVERWRITE source     ON lived_at TYPE provenance;
DEFINE INDEX OVERWRITE lived_at_dates ON lived_at FIELDS in, from, to;

-- person ->visited-> location { start, end, ... }   one edge per Timeline visit segment; id = [export sha, start, segment]
DEFINE TABLE OVERWRITE visited TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL
    COMMENT 'One Timeline visit: the person stayed at the location from start to end. id = visited:[export sha, start, segment] (time second, so a window is a record range). Google fields kept as exported; derived{} rebuilt by function. Edges: visited->followed_by->visited, visited->flagged->review_flag';
DEFINE FIELD OVERWRITE export            ON visited TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE segment           ON visited TYPE int;
DEFINE FIELD OVERWRITE start             ON visited TYPE datetime;
DEFINE FIELD OVERWRITE end               ON visited TYPE datetime;
DEFINE FIELD OVERWRITE start_offset_min  ON visited TYPE option<int>;
DEFINE FIELD OVERWRITE end_offset_min    ON visited TYPE option<int>;
DEFINE FIELD OVERWRITE level             ON visited TYPE int COMMENT 'Google hierarchyLevel: 0 top level, 1 nested inside another visit';
DEFINE FIELD OVERWRITE probability       ON visited TYPE option<float> COMMENT 'Google visit probability';
DEFINE FIELD OVERWRITE place_id          ON visited TYPE option<string> COMMENT 'Google place id of the top candidate (the listed_as edge is built from it)';
DEFINE FIELD OVERWRITE place_probability ON visited TYPE option<float>;
DEFINE FIELD OVERWRITE semantic          ON visited TYPE semantic COMMENT 'Google semanticType for this visit';
DEFINE FIELD OVERWRITE point             ON visited TYPE option<geometry<point>> COMMENT 'The visit coordinate at full resolution (the location node holds the 4-decimal spot)';
DEFINE FIELD OVERWRITE raw               ON visited TYPE object FLEXIBLE COMMENT 'The segment as exported';
DEFINE FIELD OVERWRITE derived           ON visited TYPE option<object> FLEXIBLE COMMENT 'Rebuilt by function: home in effect, distance to it, at_home, the five night labels';
-- Eastern time is a display normalization computed when read (owner 23:29), never stored. COMPUTED fields: statements/define/field#computed-fields
DEFINE FIELD OVERWRITE start_et   ON visited COMPUTED fn::et(start);
DEFINE FIELD OVERWRITE end_et     ON visited COMPUTED fn::et(end);
DEFINE FIELD OVERWRITE date       ON visited COMPUTED fn::date_et(start);
DEFINE FIELD OVERWRITE weekday    ON visited COMPUTED time::format(fn::local(start), '%A');
DEFINE FIELD OVERWRITE hour       ON visited COMPUTED time::hour(fn::local(start));
DEFINE FIELD OVERWRITE duration_s ON visited COMPUTED time::unix(end) - time::unix(start);
DEFINE FIELD OVERWRITE duration_hm ON visited COMPUTED fn::hm(time::unix(end) - time::unix(start));
-- labels read through the spot (location.labels, the cache fn::build_location_labels keeps) and the Google place of this visit:
-- the "author_name COMPUTED author.name" pattern (learn/schema-management/computed-data/computed-fields), never stale
DEFINE FIELD OVERWRITE address           ON visited COMPUTED out.labels.address;
DEFINE FIELD OVERWRITE place_name        ON visited COMPUTED out.labels.place_name;
DEFINE FIELD OVERWRITE google_place_name ON visited COMPUTED IF place_id != NONE THEN type::record('place', place_id).name ELSE out.labels.google_place_name END;
DEFINE FIELD OVERWRITE google_address    ON visited COMPUTED IF place_id != NONE THEN type::record('place', place_id).address ELSE out.labels.google_address END;
DEFINE FIELD OVERWRITE google_place_url  ON visited COMPUTED IF place_id != NONE THEN type::record('place', place_id).url ELSE out.labels.google_place_url END;
DEFINE FIELD OVERWRITE map_link          ON visited COMPUTED fn::map_link(point ?? out.point);
DEFINE INDEX OVERWRITE visited_start   ON visited FIELDS in, start;
DEFINE INDEX OVERWRITE visited_place   ON visited FIELDS out, start;
DEFINE INDEX OVERWRITE visited_export  ON visited FIELDS export, segment UNIQUE;

-- person ->driving_to | walking_to | cycling_to | travelled_to-> location { from, start, end, ... }  one edge per trip; id = [export sha, start, segment]
DEFINE TABLE OVERWRITE driving_to   TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL COMMENT 'A trip by car (IN_PASSENGER_VEHICLE). id = [export sha, start, segment]; from = the location it left';
DEFINE TABLE OVERWRITE walking_to   TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL COMMENT 'A trip on foot (WALKING)';
DEFINE TABLE OVERWRITE cycling_to   TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL COMMENT 'A trip by bicycle (CYCLING)';
DEFINE TABLE OVERWRITE travelled_to TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL COMMENT 'A trip of unknown mode (UNKNOWN_ACTIVITY_TYPE) or a timelineMemory trip';
DEFINE FIELD OVERWRITE export      ON driving_to   TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE export      ON walking_to   TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE export      ON cycling_to   TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE export      ON travelled_to TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE from        ON driving_to   TYPE option<record<location>> REFERENCE ON DELETE REJECT ASSERT $value = NONE OR record::exists($value) COMMENT 'The location the trip started from';
DEFINE FIELD OVERWRITE from        ON walking_to   TYPE option<record<location>> REFERENCE ON DELETE REJECT ASSERT $value = NONE OR record::exists($value);
DEFINE FIELD OVERWRITE from        ON cycling_to   TYPE option<record<location>> REFERENCE ON DELETE REJECT ASSERT $value = NONE OR record::exists($value);
DEFINE FIELD OVERWRITE from        ON travelled_to TYPE option<record<location>> REFERENCE ON DELETE REJECT ASSERT $value = NONE OR record::exists($value);
DEFINE FIELD OVERWRITE segment     ON driving_to   TYPE int;  DEFINE FIELD OVERWRITE segment ON walking_to TYPE int;
DEFINE FIELD OVERWRITE segment     ON cycling_to   TYPE int;  DEFINE FIELD OVERWRITE segment ON travelled_to TYPE int;
DEFINE FIELD OVERWRITE mode        ON driving_to   TYPE movement;  DEFINE FIELD OVERWRITE mode ON walking_to TYPE movement;
DEFINE FIELD OVERWRITE mode        ON cycling_to   TYPE movement;  DEFINE FIELD OVERWRITE mode ON travelled_to TYPE movement;
DEFINE FIELD OVERWRITE start       ON driving_to   TYPE datetime;  DEFINE FIELD OVERWRITE start ON walking_to TYPE datetime;
DEFINE FIELD OVERWRITE start       ON cycling_to   TYPE datetime;  DEFINE FIELD OVERWRITE start ON travelled_to TYPE datetime;
DEFINE FIELD OVERWRITE end         ON driving_to   TYPE datetime;  DEFINE FIELD OVERWRITE end ON walking_to TYPE datetime;
DEFINE FIELD OVERWRITE end         ON cycling_to   TYPE datetime;  DEFINE FIELD OVERWRITE end ON travelled_to TYPE datetime;
DEFINE FIELD OVERWRITE distance_m  ON driving_to   TYPE option<float>;  DEFINE FIELD OVERWRITE distance_m ON walking_to TYPE option<float>;
DEFINE FIELD OVERWRITE distance_m  ON cycling_to   TYPE option<float>;  DEFINE FIELD OVERWRITE distance_m ON travelled_to TYPE option<float>;
DEFINE FIELD OVERWRITE probability ON driving_to   TYPE option<float>;  DEFINE FIELD OVERWRITE probability ON walking_to TYPE option<float>;
DEFINE FIELD OVERWRITE probability ON cycling_to   TYPE option<float>;  DEFINE FIELD OVERWRITE probability ON travelled_to TYPE option<float>;
DEFINE FIELD OVERWRITE from_point  ON driving_to   TYPE option<geometry<point>> COMMENT 'Start coordinate at full resolution';  DEFINE FIELD OVERWRITE from_point ON walking_to TYPE option<geometry<point>>;
DEFINE FIELD OVERWRITE from_point  ON cycling_to   TYPE option<geometry<point>>;  DEFINE FIELD OVERWRITE from_point ON travelled_to TYPE option<geometry<point>>;
DEFINE FIELD OVERWRITE to_point    ON driving_to   TYPE option<geometry<point>> COMMENT 'End coordinate at full resolution';  DEFINE FIELD OVERWRITE to_point ON walking_to TYPE option<geometry<point>>;
DEFINE FIELD OVERWRITE to_point    ON cycling_to   TYPE option<geometry<point>>;  DEFINE FIELD OVERWRITE to_point ON travelled_to TYPE option<geometry<point>>;
DEFINE FIELD OVERWRITE raw         ON driving_to   TYPE object FLEXIBLE;  DEFINE FIELD OVERWRITE raw ON walking_to TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE raw         ON cycling_to   TYPE object FLEXIBLE;  DEFINE FIELD OVERWRITE raw ON travelled_to TYPE object FLEXIBLE;
DEFINE FIELD OVERWRITE start_et ON driving_to COMPUTED fn::et(start); DEFINE FIELD OVERWRITE end_et ON driving_to COMPUTED fn::et(end); DEFINE FIELD OVERWRITE date ON driving_to COMPUTED fn::date_et(start);
DEFINE FIELD OVERWRITE duration_s ON driving_to COMPUTED time::unix(end) - time::unix(start); DEFINE FIELD OVERWRITE duration_hm ON driving_to COMPUTED fn::hm(time::unix(end) - time::unix(start));
DEFINE FIELD OVERWRITE distance_mi ON driving_to COMPUTED IF distance_m != NONE THEN math::fixed(distance_m / 1609.344f, 1) ELSE NONE END;
DEFINE FIELD OVERWRITE start_address ON driving_to COMPUTED from.labels.address; DEFINE FIELD OVERWRITE start_place_name ON driving_to COMPUTED from.labels.place_name; DEFINE FIELD OVERWRITE start_map_link ON driving_to COMPUTED fn::map_link(from_point ?? from.point);
DEFINE FIELD OVERWRITE end_address ON driving_to COMPUTED out.labels.address; DEFINE FIELD OVERWRITE end_place_name ON driving_to COMPUTED out.labels.place_name; DEFINE FIELD OVERWRITE end_map_link ON driving_to COMPUTED fn::map_link(to_point ?? out.point);
DEFINE FIELD OVERWRITE derived     ON driving_to   TYPE option<object> FLEXIBLE;  DEFINE FIELD OVERWRITE derived ON walking_to TYPE option<object> FLEXIBLE;
DEFINE FIELD OVERWRITE start_et ON cycling_to COMPUTED fn::et(start); DEFINE FIELD OVERWRITE end_et ON cycling_to COMPUTED fn::et(end); DEFINE FIELD OVERWRITE date ON cycling_to COMPUTED fn::date_et(start);
DEFINE FIELD OVERWRITE duration_s ON cycling_to COMPUTED time::unix(end) - time::unix(start); DEFINE FIELD OVERWRITE duration_hm ON cycling_to COMPUTED fn::hm(time::unix(end) - time::unix(start));
DEFINE FIELD OVERWRITE distance_mi ON cycling_to COMPUTED IF distance_m != NONE THEN math::fixed(distance_m / 1609.344f, 1) ELSE NONE END;
DEFINE FIELD OVERWRITE start_address ON cycling_to COMPUTED from.labels.address; DEFINE FIELD OVERWRITE start_place_name ON cycling_to COMPUTED from.labels.place_name; DEFINE FIELD OVERWRITE start_map_link ON cycling_to COMPUTED fn::map_link(from_point ?? from.point);
DEFINE FIELD OVERWRITE end_address ON cycling_to COMPUTED out.labels.address; DEFINE FIELD OVERWRITE end_place_name ON cycling_to COMPUTED out.labels.place_name; DEFINE FIELD OVERWRITE end_map_link ON cycling_to COMPUTED fn::map_link(to_point ?? out.point);
DEFINE FIELD OVERWRITE derived     ON cycling_to   TYPE option<object> FLEXIBLE;  DEFINE FIELD OVERWRITE derived ON travelled_to TYPE option<object> FLEXIBLE;
-- the same display fields on walking and unknown-mode trips (they were missing: those trips read as blanks)
DEFINE FIELD OVERWRITE start_et ON walking_to COMPUTED fn::et(start); DEFINE FIELD OVERWRITE end_et ON walking_to COMPUTED fn::et(end); DEFINE FIELD OVERWRITE date ON walking_to COMPUTED fn::date_et(start);
DEFINE FIELD OVERWRITE duration_s ON walking_to COMPUTED time::unix(end) - time::unix(start); DEFINE FIELD OVERWRITE duration_hm ON walking_to COMPUTED fn::hm(time::unix(end) - time::unix(start));
DEFINE FIELD OVERWRITE distance_mi ON walking_to COMPUTED IF distance_m != NONE THEN math::fixed(distance_m / 1609.344f, 1) ELSE NONE END;
DEFINE FIELD OVERWRITE start_address ON walking_to COMPUTED from.labels.address; DEFINE FIELD OVERWRITE start_place_name ON walking_to COMPUTED from.labels.place_name; DEFINE FIELD OVERWRITE start_map_link ON walking_to COMPUTED fn::map_link(from_point ?? from.point);
DEFINE FIELD OVERWRITE end_address ON walking_to COMPUTED out.labels.address; DEFINE FIELD OVERWRITE end_place_name ON walking_to COMPUTED out.labels.place_name; DEFINE FIELD OVERWRITE end_map_link ON walking_to COMPUTED fn::map_link(to_point ?? out.point);
DEFINE FIELD OVERWRITE start_et ON travelled_to COMPUTED fn::et(start); DEFINE FIELD OVERWRITE end_et ON travelled_to COMPUTED fn::et(end); DEFINE FIELD OVERWRITE date ON travelled_to COMPUTED fn::date_et(start);
DEFINE FIELD OVERWRITE duration_s ON travelled_to COMPUTED time::unix(end) - time::unix(start); DEFINE FIELD OVERWRITE duration_hm ON travelled_to COMPUTED fn::hm(time::unix(end) - time::unix(start));
DEFINE FIELD OVERWRITE distance_mi ON travelled_to COMPUTED IF distance_m != NONE THEN math::fixed(distance_m / 1609.344f, 1) ELSE NONE END;
DEFINE FIELD OVERWRITE start_address ON travelled_to COMPUTED from.labels.address; DEFINE FIELD OVERWRITE start_place_name ON travelled_to COMPUTED from.labels.place_name; DEFINE FIELD OVERWRITE start_map_link ON travelled_to COMPUTED fn::map_link(from_point ?? from.point);
DEFINE FIELD OVERWRITE end_address ON travelled_to COMPUTED out.labels.address; DEFINE FIELD OVERWRITE end_place_name ON travelled_to COMPUTED out.labels.place_name; DEFINE FIELD OVERWRITE end_map_link ON travelled_to COMPUTED fn::map_link(to_point ?? out.point);
DEFINE INDEX OVERWRITE driving_to_start   ON driving_to   FIELDS in, start;
DEFINE INDEX OVERWRITE walking_to_start   ON walking_to   FIELDS in, start;
DEFINE INDEX OVERWRITE cycling_to_start   ON cycling_to   FIELDS in, start;
DEFINE INDEX OVERWRITE travelled_to_start ON travelled_to FIELDS in, start;

-- location ->resolved_to-> address ; track_point ->resolved_to-> address  { call_id, hit_id, request_m, answer_m }
DEFINE TABLE OVERWRITE resolved_to TYPE RELATION FROM location | track_point TO address ENFORCED SCHEMAFULL
    COMMENT 'The spot (or fix) resolves to this address record: the provider called, the call id and the hit id used, and the metres from the record to the coordinate sent and to the hit point';
DEFINE FIELD OVERWRITE provider  ON resolved_to TYPE string COMMENT 'radar | opencage | nominatim: which nested group on the address record';
DEFINE FIELD OVERWRITE call_id   ON resolved_to TYPE uuid;
DEFINE FIELD OVERWRITE hit_id    ON resolved_to TYPE option<uuid> COMMENT 'NONE when the call returned no hit';
DEFINE FIELD OVERWRITE request_m ON resolved_to TYPE float COMMENT 'Record coordinate -> coordinate sent';
DEFINE FIELD OVERWRITE answer_m  ON resolved_to TYPE option<float> COMMENT 'Record coordinate -> hit point';
DEFINE INDEX OVERWRITE resolved_to_unique ON resolved_to FIELDS in, out, provider UNIQUE;

-- location ->listed_as-> place { probability }
DEFINE TABLE OVERWRITE listed_as TYPE RELATION FROM location TO place ENFORCED SCHEMAFULL
    COMMENT 'Google listed this spot as this place (from the visits there that carried the place id)';
DEFINE FIELD OVERWRITE visits      ON listed_as TYPE int COMMENT 'Visits at the spot that named this place';
DEFINE FIELD OVERWRITE probability ON listed_as TYPE option<float> COMMENT 'Mean Google place probability over those visits';
DEFINE FIELD OVERWRITE export      ON listed_as TYPE record<export> COMMENT 'The export whose visits are counted (step B, 2026-11-13: one row per export, id [export sha, spot key, place id])';
DEFINE FIELD OVERWRITE person      ON listed_as TYPE option<record<person>> COMMENT 'The person who recorded that export';
DEFINE INDEX OVERWRITE listed_as_unique ON listed_as FIELDS in, out, export UNIQUE;

-- location ->grouped_as-> semantic_group { visits, first, last }
DEFINE TABLE OVERWRITE grouped_as TYPE RELATION FROM location TO semantic_group ENFORCED SCHEMAFULL
    COMMENT 'Google tagged visits at this spot with this semanticType: how many, first and last';
DEFINE FIELD OVERWRITE visits ON grouped_as TYPE int;
DEFINE FIELD OVERWRITE first  ON grouped_as TYPE datetime;
DEFINE FIELD OVERWRITE last   ON grouped_as TYPE datetime;
DEFINE FIELD OVERWRITE export ON grouped_as TYPE record<export> COMMENT 'The export whose visits are counted (step B, 2026-11-13: one row per export, id [export sha, spot key, type])';
DEFINE FIELD OVERWRITE person ON grouped_as TYPE option<record<person>> COMMENT 'The person who recorded that export';
DEFINE INDEX OVERWRITE grouped_as_unique ON grouped_as FIELDS in, out, export UNIQUE;

-- visited ->followed_by-> visited { gap_s, distance_m, same_place }   the chain of top-level visits in time order
DEFINE TABLE OVERWRITE followed_by TYPE RELATION FROM visited TO visited ENFORCED SCHEMAFULL
    COMMENT 'The next top-level visit in time: seconds between, metres between the spots, same_place within the place radius. Built by function';
DEFINE FIELD OVERWRITE gap_s      ON followed_by TYPE int;
DEFINE FIELD OVERWRITE distance_m ON followed_by TYPE float;
DEFINE FIELD OVERWRITE same_place ON followed_by TYPE bool;
DEFINE INDEX OVERWRITE followed_by_unique ON followed_by FIELDS in UNIQUE;

-- location ->trips_to-> location { trips, first, last }   every trip between two spots, aggregated
DEFINE TABLE OVERWRITE trips_to TYPE RELATION FROM location TO location ENFORCED SCHEMAFULL
    COMMENT 'All trips from one spot to another: count, first and last departure, mean and median duration. Rebuilt by function from the *_to edges';
DEFINE FIELD OVERWRITE trips     ON trips_to TYPE int;
DEFINE FIELD OVERWRITE first     ON trips_to TYPE datetime;
DEFINE FIELD OVERWRITE last      ON trips_to TYPE datetime;
DEFINE FIELD OVERWRITE mean_s    ON trips_to TYPE option<float>;
DEFINE FIELD OVERWRITE median_s  ON trips_to TYPE option<float>;
DEFINE FIELD OVERWRITE mean_m    ON trips_to TYPE option<float> COMMENT 'Mean metres between the two spots over those legs';
DEFINE FIELD OVERWRITE export    ON trips_to TYPE record<export> COMMENT 'The export whose followed_by legs are counted (step B, 2026-11-13: one row per export, id [export sha, from key, to key])';
DEFINE FIELD OVERWRITE person    ON trips_to TYPE option<record<person>> COMMENT 'The person who recorded that export';
DEFINE INDEX OVERWRITE trips_to_unique ON trips_to FIELDS in, out, export UNIQUE;

-- <record> ->flagged-> review_flag
DEFINE TABLE OVERWRITE flagged TYPE RELATION FROM visited | driving_to | walking_to | cycling_to | travelled_to | track TO review_flag ENFORCED SCHEMAFULL
    COMMENT 'A review rule raised a finding about this record';
DEFINE INDEX OVERWRITE flagged_unique ON flagged FIELDS in, out UNIQUE;
