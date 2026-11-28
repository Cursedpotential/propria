-- Parse-check input only. Proposed replacement for draft 07. Same block for analysis/main (change the USE line).
USE NS reference DB case;

BEGIN TRANSACTION;

ALTER TABLE person COMMENT 'A real person in the case. id = the registry entity UUID, stable, never a name. name is display only; two people with one name stay two records. A merged person points at its survivor through merged_into. Revised, never deleted';
DEFINE FIELD OVERWRITE short_name  ON person TYPE none | string COMMENT 'registry.person.short_name (Matt, Katrina)';
DEFINE FIELD OVERWRITE merged_into ON person TYPE none | record<person> COMMENT 'The survivor when this person was merged; readers follow it';
DEFINE FIELD OVERWRITE source_refs ON person TYPE array<object> FLEXIBLE DEFAULT [] COMMENT 'registry.entity.provenance: every {system, native_id, locator} as read';
DEFINE FIELD OVERWRITE registry    ON person TYPE none | object FLEXIBLE COMMENT 'Every other registry.entity and registry.person column, verbatim under its own name';

ALTER TABLE identifier COMMENT 'One number, address or name as it appears in messages. id = [kind, value] for phones, emails, RCS handles and short codes (both parts come from fn::sbr_party, so they are never corrected by hand); id = [name, value, scope] for a name, where scope is the place it is unique: a platform (facebook), a device key for per-export labels such as Me, or any for a registry name with no stated place. Finer name kinds (legal, maiden, nickname) live on identifies.source_kind. An unknown number is just this row, with no identifies edge (Matt 19:41)';
DEFINE FIELD OVERWRITE kind ON identifier TYPE 'phone' | 'email' | 'account' | 'handle' | 'short_code' | 'device_line' | 'ai_assistant' | 'name';

DEFINE FIELD OVERWRITE state         ON identifies TYPE 'confirmed' | 'from_contacts' | 'proposed' | 'retired' COMMENT 'retired = no longer believed; never used to label';
DEFINE FIELD OVERWRITE raw_value     ON identifies TYPE none | string COMMENT 'The identifier exactly as the source spelled it';
DEFINE FIELD OVERWRITE source_kind   ON identifies TYPE none | string COMMENT 'registry alias_kind verbatim (name, legal, phone, ...)';
DEFINE FIELD OVERWRITE period_stated ON identifies TYPE none | string COMMENT 'The period exactly as given; valid_from and valid_to are read from it (half-open, America/Detroit days)';
DEFINE FIELD OVERWRITE source_refs   ON identifies TYPE array<object> FLEXIBLE DEFAULT [] COMMENT 'registry.entity_alias.provenance as read';
DEFINE FIELD OVERWRITE registry      ON identifies TYPE none | object FLEXIBLE COMMENT 'registry.entity_alias status, confidence, normalized, recorded_by and created_at, verbatim';

-- Shared normaliser: one file, applied unchanged to reference/case and analysis/main.
DEFINE FUNCTION OVERWRITE fn::sbr_party($a: string) -> string {
	LET $t = string::lowercase(string::trim($a));
	IF string::contains($t, '@') { RETURN $t; };
	LET $all = string::replace($t, <regex>'[^0-9]', '');
	IF string::len($all) = 0 { RETURN $t; };
	LET $d = IF (string::starts_with($t, '*') OR string::starts_with($t, '#')) AND string::len($all) > 11 {
		string::slice($all, string::len($all) - 10, string::len($all))
	} ELSE { $all };
	IF string::len($d) = 10 { RETURN '+1' + $d; };
	IF string::len($d) = 11 AND string::starts_with($d, '1') { RETURN '+' + $d; };
	IF string::starts_with($t, '+') { RETURN '+' + $d; };
	RETURN $d;
} COMMENT 'Address key for phones, emails and RCS handles. Never used for names';

DEFINE FUNCTION OVERWRITE fn::sbr_name($a: string) -> string {
	RETURN string::lowercase(string::trim(string::replace($a, <regex>'[ \t\r\n]+', ' ')));
} COMMENT 'Name key: lowercase, trimmed, inner spaces collapsed';

DEFINE FUNCTION OVERWRITE fn::sbr_name_identifier($a: string, $scope: string) -> record<identifier> {
	RETURN type::record('identifier', ['name', fn::sbr_name($a), $scope]);
};

DEFINE FUNCTION OVERWRITE fn::sbr_holders($id: record<identifier>, $at: option<datetime>) -> array<record<person>> {
	RETURN array::distinct(($id->(identifies WHERE state IN ['confirmed', 'from_contacts']
		AND ($at = NONE OR ((valid_from = NONE OR valid_from <= $at) AND (valid_to = NONE OR $at < valid_to))))->person)
		.map(|$p| $p.merged_into ?? $p));
} COMMENT 'Who held this identifier at $at (any time when $at is NONE). Retired and proposed edges never count';

DEFINE FUNCTION OVERWRITE fn::sbr_label($ids: array<record<identifier>>, $at: option<datetime>) -> string {
	RETURN array::join($ids.map(|$i| {
		LET $who = fn::sbr_holders($i, $at);
		IF array::len($who) = 0 { RETURN <string> record::id($i)[1] };
		array::join($who.map(|$p| $p.name), ' / ')
	}), ', ');
} COMMENT 'Name when known at $at, else the number or name as written (Matt 19:41). Two holders show as A / B';

COMMIT TRANSACTION;

-- Analysis copy refresh (Q7): read reference, write analysis in one analysis transaction.
USE NS reference DB case;
LET $people = SELECT * FROM person;
LET $ids = SELECT * FROM identifier;
LET $edges = SELECT * FROM identifies;
USE NS analysis DB main;
BEGIN TRANSACTION;
FOR $r IN $people { UPSERT $r.id CONTENT $r RETURN NONE; };
FOR $r IN $ids { UPSERT $r.id CONTENT $r RETURN NONE; };
DELETE identifies RETURN NONE;
INSERT RELATION INTO identifies $edges RETURN NONE;
COMMIT TRANSACTION;

-- (a) who is it
LET $raw = '810-275-1930';
LET $at = d'2024-11-25T17:00:00Z';
LET $id = fn::sbr_identifier($raw);
SELECT out AS person, out.name AS name, raw_value, state, valid_from, valid_to, period_stated, basis
FROM identifies
WHERE in = $id AND state IN ['confirmed', 'from_contacts']
	AND (valid_from = NONE OR valid_from <= $at) AND (valid_to = NONE OR $at < valid_to);

-- (b) every identifier of a person
LET $person = person:⟨01a0f751-e07b-76c7-8c0f-65692ad656b8⟩;
SELECT in AS identifier, in.kind AS kind, record::id(in)[1] AS value, raw_value, source_kind, state,
	valid_from, valid_to, period_stated, basis
FROM identifies WHERE out = $person ORDER BY valid_from;

-- (c) message page with names
LET $thread = thread:x;
LET $from = d'2024-11-01T04:00:00Z';
LET $to = d'2024-12-01T05:00:00Z';
SELECT id, occurred_at, direction, body,
	fn::sbr_label([sender], occurred_at) AS sender_name,
	fn::sbr_label(recipients, occurred_at) AS recipient_names
FROM message
WHERE thread = $thread AND occurred_at >= $from AND occurred_at < $to
ORDER BY occurred_at LIMIT 500;
