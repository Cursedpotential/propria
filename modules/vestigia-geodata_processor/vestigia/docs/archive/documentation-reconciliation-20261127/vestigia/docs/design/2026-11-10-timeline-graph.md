# Timeline graph: design (fresh build, `analysis/geo2`, beside the old `analysis/geo`)

> _Byline: Claude Code · Fable 5.1 · 2026-11-10. Owner rulings 22:51-23:00: start new, side by side, names that say what
> things are, person at the root (`katrina.visit.location`, `katrina.driving_to location`), both providers always saved,
> conflict resolution as a query. Shaped with the graphrag-patterns, graphrag-ingest and graphrag-temporal skills; the
> backend is SurrealDB 4.0.1 (owner: Neo4j is dead), so the DDL is SurrealQL, not Cypher. Nothing below is built yet._

## 1. Questions the graph has to answer

Assumed from the case work so far (owner: correct any that are wrong, add the ones missing):

| # | Question | Kind |
|---|---|---|
| Q1 | Where was Katrina Kinzel on date D (Eastern): the visits, the trips between them, the track on the map | bounded, day-scoped |
| Q2 | Where did she sleep on night N; on which nights was she not at the home in effect | bounded, needs `lived_at` dates |
| Q3 | How often, how long, first and last time at place P | aggregate over `visited` |
| Q4 | Which places follow which: A → B trips, how many, when | aggregate over trips |
| Q5 | Movement after 23:00 (late night), by date | time filter over `visited` and `*_to` |
| Q6 | Stretches with no data of at least N minutes | gap over the ordered chain |
| Q7 | Track points that contradict the visit they fall in (two devices, noise) | per-visit rule over `track_point` |
| Q8 | For one spot, what Radar says and what Google says, and how far apart they are | both providers, read-time compare |
| Q9 | Which home was in effect on date D; how far a visit was from it | `lived_at` as-of |
| Q10 | For any address shown, the exact call it came from and the raw response | provenance walk |

All ten are bounded, structured questions over real-world entities. None is a question about free text.

## 2. Shape decision

- **Domain Graph** (catalog family B). The corpus is a structured export, not documents; there is no text to chunk, so
  no Lexical Graph layer, no embeddings, no entity extraction, no community summaries. Those would cost LLM calls to
  answer nothing on this list.
- **Retrievers:** Cypher Templates = stored SurrealQL functions, one per question; Dynamic Cypher = the same functions
  taking options (dates, place, thresholds); Metadata Filtering = the time and place indexes. Text2SurrealQL is possible
  later over this schema; nothing here blocks it.
- **Temporal layer (graphrag-temporal, Strategy 1, timestamped edges):** every `visited` / `*_to` edge carries the
  Timeline's own `start` / `end` (valid time, as lived); every node carries `recorded{export, loaded_at}` and every
  geocode carries `call.at` (transaction time: when we learned it). As-lived and hindsight stay separate (owner rule);
  nothing is hard-deleted on correction: a correction adds a note and a `superseded_by` link, the old row stays.
- **Not bitemporal on the Timeline itself**: Google's export has one generation date and the segments do not change
  after export, so valid time plus the export's `generated_at` is enough. Resolved addresses are the only facts that change
  over years (a business closes), and they carry their call time.

## 3. The pattern (gram)

