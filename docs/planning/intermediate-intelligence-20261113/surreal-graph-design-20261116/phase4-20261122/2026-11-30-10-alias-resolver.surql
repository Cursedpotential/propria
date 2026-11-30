-- Aliases on the existing identifier + identifies contract, a resolver, and resolved names on the normalized tables.
-- Additive to 01, 02 and 07; nothing is renamed or dropped. Stele TASK-21.
-- Owner 2026-11-30: 12:10 anything resolves through the alias table (open-ended kinds); 12:15 the number stays, the
-- saved name is a field; 12:16 every named contact is a person, dedup by number; 12:05 a different area code is a
-- different person, never merge on a first name; 12:17 raw tables get nothing, names live on the normalized tables
-- ("just add a field": sender_person/sender_name/recipient_person/recipient_name, refreshed on reload).
-- The editable source is alias-table.csv, loaded by scripts/identity_registry_to_surreal.py --alias-csv.
-- Applied once (2026-11-30): the kind migration cannot run again while its index exists; later changes go in a new file.
-- No hashing. merge_candidate rows are never applied automatically.
-- Byline: Claude Code · Opus 5.5 · 2026-11-30 (design: Surreal adviser, same day).

-- ---------- reference/case ----------
USE NS reference DB case;
BEGIN TRANSACTION;
DEFINE FIELD OVERWRITE kind ON identifier TYPE string ASSERT $value = /^[a-z][a-z0-9_]*$/ MIGRATE EXISTING ROWS AS kind_open USING <string> $value FALLBACK 'unknown';
DEFINE FIELD IF NOT EXISTS label        ON identifier TYPE none | string;
DEFINE FIELD IF NOT EXISTS labels_seen  ON identifier TYPE array<string> DEFAULT [] MIGRATE EXISTING ROWS AS labels_seen_init USING [] FALLBACK [];
DEFINE FIELD IF NOT EXISTS organization ON identifier TYPE none | string;
DEFINE FIELD IF NOT EXISTS class        ON identifier TYPE none | 'person_line' | 'system' | 'unknown';
DEFINE FIELD IF NOT EXISTS raw_values   ON identifier TYPE array<string> DEFAULT [] MIGRATE EXISTING ROWS AS raw_values_init USING [] FALLBACK [];
DEFINE FIELD IF NOT EXISTS source_file  ON identifier TYPE none | string;
DEFINE FIELD IF NOT EXISTS source_row   ON identifier TYPE none | string;
DEFINE FIELD IF NOT EXISTS updated_at   ON identifier TYPE none | datetime;
COMMIT TRANSACTION;
BEGIN TRANSACTION;  -- indexes after the migrations commit
DEFINE INDEX IF NOT EXISTS identifier_kind_value ON identifier FIELDS kind, normalized_value;
DEFINE INDEX IF NOT EXISTS identifier_label      ON identifier FIELDS label;
DEFINE FIELD IF NOT EXISTS source_file ON identifies TYPE none | string;
DEFINE FIELD IF NOT EXISTS recorded_at ON identifies TYPE none | datetime;
DEFINE INDEX IF NOT EXISTS identifies_in_from ON identifies FIELDS in, valid_from;
DEFINE FIELD IF NOT EXISTS contact_sources ON person TYPE array<string> DEFAULT [] MIGRATE EXISTING ROWS AS contact_sources_init USING [] FALLBACK [];
COMMIT TRANSACTION;

