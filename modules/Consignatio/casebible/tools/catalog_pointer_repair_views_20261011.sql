-- Reconnect historical records through reversible current-location views.
-- Inputs: retained records, append-only pointer/recovery evidence, receipt-selected current inventory.
-- Effects: reader views/functions and versioned registry history only. No source homes or memberships change.
-- Byline: Codex GPT-6, 2026-10-11.
SET work_mem='128MB'; SET statement_timeout='20min'; SET lock_timeout='20s'; SET duckdb.force_execution=off;
BEGIN;
SELECT pg_advisory_xact_lock(81020261011);
CREATE OR REPLACE FUNCTION raw_duck.resolve_source_locator(p_recorded_key text,p_recorded_size bigint DEFAULT NULL)
RETURNS jsonb LANGUAGE sql STABLE AS $resolve$
WITH expected AS (
 SELECT DISTINCT recorded_size,expected_sha1 FROM raw_duck.catalog_pointer_payloads
 WHERE repair_id='catalog-pointer-repair-20261011-v4' AND recorded_key=p_recorded_key
 AND (p_recorded_size IS NULL OR recorded_size=p_recorded_size)
), candidates AS (
 SELECT DISTINCT o.key,o.size,o.sha1,o.object_version_id,o.listed_at,'historical_sha1_size'::text AS match_basis
 FROM expected e JOIN raw_duck.bucket_objects_current o ON o.provider='b2' AND o.bucket='salem-data'
 AND o.size=e.recorded_size AND o.sha1=e.expected_sha1
 UNION
 SELECT o.key,o.size,o.sha1,o.object_version_id,o.listed_at,'same_key_size_metadata_only'
 FROM raw_duck.bucket_objects_current o WHERE o.provider='b2' AND o.bucket='salem-data' AND o.key=p_recorded_key
 AND (p_recorded_size IS NULL OR o.size=p_recorded_size) AND NOT EXISTS(SELECT 1 FROM expected)
), documented_replacements AS (
 SELECT r.original_key,r.damaged_key,o.key,o.size,o.sha1,o.object_version_id,o.listed_at,r.replacement_sha256,r.replacement_evidence,r.as_of
 FROM raw_duck.catalog_recovery_links r JOIN raw_duck.bucket_objects_current o
 ON o.provider='b2' AND o.bucket='salem-data' AND o.key=r.replacement_key AND o.size=r.replacement_size
 AND o.sha1=r.replacement_sha1 AND o.object_version_id=r.replacement_file_id
 WHERE r.repair_id='catalog-pointer-repair-20261011-v4' AND r.original_key=p_recorded_key
 AND (p_recorded_size IS NULL OR r.damaged_size=p_recorded_size)
)
SELECT jsonb_build_object(
 'repair_id','catalog-pointer-repair-20261011-v4','recorded_key',p_recorded_key,'recorded_size',p_recorded_size,
 'expected_content_variants',(SELECT count(*) FROM expected),
 'resolution_status',CASE
   WHEN (SELECT count(*) FROM expected)>1 THEN 'ambiguous_recorded_content'
   WHEN EXISTS(SELECT 1 FROM documented_replacements) THEN 'documented_replacement_available'
   WHEN NOT EXISTS(SELECT 1 FROM expected) AND EXISTS(SELECT 1 FROM candidates) THEN 'same_key_metadata_only'
   WHEN NOT EXISTS(SELECT 1 FROM expected) THEN 'unresolved_hash'
   WHEN (SELECT count(*) FROM candidates)>1 THEN 'multiple_current_hash_matches'
   WHEN EXISTS(SELECT 1 FROM candidates) THEN 'one_current_hash_match'
   ELSE 'no_current_hash_match' END,
 'candidate_copy_count',(SELECT count(*) FROM candidates),
 'candidate_locations',coalesce((SELECT jsonb_agg(to_jsonb(c)||jsonb_build_object(
   'known_all_zero',EXISTS(SELECT 1 FROM raw_duck.catalog_recovery_links b WHERE b.damaged_size=c.size AND b.damaged_sha1=c.sha1)
       OR EXISTS(SELECT 1 FROM raw_duck.integrity_hold h WHERE h.size=c.size AND h.original_hash=c.sha1 AND lower(h.hash_kind) IN('sha1','sha-1') AND (h.reason ~* 'zero' OR h.status ~* 'zero')),
   'known_format_failure',EXISTS(SELECT 1 FROM raw_duck.recovery_integrity_20260916 i WHERE i.size=c.size AND i.sha1=c.sha1 AND i.status='fail'),
   'historical_format_checks',coalesce((SELECT jsonb_agg(jsonb_build_object('status',i.status,'reason',i.reason,'tool',i.tool,'tool_version',i.tool_version,'checked_at',i.checked_at,'recorded_key',i.key))
       FROM raw_duck.recovery_integrity_20260916 i WHERE i.size=c.size AND i.sha1=c.sha1),'[]'::jsonb),
   'known_incomplete_native_unit',EXISTS(SELECT 1 FROM raw_duck.catalog_integrity_note_locators nl WHERE nl.expected_sha1=c.sha1 AND nl.size=c.size),
   'usable_for_survivor_selection',false) ORDER BY c.key,c.object_version_id) FROM candidates c),'[]'::jsonb),
 'documented_replacement_locations',coalesce((SELECT jsonb_agg(to_jsonb(r)||jsonb_build_object('verification_scope','historical body receipt plus current observed version/hash metadata; no new body read','survivor_winner',false) ORDER BY r.key,r.object_version_id)
   FROM documented_replacements r),'[]'::jsonb),
 'historical_source_integrity_notes',coalesce((SELECT jsonb_agg(to_jsonb(n)) FROM raw_duck.catalog_source_integrity_notes n WHERE EXISTS(SELECT 1 FROM raw_duck.catalog_integrity_note_locators nl WHERE nl.note_id=n.note_id AND nl.recorded_key=p_recorded_key)),'[]'::jsonb),
 'oldest_original_winner',NULL,'richest_metadata_winner',NULL,
 'package_completeness','unverified','final_home_selected',false,
 'source_home_changed_by_repair',false,'body_validation_performed_by_repair',false);