```gram
// nodes
(::person        {name::string})                                   // person:katrina_kinzel
(::export        {sha256::string, file_names::[string], format::string, generated_at::datetime?, bytes::int,
                  segment_count::int, loaded_at::datetime, loader::string})
(::location      {key::string, point::geometry<point>})            // one node per 4-decimal spot; id = key text
(::address       {key::string, request::geometry<point>,              // owner 23:05 the resolved name or address; 23:08 nest each provider
                  radar::{name::string?, address::{number,street,city,county,state,state_code,postal_code,formatted},
                          layer::'address'|'place'|'postalCode'|NONE, point::geometry<point>?, distance_m::float?, answered::bool,
                          call::{id::uuid, at::datetime?, layers_sent::string?, status::int?, url::string?, key_kind::string?},
                          raw::object, source::{file, sha256}},
                  opencage::{...same shape...}?, nominatim::{...same shape...}?})   // one nested group per provider that answered this key
(::place         {place_id::string, name::string?, address::string?, types::[string], primary_type::string?,
                  point::geometry<point>?, url::string?, raw::object, source::{file, sha256}})
(::track         {export::record<export>, segment::int, start::datetime, end::datetime, line::geometry<line>,
                  point_count::int, raw::object})
(::track_point   {track::record<track>, seq::int, time::datetime, point::geometry<point>, derived::{...}})
(::parse_error   {export::record<export>, segment::int, reason::string, raw::object})
(::semantic_group {tag::string})                                  // Google semanticType: HOME, WORK, INFERRED_HOME, INFERRED_WORK, SEARCHED_ADDRESS, UNKNOWN (set read from the export; owner 23:08)
(::rule          {value::any, description::string, plausible_range::string})
(::review_flag   {rule::record<rule>, about::record, detail::object, raised_at::datetime})

// edges from the person
(::person)=[::recorded]=>(::export)
(::person)=[::lived_at {from::datetime, to::datetime, address::string, confidence::float, note::string}]=>(::location)
(::person)=[::visited  {export, segment::int, start::datetime, end::datetime, level::int, probability::float,
                        place_probability::float, semantic_type::'HOME'|'WORK'|'INFERRED_HOME'|'INFERRED_WORK'|'SEARCHED_ADDRESS'|'UNKNOWN',
                        raw::object, derived::{...}}]=>(::location)
(::person)=[::driving_to | walking_to | cycling_to | riding_to | flying_to | travelled_to
                       {export, segment::int, from::record<location>, start::datetime, end::datetime,
                        distance_m::float, probability::float, raw::object, derived::{...}}]=>(::location)
// one edge name per Google activity type found in the data (list taken from the export, not invented)

// edges from a location to what the providers say about it
(::location)=[::resolved_to {call_id::uuid, request_m::float}]=>(::address)
(::location)=[::listed_as  {probability::float}]=>(::place)      // when a visit there carried a Google place id
(::location)=[::grouped_as {visits::int, first::datetime, last::datetime}]=>(::semantic_group)   // from the visits there
(::track_point)=[::resolved_to {call_id::uuid, request_m::float, answer_m::float}]=>(::address)

// derived structure, rebuilt by function
(::visited)=[::followed_by {gap_s::int, distance_m::float, same_place::bool}]=>(::visited)
(::location)=[::travelled_to {trips::int, first::datetime, last::datetime, hours::[int]}]=>(::location)
(::visited | ::driving_to | ::track)=[::flagged]=>(::review_flag)
```

`derived{…}` on an edge or node holds the Eastern times, duration, overnight / late-night / late-start flags, home in
effect and distance to it, and for track points the noise verdict. Raw Google fields beside it are never rewritten.

Reading it: `person:katrina_kinzel->visited->location->resolved_to->address.radar.name` or `.radar.address.street`;
`person:katrina_kinzel->driving_to->location`; `location->listed_as->place.name`; `visited->followed_by->visited`;
`semantic_group:WORK<-grouped_as<-location->resolved_to->address.name`.

## 4. DDL (SurrealQL 4.0.1; written here, applied and validated only after sign-off)