-- ---------- analysis/main ----------
USE NS analysis DB main;
BEGIN TRANSACTION;
DEFINE FIELD OVERWRITE kind ON identifier TYPE string ASSERT $value = /^[a-z][a-z0-9_]*$/ MIGRATE EXISTING ROWS AS kind_open USING <string> $value FALLBACK 'unknown';
DEFINE FIELD IF NOT EXISTS label        ON identifier TYPE none | string;
DEFINE FIELD IF NOT EXISTS labels_seen  ON identifier TYPE array<string> DEFAULT [] MIGRATE EXISTING ROWS AS labels_seen_init USING [] FALLBACK [];
DEFINE FIELD IF NOT EXISTS organization ON identifier TYPE none | string;
DEFINE FIELD IF NOT EXISTS class        ON identifier TYPE none | 'person_line' | 'system' | 'unknown';
DEFINE FIELD IF NOT EXISTS raw_values   ON identifier TYPE array<string> DEFAULT [] MIGRATE EXISTING ROWS AS raw_values_init USING [] FALLBACK [];
DEFINE FIELD IF NOT EXISTS source_file  ON identifier TYPE none | string;
DEFINE FIELD IF NOT EXISTS source_row   ON identifier TYPE none | string;
DEFINE FIELD IF NOT EXISTS updated_at   ON identifier TYPE none | datetime;
COMMIT TRANSACTION;
BEGIN TRANSACTION;  -- indexes after the migrations commit
DEFINE INDEX IF NOT EXISTS identifier_kind_value ON identifier FIELDS kind, normalized_value;
DEFINE INDEX IF NOT EXISTS identifier_label      ON identifier FIELDS label;
DEFINE FIELD IF NOT EXISTS source_file ON identifies TYPE none | string;
DEFINE FIELD IF NOT EXISTS recorded_at ON identifies TYPE none | datetime;
DEFINE INDEX IF NOT EXISTS identifies_in_from ON identifies FIELDS in, valid_from;
DEFINE FIELD IF NOT EXISTS contact_sources ON person TYPE array<string> DEFAULT [] MIGRATE EXISTING ROWS AS contact_sources_init USING [] FALLBACK [];

DEFINE TABLE IF NOT EXISTS merge_candidate TYPE NORMAL SCHEMAFULL
  COMMENT 'A possible same-contact pair for the owner; id = [rule, a, b] sorted; never applied automatically' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS a          ON merge_candidate TYPE record;
DEFINE FIELD IF NOT EXISTS b          ON merge_candidate TYPE record;
DEFINE FIELD IF NOT EXISTS rule       ON merge_candidate TYPE string;
DEFINE FIELD IF NOT EXISTS evidence   ON merge_candidate TYPE none | string;
DEFINE FIELD IF NOT EXISTS decision   ON merge_candidate TYPE 'pending' | 'accept' | 'reject' DEFAULT 'pending';
DEFINE FIELD IF NOT EXISTS decided_by ON merge_candidate TYPE none | string;
DEFINE FIELD IF NOT EXISTS decided_at ON merge_candidate TYPE none | datetime;
DEFINE INDEX IF NOT EXISTS merge_candidate_decision ON merge_candidate FIELDS decision;

-- Resolved names on the normalized tables only (raw tables untouched). Refreshed by fn::refresh_names after a reload.
DEFINE FIELD IF NOT EXISTS sender_person    ON message TYPE none | record<person>;
DEFINE FIELD IF NOT EXISTS sender_name      ON message TYPE none | string;
DEFINE FIELD IF NOT EXISTS recipient_person ON message TYPE array<record<person>> DEFAULT [];
DEFINE FIELD IF NOT EXISTS recipient_name   ON message TYPE none | string;
DEFINE FIELD IF NOT EXISTS sender_person    ON call TYPE none | record<person>;
DEFINE FIELD IF NOT EXISTS sender_name      ON call TYPE none | string;
DEFINE FIELD IF NOT EXISTS recipient_person ON call TYPE array<record<person>> DEFAULT [];
DEFINE FIELD IF NOT EXISTS recipient_name   ON call TYPE none | string;
DEFINE INDEX IF NOT EXISTS message_sender_person ON message FIELDS sender_person, occurred_at;
DEFINE INDEX IF NOT EXISTS message_recipient_person ON message FIELDS recipient_person.*;
DEFINE INDEX IF NOT EXISTS call_sender_person ON call FIELDS sender_person, occurred_at;
DEFINE INDEX IF NOT EXISTS call_recipient_person ON call FIELDS recipient_person.*;

-- Normalize one alias value by kind: numbers by the SBV party rule, addresses and handles lowercased, names collapsed.
DEFINE FUNCTION OVERWRITE fn::alias_norm($kind: string, $value: string) -> string {
  IF $kind INSIDE ['phone', 'short_code'] { RETURN fn::sbr_party($value) };
  IF $kind INSIDE ['email', 'handle', 'screen_name'] { RETURN string::lowercase(string::trim($value)) };
  RETURN string::lowercase(string::trim(string::replace($value, <regex> '[ ]+', ' ')));
};

