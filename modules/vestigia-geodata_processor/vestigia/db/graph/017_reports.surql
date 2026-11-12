-- Vestigia geo graph (analysis/geo2): reports. A report is a template (report_def) and a saved run of it (report_run with
-- one report_section per section). A run stores what each registered analysis returned, so it can be rendered at any time
-- (database -> Markdown -> HTML or PDF) without running anything again.
-- Byline: Claude Code · Fable 5.2 · 2026-11-12. Owner 2026-11-12 15:47: "they are templates so at least be able to run
-- them and save them to surreal then they can be rendered anytime.. DB to markdown to html /pdf."
-- Design: docs/design/2026-11-11-reports-and-analysis.md ("What a report is": report_def, report_run).
-- Nothing here reads or changes her records: the templates and runs are their own tables, and a graph rebuild does not
-- touch them. Looked up: statements/define/table, statements/define/field (FLEXIBLE), statements/upsert, functions/type.

DEFINE TABLE OVERWRITE report_def SCHEMAFULL
    COMMENT "A report template: its name, group and ordered sections. id = a short slug";
DEFINE FIELD OVERWRITE title       ON report_def TYPE string;
DEFINE FIELD OVERWRITE `group`     ON report_def TYPE string COMMENT "Catalogue group: Time, Place, Behaviour, Gaps and hidden stops, Data quality, Court, Data";
DEFINE FIELD OVERWRITE description ON report_def TYPE string;
DEFINE FIELD OVERWRITE position    ON report_def TYPE int COMMENT "Order in the catalogue";
DEFINE FIELD OVERWRITE sections    ON report_def TYPE array<object> FLEXIBLE
    COMMENT "Ordered sections: { heading, analysis }. analysis is the name of a registered analysis (GET /api/geo/analyses), or NONE when that read does not exist yet";

DEFINE TABLE OVERWRITE report_run SCHEMAFULL
    COMMENT "One saved run of a template: what was asked, when, of which export, and how it went. Its results are its report_section records";
DEFINE FIELD OVERWRITE def      ON report_run TYPE record<report_def>;
DEFINE FIELD OVERWRITE title    ON report_run TYPE string COMMENT "The template's title when it ran";
DEFINE FIELD OVERWRITE source   ON report_run TYPE string COMMENT "sha256 of the export the run read";
DEFINE FIELD OVERWRITE subject  ON report_run TYPE option<string> COMMENT "The person the export belongs to, from the source record";
DEFINE FIELD OVERWRITE database ON report_run TYPE string COMMENT "The geo graph database the analyses ran in";
DEFINE FIELD OVERWRITE params   ON report_run TYPE object FLEXIBLE COMMENT "from, to (UTC ISO text or NONE for the whole record), the Eastern dates shown, and every option sent to the analyses";
DEFINE FIELD OVERWRITE rules    ON report_run TYPE option<object> FLEXIBLE COMMENT "The rule thresholds in force when it ran (fn::rules)";
DEFINE FIELD OVERWRITE label    ON report_run TYPE string DEFAULT 'Context analysis — not evidence' COMMENT "Printed on the rendered report";
DEFINE FIELD OVERWRITE status   ON report_run TYPE 'running' | 'done' | 'failed' DEFAULT 'running';
DEFINE FIELD OVERWRITE made_at  ON report_run TYPE datetime DEFAULT time::now();
DEFINE FIELD OVERWRITE ended_at ON report_run TYPE option<datetime>;

DEFINE TABLE OVERWRITE report_section SCHEMAFULL
    COMMENT "One section of one run: the analysis it ran and exactly what that returned. Kept apart from report_run so a long report is saved a section at a time";
