-- Resolve an exact selected provider version to existing finalized package receipts.
-- Inputs: existing source_placement_catalog.sql installation and dedicated writer role.
-- Outputs: read-only API; effects: additive function DDL only, no source or case writes.
-- Choose for workspace lookup; missing placement never prevents context/source reading.
BEGIN;
CREATE OR REPLACE FUNCTION source_placement_api.resolve_source(pin jsonb) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE candidates jsonb;
BEGIN
  IF jsonb_typeof(pin) IS DISTINCT FROM 'object' OR octet_length(pin::text)>16384
     OR pin->>'provider' IS DISTINCT FROM 'b2'
     OR coalesce(pin->>'bucket','')='' OR coalesce(pin->>'key','')=''
     OR coalesce(pin->>'version_id','') IN ('','null')
     OR (SELECT count(*) FROM jsonb_object_keys(pin))<>4 THEN
    RAISE EXCEPTION 'exact provider version required' USING ERRCODE='22023';
  END IF;
  SELECT coalesce(jsonb_agg(candidate ORDER BY unit_id,receipt_id,member_id),'[]'::jsonb)
    INTO candidates FROM (
      SELECT u.unit_id, r.receipt_id, m->>'member_id' AS member_id,
        jsonb_build_object('unit_id',u.unit_id,'revision',u.revision::text,
          'receipt_id',r.receipt_id,'member_id',m->>'member_id') AS candidate
      FROM raw_duck.source_placement_units u
      JOIN raw_duck.source_placement_receipts r ON r.receipt->>'unit_id'=u.unit_id
      CROSS JOIN LATERAL jsonb_array_elements(r.receipt->'members') m
      WHERE u.current_unit->>'identity_verified'='true'
        AND r.receipt->>'content_version'=u.content_version
        AND r.receipt->>'member_revision'=u.member_revision::text
        AND r.receipt->'home'=u.current_unit->'final_home'
        AND r.receipt->'members'=u.current_unit->'final_members'
        AND m->>'verified'='true'
        AND (m->'location'=pin OR EXISTS (
          SELECT 1 FROM jsonb_array_elements(u.current_unit->'members') received
          WHERE received->>'member_id'=m->>'member_id' AND received->'source'=pin))
      ORDER BY u.unit_id,r.receipt_id,m->>'member_id' LIMIT 33
    ) matched;
  RETURN jsonb_build_object('candidates',candidates,'truncated',jsonb_array_length(candidates)>32);
END $$;
REVOKE ALL ON FUNCTION source_placement_api.resolve_source(jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION source_placement_api.resolve_source(jsonb) TO source_placement_writer;
COMMIT;