```surql
DEFINE TABLE person   SCHEMAFULL; DEFINE FIELD name ON person TYPE string;
DEFINE TABLE location SCHEMAFULL; DEFINE FIELD key ON location TYPE string; DEFINE FIELD point ON location TYPE geometry<point>;
DEFINE INDEX location_point ON location FIELDS point SPATIAL;
DEFINE TABLE address  SCHEMAFULL;
DEFINE FIELD radar ON address TYPE option<object>; DEFINE FIELD radar.name ON address TYPE option<string>; DEFINE FIELD radar.address ON address TYPE object; DEFINE FIELD radar.address.number ON address TYPE option<string>; ... (one line per part, per provider)
DEFINE FIELD radar.layer ON address TYPE option<'address' | 'place' | 'postalCode'>;
DEFINE FIELD radar.call ON address TYPE object;  DEFINE FIELD radar.call.id ON address TYPE uuid; ...
DEFINE TABLE place    SCHEMAFULL; ...
DEFINE TABLE visited     TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL;
DEFINE TABLE driving_to  TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL;   -- one per activity type present
DEFINE TABLE lived_at    TYPE RELATION FROM person TO location ENFORCED SCHEMAFULL;
DEFINE TABLE resolved_to TYPE RELATION FROM location | track_point TO address ENFORCED SCHEMAFULL;
DEFINE TABLE listed_as   TYPE RELATION FROM location TO place   ENFORCED SCHEMAFULL;
DEFINE TABLE semantic_group SCHEMAFULL; DEFINE FIELD tag ON semantic_group TYPE string;
DEFINE TABLE grouped_as  TYPE RELATION FROM location TO semantic_group ENFORCED SCHEMAFULL;
DEFINE TABLE followed_by TYPE RELATION FROM visited TO visited   ENFORCED SCHEMAFULL;
DEFINE TABLE travelled_to TYPE RELATION FROM location TO location ENFORCED SCHEMAFULL;
DEFINE INDEX visited_time ON visited FIELDS in, start;  DEFINE INDEX visited_place ON visited FIELDS out, start;
DEFINE INDEX driving_time ON driving_to FIELDS in, start;  -- and for each *_to
DEFINE INDEX track_point_time ON track_point FIELDS track, time;
```

Time bounds are never NONE: an open `lived_at.to` is `d'9999-12-31T00:00:00Z'` (range predicates index; NONE does not).

## 5. Construction pipeline (no LLM stage anywhere)

| Stage | Reads | Writes | Cost |
|---|---|---|---|
| 1 load | the export's segments (the old `geo_visit` / `geo_activity` / `geo_path` / `geo_point` rows hold them verbatim with `raw`; or the DuckDB explode of the file) | `export`, `visited`, `*_to`, `track`, `track_point`, `parse_error`; `location` for every distinct 4-decimal key | none |
| 2 provider nodes | the 8,843 Radar calls (`geo_radar`), the 643 Google places (`geo_place`), the 6 homes | `address` (id = key), `place`, `lived_at` | none (calls already made) |
| 3 provider edges | keys, visit tags | `resolved_to`, `listed_as`, `semantic_group`, `grouped_as` | none |
| 4 derived | rules | Eastern times, chain `followed_by`, `travelled_to`, home in effect, night flags, gaps, noise, `review_flag` | none |
| 5 read functions | — | one function per question in §1, taking options | none |
| 6 cutover | — | Platform API database name → `geo2`; page checked from the devbox; old `geo` exported to B2 then dropped | — |

Ingest rules kept: provenance on every node (`export`, `segment`, `raw`, `source{file, sha256}`); dedup by export sha256
and by request key; validation into `parse_error`, never silently dropped; no re-ingest schedule (an export is static; a
new export is a new `export` node).

## 6. What this does not do

- No text retrieval, no vectors, no community summaries: nothing in §1 needs them.
- No stored "winner" between providers: every provider that answered a key sits in its own nested group on the one `address` node; Q8 is a function over them and over `place`.
- No borrowing of a neighbouring call: a location without its own answered call shows as unresolved.

## 7. Open for the owner

- The exact `*_to` edge names come from the activity types present in the export (read, not guessed).
- `location` keyed by the 4-decimal spot (proposed) or by Google place id.
- Database name `geo2` beside `geo`; after cutover the old one is exported to B2 and dropped.
