-- Timeline graph, fresh build: the edges (verbs). NS analysis, DB geo2. Needs 001.
-- Byline: Claude Code · Fable 5.1 · 2026-11-10; Claude Code · Opus · 2026-11-13 (step B: listed_as, grouped_as and trips_to are kept per export, with export and person; step D: one trip relation)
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

-- person ->trip-> location { from, start, end, mode, ... }  one edge per Timeline activity; id = [export sha, start, segment]
-- Step D (Claude Code · Opus · 2026-11-13): one relation for every activity, its Google activity type in `mode` as written
-- (open text). It replaced driving_to, walking_to, cycling_to and travelled_to, whose 6,375 edges were copied here with the
-- same id arrays, fields, raw and derived.
DEFINE TABLE OVERWRITE trip TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL
    COMMENT 'One Timeline activity: the person went from one spot (from) to another (out). id = [export sha, start, segment]; mode = the Google activity type as written (IN_PASSENGER_VEHICLE, WALKING, CYCLING, UNKNOWN_ACTIVITY_TYPE, or any other value a source writes). Edges: trip->flagged->review_flag';
DEFINE FIELD OVERWRITE export      ON trip TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE from        ON trip TYPE option<record<location>> REFERENCE ON DELETE REJECT ASSERT $value = NONE OR record::exists($value) COMMENT 'The location the trip started from';
DEFINE FIELD OVERWRITE segment     ON trip TYPE int COMMENT 'Position of the segment in the export file';
DEFINE FIELD OVERWRITE mode        ON trip TYPE movement COMMENT 'Google activity type as written; fn::mode_class gives the speed class (car, foot, bike)';
DEFINE FIELD OVERWRITE start       ON trip TYPE datetime;
DEFINE FIELD OVERWRITE end         ON trip TYPE datetime;
DEFINE FIELD OVERWRITE distance_m  ON trip TYPE option<float> COMMENT 'Google distance, metres';
DEFINE FIELD OVERWRITE probability ON trip TYPE option<float> COMMENT 'Google activity probability';
DEFINE FIELD OVERWRITE from_point  ON trip TYPE option<geometry<point>> COMMENT 'Start coordinate at full resolution';
DEFINE FIELD OVERWRITE to_point    ON trip TYPE option<geometry<point>> COMMENT 'End coordinate at full resolution';
DEFINE FIELD OVERWRITE raw         ON trip TYPE object FLEXIBLE COMMENT 'The segment as exported';
DEFINE FIELD OVERWRITE derived     ON trip TYPE option<object> FLEXIBLE COMMENT 'Rebuilt by fn::build_trips: night labels';
DEFINE FIELD OVERWRITE start_et ON trip COMPUTED fn::et(start); DEFINE FIELD OVERWRITE end_et ON trip COMPUTED fn::et(end); DEFINE FIELD OVERWRITE date ON trip COMPUTED fn::date_et(start);
DEFINE FIELD OVERWRITE duration_s ON trip COMPUTED time::unix(end) - time::unix(start); DEFINE FIELD OVERWRITE duration_hm ON trip COMPUTED fn::hm(time::unix(end) - time::unix(start));
DEFINE FIELD OVERWRITE distance_mi ON trip COMPUTED IF distance_m != NONE THEN math::fixed(distance_m / 1609.344f, 1) ELSE NONE END;
DEFINE FIELD OVERWRITE start_address ON trip COMPUTED from.labels.address; DEFINE FIELD OVERWRITE start_place_name ON trip COMPUTED from.labels.place_name; DEFINE FIELD OVERWRITE start_map_link ON trip COMPUTED fn::map_link(from_point ?? from.point);
DEFINE FIELD OVERWRITE end_address ON trip COMPUTED out.labels.address; DEFINE FIELD OVERWRITE end_place_name ON trip COMPUTED out.labels.place_name; DEFINE FIELD OVERWRITE end_map_link ON trip COMPUTED fn::map_link(to_point ?? out.point);
DEFINE INDEX OVERWRITE trip_start ON trip FIELDS in, start;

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
    COMMENT 'All trips from one spot to another: count, first and last departure, mean and median duration. Rebuilt by fn::build_trips_to from the followed_by legs';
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
DEFINE TABLE OVERWRITE flagged TYPE RELATION FROM visited | trip | track TO review_flag ENFORCED SCHEMAFULL
    COMMENT 'A review rule raised a finding about this record';
DEFINE INDEX OVERWRITE flagged_unique ON flagged FIELDS in, out UNIQUE;
