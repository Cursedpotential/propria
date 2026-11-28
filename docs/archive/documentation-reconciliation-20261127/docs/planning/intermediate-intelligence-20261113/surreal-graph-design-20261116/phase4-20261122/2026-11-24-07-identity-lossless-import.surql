-- Phase 4 forward migration, review draft. Separate exact-statement approval is required before live use.
-- Source: REVIEW-2026-11-24-shared-identity-surreal.md §1 "Lossless mapping required before import"; Matt 2026-11-24 15:53
--   (one stable person ID; phone numbers, account IDs and every screen name point at it, each with its dates).
-- Adds to files 01 (reference/case) and 02 (analysis/main); never edits them. Schema only: no data statements, no grants.
-- Additive only: IF NOT EXISTS fields, widened ALTER FIELD types, ALTER TABLE comments, new events. Nothing is removed or narrowed.

USE NS reference DB case;

BEGIN TRANSACTION;

-- person: the record key is the registry entity UUID; names are display values and never decide uniqueness.
ALTER TABLE person COMMENT 'A real person in the case. id = the registry entity UUID (stable; never a name). name and the other names are display values; two people with one full name stay two records. Revised, never deleted; a merged person points at its survivor';
DEFINE FIELD IF NOT EXISTS canonical_name ON person TYPE none | string;            -- registry.entity.canonical_name, display only
DEFINE FIELD IF NOT EXISTS normalized_name ON person TYPE none | string;           -- registry.entity.normalized_name, a lookup aid, never unique
DEFINE FIELD IF NOT EXISTS short_name ON person TYPE none | string;                -- registry.person.short_name ("Matt", "Katrina") used by the catalog tools
DEFINE FIELD IF NOT EXISTS connection_to ON person TYPE none | string;             -- registry.person.connection_to (plaintiff, defendant, child, ...)
DEFINE FIELD IF NOT EXISTS relationship_type ON person TYPE none | string;         -- registry.person.relationship_type
DEFINE FIELD IF NOT EXISTS gender ON person TYPE none | string;                    -- registry.person.gender
DEFINE FIELD IF NOT EXISTS is_minor ON person TYPE none | bool;                    -- registry.person.is_minor
DEFINE FIELD IF NOT EXISTS is_party ON person TYPE none | bool;                    -- registry.entity.is_party
DEFINE FIELD IF NOT EXISTS is_flagged ON person TYPE none | bool;                  -- registry.person.is_flagged
DEFINE FIELD IF NOT EXISTS notes ON person TYPE none | string;                     -- registry.person.notes
DEFINE FIELD IF NOT EXISTS verification_state ON person TYPE none | 'proposed' | 'confirmed' | 'disputed';   -- registry.person.verification_state, same vocabulary
DEFINE FIELD IF NOT EXISTS identification_signal ON person TYPE none | string;     -- registry.person.identification_signal (e.g. "court caption")
DEFINE FIELD IF NOT EXISTS identification_confidence ON person TYPE none | number; -- registry.person.identification_confidence
DEFINE FIELD IF NOT EXISTS review_status ON person TYPE none | string;             -- registry.entity.review_status
DEFINE FIELD IF NOT EXISTS requires_human_review ON person TYPE none | bool;       -- registry.entity.requires_human_review
DEFINE FIELD IF NOT EXISTS safe_for_legal_use ON person TYPE none | bool;          -- registry.entity.safe_for_legal_use
DEFINE FIELD IF NOT EXISTS sensitivity_tier ON person TYPE none | string;          -- registry.entity.sensitivity_tier
DEFINE FIELD IF NOT EXISTS data_tier ON person TYPE none | string;                 -- registry.entity.data_tier
DEFINE FIELD IF NOT EXISTS evidence_confidence ON person TYPE none | number;       -- registry.entity.evidence_confidence
DEFINE FIELD IF NOT EXISTS first_seen_at ON person TYPE none | datetime;           -- registry.entity.first_seen_at
DEFINE FIELD IF NOT EXISTS last_seen_at ON person TYPE none | datetime;            -- registry.entity.last_seen_at
DEFINE FIELD IF NOT EXISTS created_at ON person TYPE none | datetime;              -- registry.entity.created_at, the original creation time (changed_at is this store's write time)
DEFINE FIELD IF NOT EXISTS system_from ON person TYPE none | datetime;             -- lower bound of registry.entity.sys_period
DEFINE FIELD IF NOT EXISTS system_to ON person TYPE none | datetime;               -- upper bound of registry.entity.sys_period (none = current)
DEFINE FIELD IF NOT EXISTS source_refs ON person TYPE array<object> FLEXIBLE DEFAULT [];   -- registry.entity.provenance, every {system, native_id, locator} as read
DEFINE FIELD IF NOT EXISTS merged_into ON person TYPE none | record<person>;       -- registry.entity.merged_into_id: a merged person points at its survivor
DEFINE FIELD IF NOT EXISTS merge_decision ON person TYPE none | record;            -- the history row or decision that established the merge

-- identifier: name kinds join phone/email/account/handle; the key carries platform and source account where the source states them.
ALTER TABLE identifier COMMENT 'The one table of Matt Salem\'s and Katrina Kinzel\'s numbers, accounts and names (Matt 19:42); an unknown number is just this row, with no identifies edge (Matt 19:41). id = [kind, normalized_value] when the source states no platform (phones, emails, short codes); [kind, normalized_value, platform] for a platform-local name or handle; [kind, normalized_value, platform, account_scope] when it is unique only within one source account. The same screen name on two platforms is two identifiers';
ALTER FIELD kind ON TABLE identifier TYPE 'phone' | 'email' | 'account' | 'handle' | 'short_code' | 'device_line' | 'ai_assistant' | 'name' | 'screen_name' | 'display_name' | 'nickname' | 'legal' | 'maiden' | 'misspelling' | 'phonetic' | 'initials' | 'other';   -- widened: the registry's finer name kinds kept verbatim, plus screen and display names
DEFINE FIELD IF NOT EXISTS account_scope ON identifier TYPE none | string;         -- the source account a handle or screen name is unique within, when only per-account unique
DEFINE FIELD IF NOT EXISTS registry_normalized ON identifier TYPE none | string;   -- registry.norm_identifier value for parity checks; normalized_value follows the Analysis party rule

-- identifies: one edge per registry alias assertion (id = the alias UUID), so several raw spellings of one identifier each keep their own history.
ALTER FIELD state ON TABLE identifies TYPE 'confirmed' | 'from_contacts' | 'proposed' | 'retired';   -- widened: registry retired kept; registry candidate is imported as proposed, never promoted
DEFINE FIELD IF NOT EXISTS raw_value ON identifies TYPE none | string;             -- the identifier exactly as the source spelled it (registry.entity_alias.alias_text)
DEFINE FIELD IF NOT EXISTS source_kind ON identifies TYPE none | string;           -- registry.entity_alias.alias_kind verbatim (legal, maiden, misspelling, ...)
DEFINE FIELD IF NOT EXISTS source_status ON identifies TYPE none | string;         -- registry.entity_alias.status verbatim (confirmed / candidate / retired) beside the mapped state
DEFINE FIELD IF NOT EXISTS period_stated ON identifies TYPE none | string;         -- the period as given, verbatim ("2021-2024", "to 2024"); valid_from/valid_to only when the source states instants
DEFINE FIELD IF NOT EXISTS confidence ON identifies TYPE none | number;            -- registry.entity_alias.confidence
DEFINE FIELD IF NOT EXISTS source_refs ON identifies TYPE array<object> FLEXIBLE DEFAULT [];   -- registry.entity_alias.provenance, every {system, native_id, locator} as read
DEFINE FIELD IF NOT EXISTS asserted_by ON identifies TYPE none | string;           -- registry.entity_alias.recorded_by: who last wrote the assertion
DEFINE FIELD IF NOT EXISTS asserted_at ON identifies TYPE none | datetime;         -- registry.entity_alias.created_at: when the assertion was first recorded

-- reference_revision: the registry change log arrives with its own actors, reasons, keys and times.
DEFINE FIELD IF NOT EXISTS source_change ON reference_revision TYPE none | string;  -- registry.identity_change.id (or another source log row id)
DEFINE FIELD IF NOT EXISTS change_reason ON reference_revision TYPE none | string;  -- registry.identity_change.change_reason
DEFINE FIELD IF NOT EXISTS recorded_by ON reference_revision TYPE none | string;    -- registry.identity_change.recorded_by, the original actor (never the importer)
DEFINE FIELD IF NOT EXISTS recorded_by_uid ON reference_revision TYPE none | string;   -- registry.identity_change.recorded_by_uid
DEFINE FIELD IF NOT EXISTS idempotency_key ON reference_revision TYPE none | string;   -- registry.identity_change.idempotency_key

-- Expected revision: every edit advances ref_rev by exactly one, so an edit naming a stale or equal revision is refused.
DEFINE EVENT IF NOT EXISTS ref_rev_expected ON person
  WHEN $event = 'UPDATE' AND $after.ref_rev != $before.ref_rev + 1
  THEN { THROW 'edit must name the expected ref_rev and advance it by one' };
DEFINE EVENT IF NOT EXISTS ref_rev_expected ON identifier
  WHEN $event = 'UPDATE' AND $after.ref_rev != $before.ref_rev + 1
  THEN { THROW 'edit must name the expected ref_rev and advance it by one' };
DEFINE EVENT IF NOT EXISTS ref_rev_expected ON identifies
  WHEN $event = 'UPDATE' AND $after.ref_rev != $before.ref_rev + 1
  THEN { THROW 'edit must name the expected ref_rev and advance it by one' };

COMMIT TRANSACTION;

USE NS analysis DB main;

BEGIN TRANSACTION;

-- Same delta for the Analysis copies (same record IDs and revisions as reference/case), so message senders resolve here.
ALTER TABLE person COMMENT 'Reference person copy in Analysis; keep the reference record key (the registry entity UUID, never a name)';
DEFINE FIELD IF NOT EXISTS canonical_name ON person TYPE none | string;            -- copy of reference person.canonical_name
DEFINE FIELD IF NOT EXISTS normalized_name ON person TYPE none | string;           -- copy of reference person.normalized_name
DEFINE FIELD IF NOT EXISTS short_name ON person TYPE none | string;                -- copy of reference person.short_name
DEFINE FIELD IF NOT EXISTS connection_to ON person TYPE none | string;             -- copy of reference person.connection_to
DEFINE FIELD IF NOT EXISTS relationship_type ON person TYPE none | string;         -- copy of reference person.relationship_type
DEFINE FIELD IF NOT EXISTS gender ON person TYPE none | string;                    -- copy of reference person.gender
DEFINE FIELD IF NOT EXISTS is_minor ON person TYPE none | bool;                    -- copy of reference person.is_minor
DEFINE FIELD IF NOT EXISTS is_party ON person TYPE none | bool;                    -- copy of reference person.is_party
DEFINE FIELD IF NOT EXISTS is_flagged ON person TYPE none | bool;                  -- copy of reference person.is_flagged
DEFINE FIELD IF NOT EXISTS notes ON person TYPE none | string;                     -- copy of reference person.notes
DEFINE FIELD IF NOT EXISTS verification_state ON person TYPE none | 'proposed' | 'confirmed' | 'disputed';   -- copy of reference person.verification_state
DEFINE FIELD IF NOT EXISTS identification_signal ON person TYPE none | string;     -- copy of reference person.identification_signal
DEFINE FIELD IF NOT EXISTS identification_confidence ON person TYPE none | number; -- copy of reference person.identification_confidence
DEFINE FIELD IF NOT EXISTS review_status ON person TYPE none | string;             -- copy of reference person.review_status
DEFINE FIELD IF NOT EXISTS requires_human_review ON person TYPE none | bool;       -- copy of reference person.requires_human_review
DEFINE FIELD IF NOT EXISTS safe_for_legal_use ON person TYPE none | bool;          -- copy of reference person.safe_for_legal_use
DEFINE FIELD IF NOT EXISTS sensitivity_tier ON person TYPE none | string;          -- copy of reference person.sensitivity_tier
DEFINE FIELD IF NOT EXISTS data_tier ON person TYPE none | string;                 -- copy of reference person.data_tier
DEFINE FIELD IF NOT EXISTS evidence_confidence ON person TYPE none | number;       -- copy of reference person.evidence_confidence
DEFINE FIELD IF NOT EXISTS first_seen_at ON person TYPE none | datetime;           -- copy of reference person.first_seen_at
DEFINE FIELD IF NOT EXISTS last_seen_at ON person TYPE none | datetime;            -- copy of reference person.last_seen_at
DEFINE FIELD IF NOT EXISTS created_at ON person TYPE none | datetime;              -- copy of reference person.created_at
DEFINE FIELD IF NOT EXISTS system_from ON person TYPE none | datetime;             -- copy of reference person.system_from
DEFINE FIELD IF NOT EXISTS system_to ON person TYPE none | datetime;               -- copy of reference person.system_to
DEFINE FIELD IF NOT EXISTS source_refs ON person TYPE array<object> FLEXIBLE DEFAULT [];   -- copy of reference person.source_refs
DEFINE FIELD IF NOT EXISTS merged_into ON person TYPE none | record<person>;       -- copy of reference person.merged_into, so readers follow the survivor here too
DEFINE FIELD IF NOT EXISTS merge_decision ON person TYPE none | record;            -- copy of reference person.merge_decision

ALTER TABLE identifier COMMENT 'Reference identifier copy in Analysis; same key as reference/case: [kind, normalized_value], plus platform and account_scope when the source states them. An unknown number is just this row, with no identifies edge (Matt 19:41)';
ALTER FIELD kind ON TABLE identifier TYPE 'phone' | 'email' | 'account' | 'handle' | 'short_code' | 'device_line' | 'ai_assistant' | 'name' | 'screen_name' | 'display_name' | 'nickname' | 'legal' | 'maiden' | 'misspelling' | 'phonetic' | 'initials' | 'other';   -- widened exactly as reference/case
DEFINE FIELD IF NOT EXISTS account_scope ON identifier TYPE none | string;         -- copy of reference identifier.account_scope
DEFINE FIELD IF NOT EXISTS registry_normalized ON identifier TYPE none | string;   -- copy of reference identifier.registry_normalized

ALTER FIELD state ON TABLE identifies TYPE 'confirmed' | 'from_contacts' | 'proposed' | 'retired';   -- widened exactly as reference/case
DEFINE FIELD IF NOT EXISTS raw_value ON identifies TYPE none | string;             -- copy of reference identifies.raw_value
DEFINE FIELD IF NOT EXISTS source_kind ON identifies TYPE none | string;           -- copy of reference identifies.source_kind
DEFINE FIELD IF NOT EXISTS source_status ON identifies TYPE none | string;         -- copy of reference identifies.source_status
DEFINE FIELD IF NOT EXISTS period_stated ON identifies TYPE none | string;         -- copy of reference identifies.period_stated
DEFINE FIELD IF NOT EXISTS confidence ON identifies TYPE none | number;            -- copy of reference identifies.confidence
DEFINE FIELD IF NOT EXISTS source_refs ON identifies TYPE array<object> FLEXIBLE DEFAULT [];   -- copy of reference identifies.source_refs
DEFINE FIELD IF NOT EXISTS asserted_by ON identifies TYPE none | string;           -- copy of reference identifies.asserted_by
DEFINE FIELD IF NOT EXISTS asserted_at ON identifies TYPE none | datetime;         -- copy of reference identifies.asserted_at

-- A copy only moves forward: a refresh carrying the same or an older ref_rev is refused.
DEFINE EVENT IF NOT EXISTS ref_rev_copy_advances ON person
  WHEN $event = 'UPDATE' AND $after.ref_rev <= $before.ref_rev
  THEN { THROW 'copy refresh must carry a newer reference ref_rev' };
DEFINE EVENT IF NOT EXISTS ref_rev_copy_advances ON identifier
  WHEN $event = 'UPDATE' AND $after.ref_rev <= $before.ref_rev
  THEN { THROW 'copy refresh must carry a newer reference ref_rev' };
DEFINE EVENT IF NOT EXISTS ref_rev_copy_advances ON identifies
  WHEN $event = 'UPDATE' AND $after.ref_rev <= $before.ref_rev
  THEN { THROW 'copy refresh must carry a newer reference ref_rev' };

COMMIT TRANSACTION;