$resolve$;
COMMENT ON FUNCTION raw_duck.resolve_source_locator(text,bigint) IS
 'Resolve old source coordinates without overwriting history. Hash-linked copies and documented replacement versions remain distinct. Known bad copies stay flagged; no date/metadata winner or final home is chosen. Codex 2026-10-11.';

CREATE OR REPLACE VIEW raw_duck.source_occurrences_current AS
 SELECT s.*,raw_duck.resolve_source_locator(s.b2_key,s.size) AS current_locator,
 coalesce((SELECT jsonb_agg(to_jsonb(n)) FROM raw_duck.catalog_source_integrity_notes n WHERE n.size=s.size AND (n.source_id=s.source_id OR (lower(s.native_hash_kind) IN('sha256','sha-256') AND n.source_sha256=s.native_hash))),'[]'::jsonb) AS historical_integrity_notes
 FROM raw_duck.source_occurrences s;

CREATE OR REPLACE VIEW raw_duck.atomic_unit_members_current AS
 SELECT m.unit_id,m.key AS recorded_key,u.parent_unit_id,u.unit_root,
 CASE WHEN left(m.key,length(u.unit_root)+1)=u.unit_root||'/' THEN substr(m.key,length(u.unit_root)+2) ELSE NULL END AS recorded_relative_path,
 raw_duck.resolve_source_locator(m.key,NULL) AS current_locator,
 'legacy_candidate_boundary_not_owner_confirmed'::text AS boundary_status,
 false AS whole_native_package_certified
 FROM raw_duck.atomic_unit_members m JOIN raw_duck.atomic_units u USING(unit_id);

