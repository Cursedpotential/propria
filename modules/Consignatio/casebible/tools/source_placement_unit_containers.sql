-- DRAFT - DO NOT APPLY OR DEPLOY. NOT AN ACCEPTED MIGRATION.
-- Parent review rejected this generated SQL: invalid EXECUTE parameter array, unsupported
-- JSONB slicing, ambiguous enrollment identifiers, mixed enrollment/current revision pins,
-- and unverified function/schema privilege safety. Preserve as reference for correction only.
-- No database schema or data has been changed by this draft.
-- Byline: Codex · GPT-6.1 · 2026-10-29; fresh rebuild enrollment overlay for intake-probata-rebuild-20261029.
-- Contract: extends raw_duck with explicit enrollment keyed to existing source_placement_units; no auto backfill.
-- Inputs: DBA-reviewed installation in casebible or confirmed disposable fixture database and existing dedicated writer role.
-- Outputs: execute-only API functions and additive enrollment relations; effects: DDL only; never legacy data copy.
-- Choose for fresh-build classification overlay only; native placement catalog stays unchanged.
BEGIN;
CREATE SCHEMA IF NOT EXISTS raw_duck;
CREATE SCHEMA IF NOT EXISTS source_placement_api;
REVOKE ALL ON SCHEMA source_placement_api FROM PUBLIC;
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='source_placement_writer') THEN
    RAISE EXCEPTION 'DBA must explicitly provision the dedicated nonprivileged source_placement_writer role';
  END IF;
  IF EXISTS(SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='source_placement_writer'
     AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)) THEN
    RAISE EXCEPTION 'placement writer role must remain nonprivileged'; END IF;
END $$;

-- Enrollment overlay: one row per unit_id per rebuild_id. Classification and original unit identity separated.
-- unit_id FK references existing stable identity in source_placement_units; rebuild_id scopes the fresh build.
-- Inputs: explicit enrollment from caller/config; outputs: enrolled row with pinned classification and revision.
-- Effects: insert only; choose explicit enrollment before listing, never auto-import legacy rows.
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_unit_containers (
  rebuild_id text NOT NULL,
  unit_id text NOT NULL REFERENCES raw_duck.source_placement_units(unit_id) ON DELETE RESTRICT,
  semantic_domain text NOT NULL DEFAULT '',
  source_type text NOT NULL DEFAULT '',
  device_id text NOT NULL DEFAULT '',
  account_id text NOT NULL DEFAULT '',
  owner_perspective text NOT NULL DEFAULT '',
  enrolled_revision bigint NOT NULL CHECK(enrolled_revision>0),
  enrolled_member_revision bigint NOT NULL CHECK(enrolled_member_revision>0),
  enrolled_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(rebuild_id, unit_id)
);
CREATE INDEX IF NOT EXISTS source_placement_unit_containers_rebuild_idx
  ON raw_duck.source_placement_unit_containers(rebuild_id);