-- One identifier to its person(s) at a moment: active identifies edges valid at $at, not retired, merged_into followed.
DEFINE FUNCTION OVERWRITE fn::resolve_identifier($id: none | record<identifier>, $at: none | datetime) -> object {
  IF $id = NONE { RETURN {identifier: NONE, class: NONE, label: NONE, persons: [], status: 'unknown'} };
  LET $row = SELECT label, class, normalized_value FROM ONLY $id;
  IF $row = NONE { RETURN {identifier: $id, class: NONE, label: NONE, persons: [], status: 'unknown'} };
  IF $row.class = 'system' { RETURN {identifier: $id, class: 'system', label: $row.label, persons: [], status: 'system'} };
  LET $edges = SELECT out, valid_from, valid_to FROM identifies WHERE in = $id AND state NOTINSIDE ['retired']
    AND ($at = NONE OR valid_from = NONE OR valid_from <= $at) AND ($at = NONE OR valid_to = NONE OR valid_to > $at);
  LET $persons = array::distinct($edges.map(|$e| $e.out.merged_into ?? $e.out));
  RETURN {identifier: $id, class: $row.class, label: $row.label, persons: $persons,
    status: IF array::len($persons) = 1 { 'resolved' } ELSE IF array::len($persons) > 1 { 'ambiguous' } ELSE { 'unlinked' }};
};

DEFINE FUNCTION OVERWRITE fn::resolve_alias($kind: string, $value: string, $at: none | datetime) -> object {
  RETURN fn::resolve_identifier(type::record('identifier', [$kind, fn::alias_norm($kind, $value)]), $at);
};

-- Any value: classified by the SBV party rule; a bare single word is a name and resolves only through a name alias,
-- which is ambiguous when more than one person carries it.
DEFINE FUNCTION OVERWRITE fn::resolve_any($value: string, $at: none | datetime) -> object {
  LET $p = fn::sbr_party($value);
  LET $kind = fn::sbr_party_kind($p);
  IF $kind != 'phone' OR string::len(string::replace($p, <regex> '[^0-9]', '')) >= 7 {
    LET $hit = fn::resolve_alias($kind, $value, $at);
    IF $hit.status != 'unknown' { RETURN $hit };
  };
  LET $named = SELECT VALUE id FROM identifier WHERE kind INSIDE ['name', 'legal', 'nickname', 'screen_name'] AND normalized_value = fn::alias_norm('name', $value);
  IF array::len($named) = 0 { RETURN {identifier: NONE, class: NONE, label: NONE, persons: [], status: 'unknown'} };
  LET $hit = fn::resolve_identifier($named[0], $at);
  RETURN IF array::len(string::split(string::trim($value), ' ')) = 1
    { $hit + {status: 'ambiguous'} } ELSE { $hit };
};

-- Display name for one identifier at a moment: the person's name, else the saved label, else the number itself.
DEFINE FUNCTION OVERWRITE fn::alias_display($id: none | record<identifier>, $at: none | datetime) -> object {
  LET $hit = fn::resolve_identifier($id, $at);
  LET $person = IF $hit.status = 'resolved' { $hit.persons[0] } ELSE { NONE };
  RETURN {person: $person,
    name: ($person.name ?? $hit.label) ?? (IF $id != NONE { record::id($id)[1] } ELSE { NONE })};
};

-- Refresh the resolved name fields of the given message or call rows (after an alias reload, or at write time).
DEFINE FUNCTION OVERWRITE fn::refresh_names($rows: array<record>) -> int {
  FOR $row IN $rows {
    LET $r = SELECT sender, recipients, holder, occurred_at FROM ONLY $row;
    IF $r != NONE {
      LET $s = fn::alias_display($r.sender, $r.occurred_at);
      LET $to = ($r.recipients ?? []).map(|$i| fn::alias_display($i, $r.occurred_at)) ?? [];
      UPDATE $row SET sender_person = $s.person, sender_name = $s.name,
        recipient_person = array::distinct($to.filter(|$d| $d.person != NONE).map(|$d| $d.person)),
        recipient_name = array::join($to.map(|$d| $d.name ?? ''), ', ') RETURN NONE;
    };
  };
  RETURN array::len($rows);
};
COMMIT TRANSACTION;