CREATE OR REPLACE VIEW raw_duck.atomic_units_current AS
 SELECT u.*,'legacy_candidate_boundary_not_owner_confirmed'::text AS boundary_status,
 false AS whole_native_package_certified FROM raw_duck.atomic_units u;

CREATE OR REPLACE VIEW raw_duck.casevault_placement_current AS
 SELECT p.*,o.key IS NOT NULL AS recorded_destination_present,
 o.size AS observed_destination_size,o.sha1 AS observed_destination_sha1,o.object_version_id AS observed_destination_version_id,
 coalesce(o.size=p.dst_size AND o.sha1=p.dst_sha1,false) AS recorded_destination_hash_size_match,
 raw_duck.resolve_source_locator(p.dst_key,p.dst_size) AS current_locator
 FROM raw_duck.casevault_placement p LEFT JOIN raw_duck.bucket_objects_current o
 ON o.provider='b2' AND o.bucket='salem-data' AND o.key=p.dst_key;

CREATE OR REPLACE VIEW raw_duck.superindex_source_current AS
 SELECT o.provider,o.bucket,o.key,o.size,o.sha1,o.md5,o.modtime,o.listed_at,
 coalesce(v.name,regexp_replace(o.key,'^.*/','')) AS name,
 coalesce(v.occurrence_count,0) AS occurrence_count,coalesce(v.occurrences,'[]'::jsonb) AS occurrences,
 o.object_version_id,
 CASE WHEN v.key IS NULL THEN 'no_matching_historical_key'
      WHEN v.sha1 IS NULL THEN 'same_key_size_only'
      ELSE 'same_key_sha1_size' END::text AS provenance_link_basis
 FROM raw_duck.bucket_objects_current o LEFT JOIN raw_duck.vault_index_source_20260918 v
 ON o.provider='b2' AND o.bucket='salem-data' AND o.key=v.key AND o.size=v.size
 AND (v.sha1 IS NULL OR o.sha1=v.sha1);

CREATE OR REPLACE VIEW raw_duck.b2_content AS
 SELECT DISTINCT b.md5,b.size,o.key AS b2_key,'retained_md5_sha1_bridge_to_current_b2'::text AS origin
 FROM raw_duck.md5_sha1_bridge_20261002 b JOIN raw_duck.bucket_objects_current o
 ON o.provider='b2' AND o.bucket='salem-data' AND o.size=b.size AND o.sha1=b.sha1;

CREATE OR REPLACE VIEW raw_duck.catalog_runtime_availability AS
 SELECT r.*,to_regclass(format('%I.%I',r.object_schema,r.object_name)) IS NOT NULL AS relation_present_in_this_runtime,
 'catalog-pointer-repair-20261011-v4'::text AS restoration_receipt
 FROM raw_duck.catalog_registry r;

CREATE TABLE IF NOT EXISTS raw_duck.catalog_registry_history (
 repair_id text NOT NULL,object_schema text NOT NULL,object_name text NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT now(),prior_record jsonb NOT NULL,
 PRIMARY KEY(repair_id,object_schema,object_name));
INSERT INTO raw_duck.catalog_registry_history(repair_id,object_schema,object_name,prior_record)
 SELECT 'catalog-pointer-repair-20261011-v4',object_schema,object_name,to_jsonb(r) FROM raw_duck.catalog_registry r ON CONFLICT DO NOTHING;