DEFINE FIELD OVERWRITE run      ON report_section TYPE record<report_run>;
DEFINE FIELD OVERWRITE position ON report_section TYPE int;
DEFINE FIELD OVERWRITE heading  ON report_section TYPE string;
DEFINE FIELD OVERWRITE analysis ON report_section TYPE string COMMENT "Registered analysis name";
DEFINE FIELD OVERWRITE calls    ON report_section TYPE string COMMENT "The stored function it called";
DEFINE FIELD OVERWRITE seconds  ON report_section TYPE option<float>;
DEFINE FIELD OVERWRITE error    ON report_section TYPE option<string>;
DEFINE FIELD OVERWRITE result   ON report_section TYPE option<object> FLEXIBLE COMMENT "{ value: whatever the analysis returned }";
DEFINE INDEX OVERWRITE report_section_run ON report_section FIELDS run;

-- Every template, in catalogue order.
DEFINE FUNCTION OVERWRITE fn::report_defs() {
    RETURN SELECT record::id(id) AS name, title, `group`, description, sections, position FROM report_def ORDER BY position;
} COMMENT "Every report template in catalogue order: name, title, group, description and sections (heading and the registered analysis each one runs)";

-- Start a run: one report_run in status 'running'. Returns its id text.
DEFINE FUNCTION OVERWRITE fn::report_run_start($def: string, $source: string, $subject: option<string>, $database: string, $params: object) {
    LET $d = type::record('report_def', $def);
    LET $t = (SELECT VALUE title FROM ONLY $d);
    IF $t = NONE { THROW string::concat('unknown report ', $def); };
    LET $run = (CREATE ONLY report_run CONTENT {
        def: $d, title: $t, source: $source, subject: $subject, database: $database, params: $params, rules: fn::rules(NONE) });
    RETURN <string> record::id($run.id);
} COMMENT "Start a saved run of one report template for an export and a set of parameters; returns the new run's id. Nothing is computed here";

-- Store one finished section of a run.
DEFINE FUNCTION OVERWRITE fn::report_section_save($run: string, $position: int, $heading: string, $analysis: string, $calls: string,
        $seconds: option<float>, $error: option<string>, $value: any) {
    CREATE report_section CONTENT {
        run: type::record('report_run', $run), position: $position, heading: $heading, analysis: $analysis, calls: $calls,
        seconds: $seconds, error: $error, result: IF $error = NONE THEN { value: $value } ELSE NONE END } RETURN NONE;
    RETURN true;
} COMMENT "Save what one section's analysis returned (or the error it gave) under a run";

-- Close a run.
DEFINE FUNCTION OVERWRITE fn::report_run_finish($run: string, $status: string) {
    UPDATE type::record('report_run', $run) SET status = $status, ended_at = time::now() RETURN NONE;
    RETURN true;
} COMMENT "Mark a run done or failed and stamp its end time";

-- The saved runs, newest first, without their results.
DEFINE FUNCTION OVERWRITE fn::report_runs($limit: option<int>) {
    RETURN SELECT record::id(id) AS id, record::id(def) AS def, title, source, subject, params, label, status, fn::et(made_at) AS made_et, made_at, ended_at,
        (SELECT VALUE count() FROM report_section WHERE run = $parent.id GROUP ALL)[0] ?? 0 AS sections,
        (SELECT VALUE count() FROM report_section WHERE run = $parent.id AND error != NONE GROUP ALL)[0] ?? 0 AS failed
        FROM report_run ORDER BY made_at DESC LIMIT $limit ?? 200;
} COMMENT "Saved report runs, newest first: template, date range, status, when made (Eastern) and how many sections are stored; results are not included";

-- One run in full: the run and its sections in order, with results.
DEFINE FUNCTION OVERWRITE fn::report_run($run: string) {
    LET $r = type::record('report_run', $run);
    LET $row = (SELECT *, record::id(id) AS id, record::id(def) AS def, fn::et(made_at) AS made_et FROM ONLY $r);
    IF $row = NONE { RETURN NONE; };
    RETURN { run: $row, sections: (SELECT position, heading, analysis, calls, seconds, error, result.value AS value
        FROM report_section WHERE run = $r ORDER BY position) };
} COMMENT "One saved run with every section's stored result, in order: everything a render needs, with nothing run again";