-- enroll_unit_container: idempotent enrollment with CAS on current revision.
-- Inputs: JSON {rebuild_id, unit_id, semantic_domain?, source_type?, device_id?, account_id?, owner_perspective?, expected_revision, expected_member_revision}
-- Outputs: enrolled row as JSON or conflict if classification changed or revision stale.
-- Effects: insert on first enrollment; exact replay returns same row; changed classification or stale revision conflicts.
-- Choose before any listing; parent wires rebuild_id from caller/config.
CREATE OR REPLACE FUNCTION source_placement_api.enroll_unit_container(payload jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
  rebuild_id text := payload->>'rebuild_id';
  unit_id text := payload->>'unit_id';
  semantic_domain text := coalesce(payload->>'semantic_domain', '');
  source_type text := coalesce(payload->>'source_type', '');
  device_id text := coalesce(payload->>'device_id', '');
  account_id text := coalesce(payload->>'account_id', '');
  owner_perspective text := coalesce(payload->>'owner_perspective', '');
  expected_revision bigint := (payload->>'expected_revision')::bigint;
  expected_member_revision bigint := (payload->>'expected_member_revision')::bigint;
  existing_unit record;
  existing_enrollment record;
  result jsonb;
BEGIN
  -- Validate required fields
  IF rebuild_id = '' OR unit_id = '' THEN
    RAISE EXCEPTION 'rebuild_id and unit_id are required' USING ERRCODE='22023';
  END IF;
  IF expected_revision <= 0 OR expected_member_revision <= 0 THEN
    RAISE EXCEPTION 'expected_revision and expected_member_revision must be positive' USING ERRCODE='22023';
  END IF;

  -- Verify unit exists and revision matches (CAS)
  SELECT * INTO existing_unit
  FROM raw_duck.source_placement_units
  WHERE unit_id = enroll_unit_container.unit_id;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'source placement unit not found' USING ERRCODE='P0002';
  END IF;
  IF existing_unit.revision != expected_revision OR existing_unit.member_revision != expected_member_revision THEN
    RAISE EXCEPTION 'enrollment revision conflict: unit revision or member revision changed' USING ERRCODE='40001';
  END IF;

  -- Check existing enrollment
  SELECT * INTO existing_enrollment
  FROM raw_duck.source_placement_unit_containers
  WHERE rebuild_id = enroll_unit_container.rebuild_id AND unit_id = enroll_unit_container.unit_id;

  IF FOUND THEN
    -- Idempotent replay: exact match returns existing row
    IF existing_enrollment.semantic_domain = semantic_domain
       AND existing_enrollment.source_type = source_type
       AND existing_enrollment.device_id = device_id
       AND existing_enrollment.account_id = account_id
       AND existing_enrollment.owner_perspective = owner_perspective
       AND existing_enrollment.enrolled_revision = expected_revision
       AND existing_enrollment.enrolled_member_revision = expected_member_revision THEN
      result := jsonb_build_object(
        'rebuild_id', existing_enrollment.rebuild_id,
        'unit_id', existing_enrollment.unit_id,
        'semantic_domain', existing_enrollment.semantic_domain,
        'source_type', existing_enrollment.source_type,
        'device_id', existing_enrollment.device_id,
        'account_id', existing_enrollment.account_id,
        'owner_perspective', existing_enrollment.owner_perspective,
        'enrolled_revision', existing_enrollment.enrolled_revision,
        'enrolled_member_revision', existing_enrollment.enrolled_member_revision,
        'enrolled_at', existing_enrollment.enrolled_at
      );
      RETURN result;
    END IF;
    -- Changed classification or stale revision conflicts
    RAISE EXCEPTION 'enrollment conflict: classification changed or stale revision' USING ERRCODE='40001';
  END IF;

  -- Insert new enrollment
  INSERT INTO raw_duck.source_placement_unit_containers(
    rebuild_id, unit_id, semantic_domain, source_type, device_id, account_id, owner_perspective,
    enrolled_revision, enrolled_member_revision
  ) VALUES (
    rebuild_id, unit_id, semantic_domain, source_type, device_id, account_id, owner_perspective,
    expected_revision, expected_member_revision
  );

  SELECT * INTO existing_enrollment
  FROM raw_duck.source_placement_unit_containers
  WHERE rebuild_id = enroll_unit_container.rebuild_id AND unit_id = enroll_unit_container.unit_id;

  result := jsonb_build_object(
    'rebuild_id', existing_enrollment.rebuild_id,
    'unit_id', existing_enrollment.unit_id,
    'semantic_domain', existing_enrollment.semantic_domain,
    'source_type', existing_enrollment.source_type,
    'device_id', existing_enrollment.device_id,
    'account_id', existing_enrollment.account_id,
    'owner_perspective', existing_enrollment.owner_perspective,
    'enrolled_revision', existing_enrollment.enrolled_revision,
    'enrolled_member_revision', existing_enrollment.enrolled_member_revision,
    'enrolled_at', existing_enrollment.enrolled_at
  );
  RETURN result;
END $$;

-- list_unit_containers: categorized bounded deterministic keyset listing with filters.
-- Inputs: JSON {rebuild_id, semantic_domain?, source_type?, device_id?, account_id?, owner_perspective?, after?, limit}
-- Outputs: JSON {rebuild_id, items:[{unit_id, revision, member_revision, content_version, unit_slug,
--   semantic_domain, source_type, device_id, account_id, owner_perspective, placement_state, processing_state}], next_cursor}
-- Effects: read only; choose for workspace listing with exact string filters, never silent widening.
-- placement_state: 'recognized' if current_unit has no final_home, 'placed' if final_home exists.
-- processing_state: always 'unprocessed' (future NEW processor only; old results forbidden).
-- Cursor: base64(std) of unit_id; validate decode; page lookahead >limit only; fail unknown params.
CREATE OR REPLACE FUNCTION source_placement_api.list_unit_containers(payload jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
  rebuild_id text := payload->>'rebuild_id';
  semantic_domain text := coalesce(nullif(payload->>'semantic_domain', ''), '');
  source_type text := coalesce(nullif(payload->>'source_type', ''), '');
  device_id text := coalesce(nullif(payload->>'device_id', ''), '');
  account_id text := coalesce(nullif(payload->>'account_id', ''), '');
  owner_perspective text := coalesce(nullif(payload->>'owner_perspective', ''), '');
  after_cursor text := coalesce(nullif(payload->>'after', ''), '');
  limit_val int := coalesce(nullif(payload->>'limit', '')::int, 50);
  where_clause text := '';
  params text[] := ARRAY[rebuild_id];
  param_idx int := 2;
  after_unit_id text := '';
  items jsonb := '[]'::jsonb;
  next_cursor text := '';
  row record;
  unit_row record;
  placement_state text;
BEGIN
  -- Validate rebuild_id
  IF rebuild_id = '' THEN
    RAISE EXCEPTION 'rebuild_id is required' USING ERRCODE='22023';
  END IF;
  -- Validate limit
  IF limit_val < 1 OR limit_val > 200 THEN
    RAISE EXCEPTION 'limit must be between 1 and 200' USING ERRCODE='22023';
  END IF;
  -- Reject unknown keys (only allow known parameters)
  IF EXISTS (
    SELECT 1 FROM jsonb_object_keys(payload) k(key)
    WHERE k.key NOT IN ('rebuild_id','semantic_domain','source_type','device_id','account_id','owner_perspective','after','limit')
  ) THEN
    RAISE EXCEPTION 'unknown query parameter' USING ERRCODE='22023';
  END IF;

  -- Decode after cursor if provided
  IF after_cursor != '' THEN
    BEGIN
      after_unit_id := encode(decode(after_cursor, 'base64'), 'escape');
    EXCEPTION WHEN OTHERS THEN
      RAISE EXCEPTION 'invalid after cursor' USING ERRCODE='22023';
    END;
  END IF;

  -- Build dynamic WHERE with exact string filters (no silent widening)
  where_clause := 'c.rebuild_id = $1';
  IF semantic_domain != '' THEN
    where_clause := where_clause || ' AND c.semantic_domain = $' || param_idx;
    params := params || semantic_domain;
    param_idx := param_idx + 1;
  END IF;
  IF source_type != '' THEN
    where_clause := where_clause || ' AND c.source_type = $' || param_idx;
    params := params || source_type;
    param_idx := param_idx + 1;
  END IF;
  IF device_id != '' THEN
    where_clause := where_clause || ' AND c.device_id = $' || param_idx;
    params := params || device_id;
    param_idx := param_idx + 1;
  END IF;
  IF account_id != '' THEN
    where_clause := where_clause || ' AND c.account_id = $' || param_idx;
    params := params || account_id;
    param_idx := param_idx + 1;
  END IF;
  IF owner_perspective != '' THEN
    where_clause := where_clause || ' AND c.owner_perspective = $' || param_idx;
    params := params || owner_perspective;
    param_idx := param_idx + 1;
  END IF;
  IF after_unit_id != '' THEN
    where_clause := where_clause || ' AND c.unit_id > $' || param_idx;
    params := params || after_unit_id;
    param_idx := param_idx + 1;
  END IF;

  -- Execute query with lookahead (limit+1)
  FOR row IN EXECUTE format(
    'SELECT c.unit_id, c.semantic_domain, c.source_type, c.device_id, c.account_id, c.owner_perspective, ' ||
    'c.enrolled_revision, c.enrolled_member_revision, u.content_version, u.current_unit ' ||
    'FROM raw_duck.source_placement_unit_containers c ' ||
    'JOIN raw_duck.source_placement_units u ON u.unit_id = c.unit_id ' ||
    'WHERE %s ORDER BY c.unit_id LIMIT %s',
    where_clause, limit_val + 1
  ) USING params LOOP
    -- Determine placement_state from current_unit final_home
    IF row.current_unit ? 'final_home' AND row.current_unit->'final_home' IS NOT NULL THEN
      placement_state := 'placed';
    ELSE
      placement_state := 'recognized';
    END IF;

    items := items || jsonb_build_object(
      'unit_id', row.unit_id,
      'revision', to_jsonb(row.enrolled_revision::text),  -- decimal string for browser safety
      'member_revision', to_jsonb(row.enrolled_member_revision::text),  -- decimal string
      'content_version', row.content_version,
      'unit_slug', row.current_unit->>'unit_slug',
      'semantic_domain', row.semantic_domain,
      'source_type', row.source_type,
      'device_id', row.device_id,
      'account_id', row.account_id,
      'owner_perspective', row.owner_perspective,
      'placement_state', placement_state,
      'processing_state', 'unprocessed'
    );
  END LOOP;

  -- Determine next_cursor: if we got limit+1 rows, encode the last unit_id (the one beyond limit)
  IF jsonb_array_length(items) > limit_val THEN
    -- Remove the extra item
    items := items[0:limit_val];
    -- Get the unit_id of the last returned item for next cursor
    next_cursor := encode((items->(limit_val-1)->>'unit_id')::bytea, 'base64');
  END IF;

  RETURN jsonb_build_object(
    'rebuild_id', rebuild_id,
    'items', items,
    'next_cursor', next_cursor
  );
END $$;

-- Public/app principals cannot mutate tables or helper functions directly.
REVOKE ALL ON TABLE raw_duck.source_placement_unit_containers FROM PUBLIC,source_placement_writer;
REVOKE ALL ON FUNCTION source_placement_api.enroll_unit_container(jsonb), source_placement_api.list_unit_containers(jsonb) FROM PUBLIC;
GRANT USAGE ON SCHEMA source_placement_api TO source_placement_writer;
GRANT EXECUTE ON FUNCTION source_placement_api.enroll_unit_container(jsonb), source_placement_api.list_unit_containers(jsonb) TO source_placement_writer;
COMMIT;