INSERT INTO raw_duck.catalog_registry(object_schema,object_name,object_type,kind,covers,as_of,status,made_by,evidence)
VALUES
 ('raw_duck','bucket_objects_current','view','inventory','Latest complete receipt per provider/bucket; B2 observed October 11 05:59:57-06:03:07 UTC; retained R2 observations dated October 7','2026-10-11','current','bucket_objects_load.py','catalog-pointer-repair-20261011-v4; retained generation/history; metadata only'),
 ('raw_duck','source_occurrences','table','provenance','Exact restored October 7 source observations; historical b2_key unchanged; use source_occurrences_current/resolve_source_locator for observed current copies','2026-10-07','current','catalog_pointer_repair_20261011.py','Exact retained snapshot restored; no survivor selection'),
 ('raw_duck','atomic_units','table','provenance','608 retained legacy candidate units; parent IDs unchanged; native acquisition completeness and owner boundary confirmation remain unproved','2026-10-07','current','retained source snapshot','Do not treat path-detected units or member counts as native completeness'),
 ('raw_duck','atomic_unit_members','table','provenance','128834 retained historical member paths; use atomic_unit_members_current for reversible current locator evidence','2026-10-07','current','retained source snapshot','All old paths and memberships preserved'),
 ('raw_duck','source_occurrences_current','view','provenance','One row per retained occurrence with current content/replacement locator overlay','2026-10-11','current','catalog_pointer_repair_views_20261011.sql','Candidates and documented repair versions are distinct; known damage retained'),
 ('raw_duck','atomic_unit_members_current','view','provenance','One row per old package member, original unit/parent/relative paths retained; zero physical regrouping','2026-10-11','current','catalog_pointer_repair_views_20261011.sql','Native boundaries remain unconfirmed where historical detection was incomplete'),
 ('raw_duck','casevault_placement_current','view','placement','Original 606 placement facts with current destination and locator readback; no home replacement inferred','2026-10-11','current','catalog_pointer_repair_views_20261011.sql','Old destination rows remain immutable'),
 ('raw_duck','catalog_pointer_payloads','table','provenance','Versioned old-key/size to recorded content-signature links; hashes do not establish usable contents or equivalent native units','2026-10-11','current','catalog_pointer_repair_aliases_20261011.sql','catalog-pointer-repair-20261011-v4'),
 ('raw_duck','catalog_recovery_links','table','provenance','103 damaged placements and 43 documented replacement versions; 60 historical unresolved cases; exact current-version links required','2026-10-11','current','retained damage and repair receipts','Historical checks; no source changes or new body validation'),
 ('raw_duck','superindex_source_current','view','inventory','Current whole-estate inventory with version IDs and identity-guarded retained occurrence metadata','2026-10-11','current','catalog_pointer_repair_views_20261011.sql','No vector rebuild or application enrollment performed'),
 ('raw_duck','b2_content','view','provenance','Current MD5/SHA1 content-location candidates; all matching copies retained; no survivor or usability selection','2026-10-11','current','retained bridge plus bucket_objects_current','Older b2_content observations remain in original catalog/published generations; this previously absent runtime view resolves current copies')
ON CONFLICT(object_schema,object_name) DO UPDATE SET
 object_type=excluded.object_type,kind=excluded.kind,covers=excluded.covers,as_of=excluded.as_of,status=excluded.status,
 made_by=excluded.made_by,evidence=excluded.evidence,superseded_by=NULL;

DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='metabase_ro') THEN
 GRANT SELECT ON raw_duck.catalog_pointer_payloads,raw_duck.catalog_recovery_links,raw_duck.catalog_source_integrity_notes,raw_duck.catalog_integrity_note_locators,raw_duck.source_occurrences_current,raw_duck.atomic_unit_members_current,raw_duck.atomic_units_current,raw_duck.casevault_placement_current,raw_duck.superindex_source_current,raw_duck.b2_content,raw_duck.catalog_runtime_availability TO metabase_ro;
 GRANT EXECUTE ON FUNCTION raw_duck.resolve_source_locator(text,bigint) TO metabase_ro;
 END IF; END $$;
COMMIT;
SELECT json_build_object('reader_views_restored',7,'resolver_functions_restored',1,'registry_records_preserved',(SELECT count(*) FROM raw_duck.catalog_registry_history WHERE repair_id='catalog-pointer-repair-20261011-v4'),'source_home_changes',0,'native_membership_changes',0);