-- Remove one run and its sections.
DEFINE FUNCTION OVERWRITE fn::report_run_delete($run: string) {
    LET $r = type::record('report_run', $run);
    DELETE report_section WHERE run = $r;
    DELETE $r;
    RETURN true;
} COMMENT "Delete one saved run and its sections. Templates and her records are not touched";

-- The catalogue of 31 templates (design document, 'The report catalogue'). A section with analysis NONE has no read yet,
-- so its report cannot run; the five whose every section names a registered analysis can.
-- UPSERT ... CONTENT replaces each template whole, so this file is the one place the catalogue is kept.
UPSERT type::record('report_def', 'daily-rundown') CONTENT { title: 'Daily rundown', `group`: 'Time', description: 'One day in time order: where she woke, each trip, arrival and stay, and where she slept.', position: 1, sections: [{ heading: 'Narrative of the day', analysis: NONE }, { heading: 'Map of the day', analysis: NONE }, { heading: 'Visits and trips', analysis: NONE }, { heading: 'Hidden stops', analysis: NONE }, { heading: 'Second-device signals', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'daily-book') CONTENT { title: 'Daily book', `group`: 'Time', description: 'A daily rundown for every day in the range, one section per day with bookmarks.', position: 2, sections: [{ heading: 'Narrative per day', analysis: NONE }, { heading: 'Map per day', analysis: NONE }, { heading: 'Visits and trips', analysis: NONE }, { heading: 'Hidden stops', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'weekly-summary') CONTENT { title: 'Weekly summary', `group`: 'Time', description: 'One line per day: nights home or away, late nights, new places, longest trip.', position: 3, sections: [{ heading: 'Week table', analysis: NONE }, { heading: 'Compared with her usual week', analysis: NONE }, { heading: 'Top places', analysis: NONE }, { heading: 'New places', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'monthly-summary') CONTENT { title: 'Monthly summary', `group`: 'Time', description: 'Monthly totals, top places, routine changes, places new and gone that month.', position: 4, sections: [{ heading: 'Monthly totals', analysis: NONE }, { heading: 'Top places', analysis: NONE }, { heading: 'Routine changes', analysis: NONE }, { heading: 'Places new and gone', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'period-comparison') CONTENT { title: 'Period comparison', `group`: 'Time', description: 'Two date ranges side by side with the differences highlighted.', position: 5, sections: [{ heading: 'Measures side by side', analysis: NONE }, { heading: 'Places only in one period', analysis: NONE }, { heading: 'Charts', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'place-dossier') CONTENT { title: 'Place dossier', `group`: 'Place', description: 'One address: every visit, its weekday and hour pattern, where she came from and went next.', position: 6, sections: [{ heading: 'Every visit', analysis: NONE }, { heading: 'Weekday and hour pattern', analysis: NONE }, { heading: 'Before and after', analysis: NONE }, { heading: 'Overnights there', analysis: NONE }, { heading: 'Map', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'proximity-report') CONTENT { title: 'Proximity report', `group`: 'Place', description: 'Every recorded point within a distance of an address, grouped by day.', position: 7, sections: [{ heading: 'Days near the address', analysis: NONE }, { heading: 'First and last time each day', analysis: NONE }, { heading: 'Visits, points, paths and trips', analysis: NONE }, { heading: 'Map', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'homes-and-nights') CONTENT { title: 'Homes and nights', `group`: 'Place', description: 'Each home period: nights at home, nights away and where.', position: 8, sections: [{ heading: 'Home periods', analysis: NONE }, { heading: 'Nights at home', analysis: NONE }, { heading: 'Nights away and where', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'overnights-and-late-nights') CONTENT { title: 'Overnights and late nights', `group`: 'Behaviour', description: 'Every night away and every late night, with place, arrival and departure.', position: 9, sections: [{ heading: 'Nights away', analysis: NONE }, { heading: 'Late nights', analysis: NONE }, { heading: 'Places by count', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'routine') CONTENT { title: 'Routine', `group`: 'Behaviour', description: 'Her most regular places and weekly rhythm, and when a routine starts or stops.', position: 10, sections: [{ heading: 'Regular places', analysis: 'rhythm' }, { heading: 'Starts and stops', analysis: 'timeline' }] } RETURN NONE;
UPSERT type::record('report_def', 'unusual-days') CONTENT { title: 'Unusual days', `group`: 'Behaviour', description: 'Days that differ most from her usual pattern for that weekday, ranked.', position: 11, sections: [{ heading: 'Ranked days', analysis: NONE }, { heading: 'Why each day stands out', analysis: NONE }, { heading: 'Links to daily rundowns', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'trips-and-routes') CONTENT { title: 'Trips and routes', `group`: 'Behaviour', description: 'Most frequent routes, trips at unusual hours, longest trips.', position: 12, sections: [{ heading: 'Frequent routes', analysis: NONE }, { heading: 'Unusual hours', analysis: NONE }, { heading: 'Longest trips', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'behaviour-measures') CONTENT { title: 'Behaviour measures', `group`: 'Behaviour', description: 'Range of movement, predictability, day types, anchor places and unusual transitions.', position: 13, sections: [{ heading: 'Radius of gyration', analysis: NONE }, { heading: 'Predictability', analysis: NONE }, { heading: 'Day types', analysis: NONE }, { heading: 'Home and anchor places', analysis: NONE }, { heading: 'Unusual transitions', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'gap-anchors') CONTENT { title: 'Gap anchors', `group`: 'Gaps and hidden stops', description: 'Each gap in the record with the last place before it and the first place after.', position: 14, sections: [{ heading: 'Gaps with both anchors', analysis: 'gaps' }] } RETURN NONE;
UPSERT type::record('report_def', 'night-silences') CONTENT { title: 'Night silences', `group`: 'Gaps and hidden stops', description: 'Gaps that begin between 22:00 and 07:00 or cover most of a night.', position: 15, sections: [{ heading: 'Night gaps', analysis: NONE }, { heading: 'Place before and after', analysis: NONE }, { heading: 'Home or away', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'silences-unusual-for-her') CONTENT { title: 'Silences unusual for her', `group`: 'Gaps and hidden stops', description: 'Gaps at an hour or weekday when she normally records.', position: 16, sections: [{ heading: 'Her usual recording pattern', analysis: NONE }, { heading: 'Gaps outside it', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'could-she-have-got-there') CONTENT { title: 'Could she have got there?', `group`: 'Gaps and hidden stops', description: 'For each gap that ends somewhere else: drive time against the length of the gap.', position: 17, sections: [{ heading: 'Gap and drive time', analysis: NONE }, { heading: 'Time left over', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'hidden-stops') CONTENT { title: 'Hidden stops', `group`: 'Gaps and hidden stops', description: 'Trips and stretches that took longer than expected, with the unrecorded time inside them.', position: 18, sections: [{ heading: 'Slow trips', analysis: 'slow-trips' }, { heading: 'Slow legs', analysis: 'slow-legs' }, { heading: 'Slow steps', analysis: 'slow-steps' }, { heading: 'Slow repeats', analysis: 'slow-repeats' }, { heading: 'Slow trip points', analysis: 'slow-trip-points' }] } RETURN NONE;
UPSERT type::record('report_def', 'second-device') CONTENT { title: 'Second device', `group`: 'Gaps and hidden stops', description: 'Signals that two devices recorded to this timeline.', position: 19, sections: [{ heading: 'Points away from a visit', analysis: 'off-visit' }, { heading: 'Stay and move', analysis: 'stay-and-move' }, { heading: 'A-B-A flips', analysis: 'aba-flip' }, { heading: 'Same-minute jumps', analysis: 'same-minute-jump' }, { heading: 'Two paths at once', analysis: 'two-paths' }, { heading: 'Impossible speeds', analysis: 'impossible-speed' }] } RETURN NONE;
UPSERT type::record('report_def', 'coverage') CONTENT { title: 'Coverage', `group`: 'Data quality', description: 'Per day: hours with data, the longest silence, number of GPS points, days with none.', position: 20, sections: [{ heading: 'Calendar of coverage', analysis: NONE }, { heading: 'Empty days', analysis: NONE }, { heading: 'Longest silences', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'source-data-quality') CONTENT { title: 'Source data quality', `group`: 'Data quality', description: 'Google’s own confidence scores for visits, places and activity types.', position: 21, sections: [{ heading: 'Visit probability', analysis: NONE }, { heading: 'Place probability', analysis: NONE }, { heading: 'Activity-type probability', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'movement-plausibility') CONTENT { title: 'Movement plausibility', `group`: 'Data quality', description: 'Impossible speeds, teleports, and trips whose distance disagrees with their ends.', position: 22, sections: [{ heading: 'Impossible speeds', analysis: NONE }, { heading: 'Teleports', analysis: NONE }, { heading: 'Distance mismatches', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'internal-consistency') CONTENT { title: 'Internal consistency', `group`: 'Data quality', description: 'Records that contradict each other: visits against places, activities against visits.', position: 23, sections: [{ heading: 'Visit and place far apart', analysis: NONE }, { heading: 'Activity ends against visits', analysis: NONE }, { heading: 'Paths against activities', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'geocode-accuracy') CONTENT { title: 'Geocode accuracy', `group`: 'Data quality', description: 'How closely Radar and Google agree on each place, for the range.', position: 24, sections: [{ heading: 'Recorded spot against Radar and Google', analysis: 'accuracy' }] } RETURN NONE;
UPSERT type::record('report_def', 'noise-and-duplicates') CONTENT { title: 'Noise and duplicates', `group`: 'Data quality', description: 'GPS drift, exact copies and twin fixes, and how much each changes the totals.', position: 25, sections: [{ heading: 'Noise by reason', analysis: NONE }, { heading: 'Duplicates', analysis: NONE }, { heading: 'Twins', analysis: NONE }, { heading: 'Effect on totals', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'exhibit-packet') CONTENT { title: 'Exhibit packet', `group`: 'Court', description: 'One PDF per exhibit set: case caption cover, exhibit index, numbered and stamped exhibits.', position: 26, sections: [{ heading: 'Cover', analysis: NONE }, { heading: 'Exhibit index', analysis: NONE }, { heading: 'Exhibits', analysis: NONE }, { heading: 'Method and source appendix', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'plain-language-summary') CONTENT { title: 'Plain-language summary', `group`: 'Court', description: 'One page per exhibit: what it shows and what it does not.', position: 27, sections: [{ heading: 'Summary per exhibit', analysis: NONE }, { heading: 'Limits beside each claim', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'timeline-exhibit') CONTENT { title: 'Timeline exhibit', `group`: 'Court', description: 'A chronology of chosen days or events, one page each, with map thumbnails.', position: 28, sections: [{ heading: 'Chosen days', analysis: NONE }, { heading: 'Map thumbnails', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'slides') CONTENT { title: 'Slides', `group`: 'Court', description: 'The same exhibits as a slide deck.', position: 29, sections: [{ heading: 'One exhibit per slide', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'presentation-mode') CONTENT { title: 'Presentation mode', `group`: 'Court', description: 'Full screen, large type, one point per screen, stepped with the arrow keys.', position: 30, sections: [{ heading: 'Day replay', analysis: NONE }, { heading: 'Place calendar', analysis: NONE }, { heading: 'Charts', analysis: NONE }] } RETURN NONE;
UPSERT type::record('report_def', 'full-data-package') CONTENT { title: 'Full data package', `group`: 'Data', description: 'Every table for the range with a manifest of counts and checksums, zipped.', position: 31, sections: [{ heading: 'Visits', analysis: NONE }, { heading: 'Activities', analysis: NONE }, { heading: 'Paths', analysis: NONE }, { heading: 'GPS points', analysis: NONE }, { heading: 'Manifest', analysis: NONE }] } RETURN NONE;
