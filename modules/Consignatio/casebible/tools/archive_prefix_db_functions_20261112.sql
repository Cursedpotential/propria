-- archive_prefix_db_functions_20261112.sql - re-point the live casebible catalog API functions from the B2 prefix
-- consignatio/ to archive/ (owner 2026-11-12 10:54 EST: "archive = consignatio"; 12:48 "finish the re-point").
-- Inputs: the live definitions read with pg_get_functiondef on 2026-11-12 (rollback file beside this one).
-- Outputs: five CREATE OR REPLACE FUNCTION statements; owners and grants are unchanged (CREATE OR REPLACE keeps them).
-- Effects: DDL only. Registration functions admit archive/ keys only; validate/read accept a stored package's
--   legacy consignatio/ root so packages registered before the rename still read back.
-- Applied by archive_prefix_db_functions_20261112_apply.py in one transaction with readback and test calls.
-- Byline: Claude Code · Opus 5.5 · 2026-11-12
BEGIN;

-- source_occurrence_api.validate_ai_context_package
CREATE OR REPLACE FUNCTION source_occurrence_api.validate_ai_context_package(payload text, expected_sha text)
 RETURNS jsonb
 LANGUAGE plpgsql
 IMMUTABLE
 SET search_path TO 'pg_catalog'
AS $function$
DECLARE b jsonb; m jsonb; root text; names text[] := '{}'; n integer; total bigint:=0;
BEGIN
  IF payload IS NULL OR octet_length(payload)>262144 OR expected_sha IS NULL
    OR expected_sha !~ '^[0-9a-f]{64}$' OR encode(sha256(convert_to(payload,'UTF8')),'hex')<>expected_sha THEN
    RAISE EXCEPTION 'exact bounded native package payload/hash required' USING ERRCODE='22023';
  END IF;
  b:=payload::jsonb;
  IF jsonb_typeof(b) IS DISTINCT FROM 'object' OR b->>'contract' IS DISTINCT FROM 'ai-context-catalog/v1'
    OR (SELECT count(*) FROM jsonb_object_keys(b))<>13
    OR EXISTS(SELECT 1 FROM jsonb_object_keys(b) k WHERE k NOT IN
      ('contract','operation','source_ref','provider_version_id','source_version_id','source_format','package_ref','original_sha256','manifest_ref','manifest_sha256','receipt_ref','receipt_sha256','members'))
    OR b->>'operation' IS DISTINCT FROM 'context-'||(b->>'manifest_sha256')
    OR b->>'operation' !~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$'
    OR b->>'source_ref' IS NULL OR b->>'source_ref' !~ '^b2://salem-data/[^[:cntrl:]]+$'
    OR octet_length(b->>'source_ref')>16384
    OR b->>'provider_version_id' IS NULL OR octet_length(b->>'provider_version_id') NOT BETWEEN 1 AND 2048
    OR b->>'provider_version_id' ~ '[[:cntrl:]]' OR b->>'provider_version_id'='null'
    OR b->>'source_version_id' IS NULL OR octet_length(b->>'source_version_id') NOT BETWEEN 1 AND 256
    OR b->>'source_version_id' ~ '[[:cntrl:]]'
    OR b->>'source_format' IS NULL OR b->>'source_format' !~ '^[a-z][a-z0-9_]{0,63}$'
    OR b->>'package_ref' IS NULL OR octet_length(b->>'package_ref')>16384 OR b->>'package_ref' ~ '[[:cntrl:]]'
    OR b->>'original_sha256' IS NULL OR b->>'original_sha256' !~ '^[0-9a-f]{64}$'
    OR b->>'manifest_sha256' IS NULL OR b->>'manifest_sha256' !~ '^[0-9a-f]{64}$'
    OR b->>'receipt_sha256' IS NULL OR b->>'receipt_sha256' !~ '^[0-9a-f]{64}$'
    OR b->>'receipt_ref' IS NULL OR b->>'receipt_ref' !~ '^file:///[^?#[:cntrl:]]+$'
    OR octet_length(b->>'receipt_ref')>4096
    OR jsonb_typeof(b->'members') IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'native package root metadata invalid' USING ERRCODE='22023';
  END IF;
  -- A stored payload keeps the root it was registered under (consignatio/ before 2026-11-12, archive/ after);
  -- register_ai_context_package admits archive/ only.
  root:=CASE WHEN b->>'manifest_ref' LIKE 'b2://salem-data/consignatio/%' THEN 'consignatio/casevault/KnowledgeBase/ai-chats/_Incoming/context-' ELSE 'archive/casevault/KnowledgeBase/ai-chats/_Incoming/context-' END||(b->>'manifest_sha256')||'/';
  n:=jsonb_array_length(b->'members');
  IF n<4 OR n>65 THEN RAISE EXCEPTION 'native package member ceiling exceeded' USING ERRCODE='22023'; END IF;
  FOR m IN SELECT value FROM jsonb_array_elements(b->'members') LOOP
    IF jsonb_typeof(m) IS DISTINCT FROM 'object' OR (SELECT count(*) FROM jsonb_object_keys(m))<>6
      OR EXISTS(SELECT 1 FROM jsonb_object_keys(m) k WHERE k NOT IN ('path','source_ref','object_ref','version_id','sha256','bytes'))
      OR m->>'path' IS NULL OR octet_length(m->>'path') NOT BETWEEN 1 AND 2048
      OR m->>'path' ~ '(^/|/$|//|(^|/)\.{1,2}(/|$)|[[:cntrl:]])' OR strpos(m->>'path',chr(92))>0
      OR m->>'path'=ANY(names) OR m->>'source_ref' IS NULL
      OR octet_length(m->>'source_ref')>16384 OR m->>'source_ref' ~ '[[:cntrl:]]'
      OR (m->>'source_ref'='' AND m->>'path'<>'package-manifest.json')
      OR (m->>'source_ref'<>'' AND m->>'source_ref' !~ '^(file:///|b2://salem-data/)')
      OR m->>'object_ref' IS NULL OR octet_length(m->>'object_ref')>16384
      OR m->>'object_ref' !~ '^b2://salem-data/[^?#]+\?versionId=[^&#?=]+$'
      OR m->>'version_id' IS NULL OR octet_length(m->>'version_id') NOT BETWEEN 1 AND 2048
      OR m->>'version_id' ~ '[[:cntrl:]]' OR m->>'version_id'='null'
      OR m->>'sha256' IS NULL OR m->>'sha256' !~ '^[0-9a-f]{64}$'
      OR jsonb_typeof(m->'bytes') IS DISTINCT FROM 'number' OR m->>'bytes' !~ '^[0-9]+$'
      OR (m->>'bytes')::bigint NOT BETWEEN 1 AND 33554432 THEN
      RAISE EXCEPTION 'native package member identity invalid' USING ERRCODE='22023';
    END IF;
    IF source_occurrence_api.decode_component(split_part(substr(m->>'object_ref',length('b2://salem-data/')+1),'?',1),false)
         IS DISTINCT FROM root||(m->>'path')
      OR source_occurrence_api.decode_component(split_part(m->>'object_ref','?versionId=',2),true) IS DISTINCT FROM m->>'version_id' THEN
      RAISE EXCEPTION 'native package key/version URI mismatch' USING ERRCODE='22023';
    END IF;
    IF m->>'path'='package-manifest.json' AND (m->>'sha256' IS DISTINCT FROM b->>'manifest_sha256'
        OR m->>'object_ref' IS DISTINCT FROM b->>'manifest_ref') THEN
      RAISE EXCEPTION 'native manifest pin mismatch' USING ERRCODE='22023';
    END IF;
    IF m->>'path' IN ('original.md','original.json') AND m->>'sha256' IS DISTINCT FROM b->>'original_sha256' THEN
      RAISE EXCEPTION 'native original pin mismatch' USING ERRCODE='22023';
    END IF;
    names:=array_append(names,m->>'path'); total:=total+(m->>'bytes')::bigint;
  END LOOP;
  IF NOT (ARRAY['prepared.json','work_products.json','package-manifest.json'] <@ names)
    OR (('original.md'=ANY(names))::integer+('original.json'=ANY(names))::integer)<>1
    OR total>134479872 THEN RAISE EXCEPTION 'native package incomplete or oversized' USING ERRCODE='22023'; END IF;
  RETURN b;
END $function$
;

-- source_occurrence_api.read_ai_context_package
CREATE OR REPLACE FUNCTION source_occurrence_api.read_ai_context_package(operation text, payload_sha256 text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $function$
DECLARE b jsonb; m jsonb; manifest si.si_source_occurrences%ROWTYPE;
        r si.si_source_occurrences%ROWTYPE; u si.si_atomic_units%ROWTYPE;
        p si.si_casevault_placement%ROWTYPE; root text; uid bigint; total bigint:=0; n integer; object_key text;
        expected_metadata jsonb; content_manifest text;
BEGIN
  IF operation IS NULL OR operation !~ '^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$'
    OR payload_sha256 IS NULL OR payload_sha256 !~ '^[0-9a-f]{64}$' THEN
    RAISE EXCEPTION 'native package operation/hash required' USING ERRCODE='22023';
  END IF;
  SELECT s.* INTO STRICT manifest FROM si.si_source_occurrences s
    WHERE s.source='b2/salem-data' AND s.path='package-manifest.json'
      AND s.metadata->>'schema'='ai-context-catalog/v1' AND s.metadata->>'operation'=operation
      AND s.metadata->>'catalog_payload_sha256'=payload_sha256;
  b:=source_occurrence_api.validate_ai_context_package(manifest.metadata->>'catalog_payload_text',payload_sha256);
  IF b->>'operation' IS DISTINCT FROM operation THEN RAISE EXCEPTION 'stored operation differs' USING ERRCODE='23505'; END IF;
  -- Stored packages keep the root they were registered under: legacy consignatio/ or archive/.
  root:=CASE WHEN b->>'manifest_ref' LIKE 'b2://salem-data/consignatio/%' THEN 'consignatio/casevault/KnowledgeBase/ai-chats/_Incoming/context-' ELSE 'archive/casevault/KnowledgeBase/ai-chats/_Incoming/context-' END||(b->>'manifest_sha256')||'/';
  n:=jsonb_array_length(b->'members'); uid:=(manifest.metadata->>'unit_id')::bigint;
  SELECT encode(sha256(convert_to(jsonb_agg(jsonb_build_array(value->>'sha256',(value->>'bytes')::bigint)
    ORDER BY value->>'sha256',(value->>'bytes')::bigint)::text,'UTF8')),'hex') INTO content_manifest FROM jsonb_array_elements(b->'members');
  SELECT a.* INTO STRICT u FROM si.si_atomic_units a WHERE a.unit_id=uid;
  IF u.unit_type IS DISTINCT FROM 'ai_context_package' OR u.source IS DISTINCT FROM 'b2/salem-data'
    OR u.export_root IS DISTINCT FROM b->>'source_ref' OR u.service IS DISTINCT FROM 'ai-context'
    OR u.unit_root IS DISTINCT FROM root OR u.member_count IS DISTINCT FROM n::bigint
    OR u.member_manifest IS DISTINCT FROM payload_sha256 OR u.content_manifest IS DISTINCT FROM content_manifest
    OR u.members_without_sha1 IS DISTINCT FROM n::bigint OR u.parent_unit_id IS NOT NULL THEN
    RAISE EXCEPTION 'stored atomic unit differs' USING ERRCODE='23505';
  END IF;
  IF (SELECT count(*) FROM si.si_source_occurrences s WHERE s.source='b2/salem-data' AND s.scope=root)<>n
    OR (SELECT count(*) FROM si.si_atomic_unit_members a WHERE a.unit_id=uid)<>n
    OR (SELECT count(*) FROM si.si_casevault_placement x WHERE x.plan_id='ai-context/'||operation)<>n THEN
    RAISE EXCEPTION 'stored package member count differs' USING ERRCODE='23505';
  END IF;
  FOR m IN SELECT value FROM jsonb_array_elements(b->'members') LOOP
    object_key:=root||(m->>'path'); total:=total+(m->>'bytes')::bigint;
    expected_metadata:=jsonb_build_object('schema','ai-context-catalog/v1','operation',operation,'catalog_payload_sha256',payload_sha256,
      'unit_id',uid,'member',m,'source_ref',b->>'source_ref','provider_version_id',b->>'provider_version_id',
      'source_version_id',b->>'source_version_id','source_format',b->>'source_format','package_ref',b->>'package_ref',
      'original_sha256',b->>'original_sha256','manifest_ref',b->>'manifest_ref','manifest_sha256',b->>'manifest_sha256',
      'receipt_ref',b->>'receipt_ref','receipt_sha256',b->>'receipt_sha256','source_date_status','unknown');
    IF m->>'path'='package-manifest.json' THEN expected_metadata:=expected_metadata||jsonb_build_object('catalog_payload_text',manifest.metadata->>'catalog_payload_text'); END IF;
    SELECT s.* INTO STRICT r FROM si.si_source_occurrences s WHERE s.source='b2/salem-data'
      AND s.scope=root AND s.path=m->>'path' AND s.source_id=m->>'version_id';
    IF r.size IS DISTINCT FROM (m->>'bytes')::bigint OR r.native_hash_kind IS DISTINCT FROM 'sha256'
      OR r.native_hash IS DISTINCT FROM m->>'sha256' OR r.disposition IS DISTINCT FROM 'copied'
      OR r.b2_key IS DISTINCT FROM object_key OR r.modtime IS NOT NULL OR r.md5 IS NOT NULL
      OR r.matched_origin IS NOT NULL OR r.integrity_status IS NOT NULL OR r.integrity_reason IS NOT NULL
      OR r.metadata IS DISTINCT FROM expected_metadata THEN
      RAISE EXCEPTION 'stored native occurrence differs' USING ERRCODE='23505';
    END IF;
    IF (SELECT count(*) FROM si.si_atomic_unit_members a WHERE a.unit_id=uid AND a.key=object_key)<>1 THEN
      RAISE EXCEPTION 'stored atomic membership differs' USING ERRCODE='23505';
    END IF;
    SELECT x.* INTO STRICT p FROM si.si_casevault_placement x WHERE x.plan_id='ai-context/'||operation AND x.dst_key=object_key;
    IF p.src_key IS DISTINCT FROM coalesce(nullif(m->>'source_ref',''),b->>'source_ref')
      OR p.src_size IS DISTINCT FROM (m->>'bytes')::bigint OR p.dst_size IS DISTINCT FROM (m->>'bytes')::bigint
      OR p.src_sha1 IS NOT NULL OR p.dst_sha1 IS NOT NULL OR p.status IS DISTINCT FROM 'verified'
      OR p.method IS DISTINCT FROM 'go_context_package' OR p.proof_level IS DISTINCT FROM 'sha256_exact_version_readback'
      OR p.placed_at IS NULL OR p.verified_at IS NULL THEN
      RAISE EXCEPTION 'stored native placement differs' USING ERRCODE='23505';
    END IF;
  END LOOP;
  IF u.total_bytes IS DISTINCT FROM total::numeric THEN RAISE EXCEPTION 'stored native byte total differs' USING ERRCODE='23505'; END IF;
  RETURN b;
END $function$
;

-- source_occurrence_api.register_ai_context_package
CREATE OR REPLACE FUNCTION source_occurrence_api.register_ai_context_package(payload text, payload_sha256 text)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $function$
DECLARE b jsonb; m jsonb; root text; uid bigint; op text; n integer; total bigint;
        object_key text; metadata jsonb; stamp timestamptz:=clock_timestamp(); content_manifest text;
BEGIN
  b:=source_occurrence_api.validate_ai_context_package(payload,payload_sha256);
  op:=b->>'operation'; n:=jsonb_array_length(b->'members');
  root:='archive/casevault/KnowledgeBase/ai-chats/_Incoming/context-'||(b->>'manifest_sha256')||'/';
  -- New packages are placed under archive/ only (the consignatio prefix was renamed archive on 2026-11-12).
  IF b->>'manifest_ref' NOT LIKE 'b2://salem-data/'||root||'%' THEN
    RAISE EXCEPTION 'new native packages are registered under archive/ only' USING ERRCODE='22023';
  END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended('ai-context-package/'||op,0));
  IF EXISTS(SELECT 1 FROM si.si_source_occurrences s WHERE s.source='b2/salem-data'
    AND s.metadata->>'schema'='ai-context-catalog/v1' AND s.metadata->>'operation'=op) THEN
    IF EXISTS(SELECT 1 FROM si.si_source_occurrences s WHERE s.source='b2/salem-data'
      AND s.metadata->>'schema'='ai-context-catalog/v1' AND s.metadata->>'operation'=op
      AND s.metadata->>'catalog_payload_sha256' IS DISTINCT FROM payload_sha256) THEN
      RAISE EXCEPTION 'native operation already has different immutable metadata' USING ERRCODE='23505';
    END IF;
    IF source_occurrence_api.read_ai_context_package(op,payload_sha256) IS DISTINCT FROM b THEN
      RAISE EXCEPTION 'native replay differs' USING ERRCODE='23505';
    END IF;
    RETURN n;
  END IF;
  LOCK TABLE si.si_atomic_units IN SHARE ROW EXCLUSIVE MODE;
  IF EXISTS(SELECT 1 FROM si.si_atomic_units a WHERE a.source='b2/salem-data' AND a.unit_root=root)
    OR EXISTS(SELECT 1 FROM si.si_source_occurrences s WHERE s.source='b2/salem-data' AND s.scope=root) THEN
    RAISE EXCEPTION 'native unit root already exists outside this operation' USING ERRCODE='23505';
  END IF;
  SELECT coalesce(max(a.unit_id),0)+1 INTO uid FROM si.si_atomic_units a;
  SELECT sum((value->>'bytes')::bigint) INTO total FROM jsonb_array_elements(b->'members');
  SELECT encode(sha256(convert_to(jsonb_agg(jsonb_build_array(value->>'sha256',(value->>'bytes')::bigint)
    ORDER BY value->>'sha256',(value->>'bytes')::bigint)::text,'UTF8')),'hex') INTO content_manifest FROM jsonb_array_elements(b->'members');
  INSERT INTO si.si_atomic_units(unit_id,unit_type,source,export_root,service,unit_root,member_count,total_bytes,member_manifest,content_manifest,members_without_sha1)
    VALUES(uid,'ai_context_package','b2/salem-data',b->>'source_ref','ai-context',root,n,total,payload_sha256,content_manifest,n);
  FOR m IN SELECT value FROM jsonb_array_elements(b->'members') LOOP
    object_key:=root||(m->>'path');
    metadata:=jsonb_build_object('schema','ai-context-catalog/v1','operation',op,'catalog_payload_sha256',payload_sha256,
      'unit_id',uid,'member',m,'source_ref',b->>'source_ref','provider_version_id',b->>'provider_version_id',
      'source_version_id',b->>'source_version_id','source_format',b->>'source_format','package_ref',b->>'package_ref',
      'original_sha256',b->>'original_sha256','manifest_ref',b->>'manifest_ref','manifest_sha256',b->>'manifest_sha256',
      'receipt_ref',b->>'receipt_ref','receipt_sha256',b->>'receipt_sha256','source_date_status','unknown');
    IF m->>'path'='package-manifest.json' THEN metadata:=metadata||jsonb_build_object('catalog_payload_text',payload); END IF;
    INSERT INTO si.si_source_occurrences(source,scope,path,source_id,size,native_hash_kind,native_hash,disposition,b2_key,metadata)
      VALUES('b2/salem-data',root,m->>'path',m->>'version_id',(m->>'bytes')::bigint,'sha256',m->>'sha256','copied',object_key,metadata);
    INSERT INTO si.si_atomic_unit_members(unit_id,key) VALUES(uid,object_key);
    INSERT INTO si.si_casevault_placement(plan_id,src_key,dst_key,src_size,dst_size,status,method,placed_at,proof_level,verified_at)
      VALUES('ai-context/'||op,coalesce(nullif(m->>'source_ref',''),b->>'source_ref'),object_key,(m->>'bytes')::bigint,(m->>'bytes')::bigint,
        'verified','go_context_package',stamp,'sha256_exact_version_readback',stamp);
  END LOOP;
  PERFORM source_occurrence_api.read_ai_context_package(op,payload_sha256);
  RETURN n;
END $function$
;

-- source_occurrence_api.register_ai_workproduct
CREATE OR REPLACE FUNCTION source_occurrence_api.register_ai_workproduct(payload text, expected_sha text)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $function$
DECLARE b jsonb; request jsonb; rows jsonb; r jsonb; m jsonb; sealed jsonb; existing si.si_source_occurrences%ROWTYPE;
        op text; key text; object_ref text; encoded_path text; encoded_version text; n integer; total bigint:=0;
        names text[]:='{}'; root_provenance text; root_manifest text; root_unit text;
BEGIN
  IF payload IS NULL OR octet_length(payload)>262144 OR expected_sha IS NULL OR expected_sha !~ '^[0-9a-f]{64}$'
     OR encode(sha256(convert_to(payload,'UTF8')),'hex')<>expected_sha THEN
    RAISE EXCEPTION 'bounded canonical payload pin required' USING ERRCODE='22023';
  END IF;
  b:=payload::jsonb; request:=b->'request'; rows:=b->'rows'; op:=request->>'operation';
  IF jsonb_typeof(b) IS DISTINCT FROM 'object' OR b->>'schema' IS DISTINCT FROM 'ai-workproduct-source-occurrences/v1'
     OR jsonb_typeof(request) IS DISTINCT FROM 'object' OR jsonb_typeof(rows) IS DISTINCT FROM 'array'
     OR op IS NULL OR op !~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$'
     OR request->>'readback_sha256' IS NULL OR request->>'readback_sha256' !~ '^[0-9a-f]{64}$'
     OR request->>'readback_ref' IS NULL OR request->>'metadata_ref' IS NULL
     OR request->>'readback_ref'=request->>'metadata_ref' THEN
    RAISE EXCEPTION 'invalid batch roots' USING ERRCODE='22023';
  END IF;
  n:=jsonb_array_length(rows);
  IF (SELECT count(*) FROM jsonb_object_keys(b))<>3 OR (SELECT count(*) FROM jsonb_object_keys(request))<>4
    OR EXISTS(SELECT 1 FROM jsonb_object_keys(b) k WHERE k NOT IN ('schema','request','rows'))
    OR EXISTS(SELECT 1 FROM jsonb_object_keys(request) k WHERE k NOT IN ('operation','readback_ref','readback_sha256','metadata_ref'))
    OR request->>'metadata_ref' !~ '^file:///[^?#[:cntrl:]]+$' OR octet_length(request->>'metadata_ref')>4096 THEN
    RAISE EXCEPTION 'unexpected batch request fields' USING ERRCODE='22023';
  END IF;
  IF n<1 OR n>16 THEN RAISE EXCEPTION 'batch count ceiling exceeded' USING ERRCODE='22023'; END IF;
  -- Serialize equal operations, while PK conflict handling serializes competing source identities.
  PERFORM pg_advisory_xact_lock(hashtextextended('ai-workproduct/'||op,0));
  IF EXISTS(SELECT 1 FROM si.si_source_occurrences s WHERE s.source='local/F-Downloads'
    AND s.scope='F:/Users/matts/Downloads' AND s.metadata->>'operation'=op
    AND (s.metadata->>'catalog_batch_sha256' IS DISTINCT FROM expected_sha)) THEN
    RAISE EXCEPTION 'existing operation pin differs' USING ERRCODE='23505';
  END IF;
  FOR r IN SELECT value FROM jsonb_array_elements(rows) LOOP
    m:=r->'metadata'; key:=r->>'b2_key'; object_ref:=m->>'object_ref';
    IF jsonb_typeof(r)<>'object' OR jsonb_typeof(m)<>'object'
      OR r->>'source' IS DISTINCT FROM 'local/F-Downloads' OR r->>'scope' IS DISTINCT FROM 'F:/Users/matts/Downloads'
      OR r->>'source_id' IS DISTINCT FROM '' OR r->>'disposition' IS DISTINCT FROM 'copied'
      OR r->>'path' IS NULL OR octet_length(r->>'path')>255 OR r->>'path' !~* '^[^/\\[:cntrl:]]+\.md$'
      OR r->>'path' IN ('.','..') OR r->>'path'=ANY(names)
      OR jsonb_typeof(r->'size') IS DISTINCT FROM 'number' OR (r->>'size') !~ '^[0-9]+$'
      OR (r->>'size')::bigint<1 OR (r->>'size')::bigint>1048576
      OR m->>'schema' IS DISTINCT FROM 'ai-workproduct-source-occurrences/v1' OR m->>'operation' IS DISTINCT FROM op
      OR m ? 'catalog_batch_sha256' OR m->>'source_unit' IS NULL
      OR m->>'source_unit' !~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$'
      OR key IS DISTINCT FROM 'archive/casevault/KnowledgeBase/ai-chats/_derived/misc/'||(m->>'source_unit')||'/'||(r->>'path')
      OR replace(m->>'original_path',chr(92),'/') IS DISTINCT FROM 'F:/Users/matts/Downloads/'||(r->>'path')
      OR m->>'event_date_status' IS DISTINCT FROM 'unknown'
      OR m->'original_unchanged_size_mtime' IS DISTINCT FROM 'true'::jsonb
      OR jsonb_typeof(m->'observed_mtime_ns') IS DISTINCT FROM 'number' OR m->>'observed_mtime_ns' !~ '^[0-9]+$'
      OR (m->>'observed_mtime_ns')::bigint<0 OR m->>'provider' IS NULL OR octet_length(m->>'provider') NOT BETWEEN 1 AND 64
      OR m->>'transport_observed_at' IS NULL OR m->>'transport_observed_at' !~ '^\d{4}-\d{2}-\d{2}T'
      OR m->>'transport_server_path' IS NULL OR octet_length(m->>'transport_server_path') NOT BETWEEN 1 AND 4096
      OR m->>'readback_ref' IS DISTINCT FROM request->>'readback_ref'
      OR m->>'readback_sha256' IS DISTINCT FROM request->>'readback_sha256'
      OR m->>'version_id' IS NULL OR octet_length(m->>'version_id') NOT BETWEEN 1 AND 2048 OR m->>'version_id'='null'
      OR m->>'version_id' ~ '[[:cntrl:]]' THEN
      RAISE EXCEPTION 'fixed occurrence identity or provenance invalid' USING ERRCODE='22023';
    END IF;
    -- Reject extra writable fields so this API cannot smuggle provider hashes, dates or inventory semantics.
    IF (SELECT count(*) FROM jsonb_object_keys(r))<>8 OR EXISTS(SELECT 1 FROM jsonb_object_keys(r) k WHERE k NOT IN ('source','scope','path','source_id','size','disposition','b2_key','metadata'))
      OR (SELECT count(*) FROM jsonb_object_keys(m))<>20
      OR EXISTS(SELECT 1 FROM jsonb_object_keys(m) k WHERE k NOT IN ('schema','operation','original_path','observed_mtime_ns',
        'transport_observed_at','original_unchanged_size_mtime','event_date_status','provider','source_unit','source_ref',
        'transport_server_path','provenance_ref','provenance_sha256','placement_manifest_ref','placement_manifest_sha256',
        'readback_ref','readback_sha256','object_ref','version_id','sha256')) THEN RAISE EXCEPTION 'unexpected occurrence fields' USING ERRCODE='22023'; END IF;
    PERFORM (m->>'transport_observed_at')::timestamptz;
    FOREACH root_provenance IN ARRAY ARRAY['source_ref','provenance_ref','placement_manifest_ref','readback_ref'] LOOP
      IF m->>root_provenance IS NULL OR octet_length(m->>root_provenance)>4096
        OR m->>root_provenance !~ '^file:///[^?#[:cntrl:]]+$' THEN RAISE EXCEPTION 'mounted root reference required' USING ERRCODE='22023'; END IF;
    END LOOP;
    FOREACH root_provenance IN ARRAY ARRAY['sha256','provenance_sha256','placement_manifest_sha256','readback_sha256'] LOOP
      IF m->>root_provenance IS NULL OR m->>root_provenance !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'root hash required' USING ERRCODE='22023'; END IF;
    END LOOP;
    IF object_ref IS NULL OR octet_length(object_ref)>16384 OR object_ref !~ '^b2://salem-data/[^?#]+\?versionId=[^&#?=]+$' THEN
      RAISE EXCEPTION 'exact retained object reference required' USING ERRCODE='22023';
    END IF;
    encoded_path:=split_part(substr(object_ref,length('b2://salem-data/')+1),'?',1);
    encoded_version:=split_part(object_ref,'?versionId=',2);
    IF source_occurrence_api.decode_component(encoded_path,false)<>key
      OR source_occurrence_api.decode_component(encoded_version,true)<>m->>'version_id' THEN
      RAISE EXCEPTION 'object key or retained version differs' USING ERRCODE='22023';
    END IF;
    IF root_manifest IS NULL THEN root_manifest:=m->>'placement_manifest_ref'; root_unit:=m->>'source_unit'; END IF;
    IF m->>'placement_manifest_ref'<>root_manifest OR m->>'source_unit'<>root_unit
      OR m->>'placement_manifest_sha256' IS DISTINCT FROM rows->0->'metadata'->>'placement_manifest_sha256'
      OR m->>'provenance_ref' IS DISTINCT FROM rows->0->'metadata'->>'provenance_ref'
      OR m->>'provenance_sha256' IS DISTINCT FROM rows->0->'metadata'->>'provenance_sha256' THEN
      RAISE EXCEPTION 'whole batch root provenance differs' USING ERRCODE='22023';
    END IF;
    names:=array_append(names,r->>'path'); total:=total+(r->>'size')::bigint;
    IF total>16777216 THEN RAISE EXCEPTION 'batch bytes ceiling exceeded' USING ERRCODE='22023'; END IF;
    sealed:=m||jsonb_build_object('catalog_batch_sha256',expected_sha);
    INSERT INTO si.si_source_occurrences(source,scope,path,source_id,size,disposition,b2_key,metadata)
      VALUES('local/F-Downloads','F:/Users/matts/Downloads',r->>'path','',(r->>'size')::bigint,'copied',key,sealed)
      ON CONFLICT(source,scope,path,source_id) DO NOTHING;
    SELECT * INTO STRICT existing FROM si.si_source_occurrences s WHERE s.source='local/F-Downloads'
      AND s.scope='F:/Users/matts/Downloads' AND s.path=r->>'path' AND s.source_id='';
    IF existing.size<>(r->>'size')::bigint OR existing.disposition<>'copied' OR existing.b2_key IS DISTINCT FROM key
      OR existing.metadata IS DISTINCT FROM sealed OR existing.modtime IS NOT NULL OR existing.native_hash_kind IS NOT NULL
      OR existing.native_hash IS NOT NULL OR existing.md5 IS NOT NULL OR existing.matched_origin IS NOT NULL
      OR existing.integrity_status IS NOT NULL OR existing.integrity_reason IS NOT NULL THEN
      RAISE EXCEPTION 'existing occurrence differs; nothing replaced' USING ERRCODE='23505';
    END IF;
  END LOOP;
  IF (SELECT count(*) FROM si.si_source_occurrences s WHERE s.source='local/F-Downloads' AND s.scope='F:/Users/matts/Downloads'
    AND s.metadata->>'operation'=op)<>n THEN RAISE EXCEPTION 'operation row count differs' USING ERRCODE='23505'; END IF;
  RETURN n;
END $function$
;

-- library_catalog.register_toolkit_working
CREATE OR REPLACE FUNCTION library_catalog.register_toolkit_working(p_payload text, p_sha256 text)
 RETURNS text
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog', 'library_catalog'
AS $function$
DECLARE
 b jsonb; req jsonb; item jsonb; place jsonb; old library_catalog.toolkit_working_operation%ROWTYPE;
 op text; k text; v text; occurrence_meta jsonb;
BEGIN
 IF octet_length(p_payload)>2097152 OR p_sha256 !~ '^[0-9a-f]{64}$' OR
    encode(sha256(convert_to(p_payload,'UTF8')),'hex') IS DISTINCT FROM p_sha256 THEN
  RAISE EXCEPTION 'working metadata hash/size admission failed';
 END IF;
 b:=p_payload::jsonb; req:=b->'request'; op:=req->>'operation_id';
 IF EXISTS (SELECT 1 FROM jsonb_object_keys(b) f WHERE f NOT IN ('schema','request','objects')) OR
    EXISTS (SELECT 1 FROM jsonb_object_keys(req) f WHERE f NOT IN
     ('operation_id','receipt_ref','receipt_sha256','manifest_ref','manifest_sha256','reference_map_ref','reference_map_sha256','expected_objects')) THEN
  RAISE EXCEPTION 'working header excludes source bodies and unknown metadata';
 END IF;
 IF (b->>'schema'='toolkit-working-catalog/v1' AND
     req->>'receipt_sha256'='244061ffa2d62568938de8b8ebd0792fa924a94c7aee3b5c4d868e3c47cf9b84' AND
     req->>'manifest_sha256'='3f5a219804149b1e3175ffe048887723c2de233789a50860b7cfbf4d781f1ce4' AND
     req->>'reference_map_sha256'='6801dcf9fc4d11d812b000180066f941b167471a1dd7e5a2bbdd3010d71232e3' AND
     req->>'expected_objects'='443' AND op ~ '^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$' AND
     jsonb_typeof(b->'objects')='array') IS NOT TRUE THEN
  RAISE EXCEPTION 'working approved evidence admission failed';
 END IF;
 IF jsonb_array_length(b->'objects')<>443 OR
    (SELECT count(DISTINCT x->'placement'->>'object_key') FROM jsonb_array_elements(b->'objects') x)<>443 THEN
  RAISE EXCEPTION 'working object count/identity admission failed';
 END IF;
 IF (req->>'receipt_ref' LIKE 'file://%' AND length(req->>'receipt_ref')<=4096 AND
     req->>'manifest_ref' LIKE 'file://%' AND length(req->>'manifest_ref')<=4096 AND
     req->>'reference_map_ref' LIKE 'file://%' AND length(req->>'reference_map_ref')<=4096 AND
     req->>'receipt_ref'<>req->>'manifest_ref' AND req->>'receipt_ref'<>req->>'reference_map_ref' AND
     req->>'manifest_ref'<>req->>'reference_map_ref') IS NOT TRUE THEN
  RAISE EXCEPTION 'working metadata locator admission failed';
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('family-court-library:'||op,0));
 SELECT * INTO old FROM library_catalog.toolkit_working_operation WHERE operation_id=op;
 IF FOUND THEN
  IF old.metadata_sha256 IS DISTINCT FROM p_sha256 OR old.payload IS DISTINCT FROM b THEN
   RAISE EXCEPTION 'working operation receipt collision';
  END IF;
 ELSE
  INSERT INTO library_catalog.toolkit_working_operation(operation_id,metadata_sha256,payload) VALUES(op,p_sha256,b);
 END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(b->'objects') LOOP
  place:=item->'placement'; k:=place->>'object_key'; v:=place->>'version_id';
  IF (jsonb_typeof(item)='object' AND jsonb_typeof(place)='object' AND
      octet_length(item::text)<=65536 AND length(k)<=4096 AND
      k LIKE 'archive/casevault/KnowledgeBase/legal/reference-data/%' AND
      k !~ '(^|/)\.\.?(/|$)' AND strpos(k,chr(92))=0 AND
      length(v) BETWEEN 1 AND 1024 AND v ~ '^[A-Za-z0-9_.-]+$' AND v<>'null' AND place->>'latest_version_id'=v AND
      place->>'object_ref' LIKE 'b2://salem-data/%' AND
      right(place->>'object_ref',length('?versionId='||v))='?versionId='||v AND
      library_catalog.toolkit_b2_ref_key(place->>'object_ref')=k AND
      place->>'status'='verified' AND coalesce(place->>'error','')='' AND
      place->>'sha256' ~ '^[0-9a-f]{64}$' AND (place->>'bytes')::bigint BETWEEN 0 AND 268435456 AND
      jsonb_typeof(place->'after_versions')='array' AND (place->'after_versions') ? v AND
      jsonb_typeof(place->'before_versions')='array' AND
      length(place->>'source_ref') BETWEEN 1 AND 4096 AND length(place->>'unit_id') BETWEEN 1 AND 64 AND
      place->>'path'<>'' AND place->>'path' !~ '(^|/)\.\.?(/|$)' AND
      item->>'archive_sha256' ~ '^[0-9a-f]{64}$' AND (item->>'archive_bytes')::bigint BETWEEN 1 AND 8589934592 AND
      length(item->>'logical_source_path') BETWEEN 1 AND 4096 AND length(item->>'link_policy') BETWEEN 1 AND 8192 AND
      item->>'logical_category' IN ('reference-data','benchbooks','case-law') AND length(item->>'resource_role') BETWEEN 1 AND 256) IS NOT TRUE THEN
   RAISE EXCEPTION 'working pinned object/version admission failed';
  END IF;
  IF EXISTS (SELECT 1 FROM jsonb_object_keys(item) f WHERE f NOT IN
      ('placement','archive_sha256','archive_bytes','logical_source_path','logical_category','resource_role','link_policy','reference_records','source_records')) OR
     EXISTS (SELECT 1 FROM jsonb_object_keys(place) f WHERE f NOT IN
      ('unit_id','source_ref','path','object_key','object_ref','version_id','sha256','bytes','before_versions','after_versions','latest_version_id','status','error')) THEN
   RAISE EXCEPTION 'working catalog excludes source bodies and unknown metadata';
  END IF;
  IF EXISTS (SELECT 1 FROM jsonb_array_elements(coalesce(item->'reference_records','[]'::jsonb)||coalesce(item->'source_records','[]'::jsonb)) link
      WHERE (length(link->>'id') BETWEEN 1 AND 4096) IS NOT TRUE OR EXISTS
        (SELECT 1 FROM jsonb_object_keys(link) f WHERE f NOT IN ('id','record_version','sha256','content_hash','citation','source_path','file_path'))) THEN
   RAISE EXCEPTION 'working record provenance admission failed';
  END IF;
  INSERT INTO library_catalog.toolkit_working_object(operation_id,object_key,version_id,payload)
   VALUES(op,k,v,item) ON CONFLICT(operation_id,object_key) DO NOTHING;
  IF NOT EXISTS (SELECT 1 FROM library_catalog.toolkit_working_object o WHERE o.operation_id=op AND o.object_key=k AND o.version_id=v AND o.payload=item) THEN
   RAISE EXCEPTION 'working ledger version collision';
  END IF;
  occurrence_meta:=jsonb_build_object('schema','toolkit-working-catalog/v1','receipt_sha256',req->>'receipt_sha256',
   'receipt_ref',req->>'receipt_ref','manifest_sha256',req->>'manifest_sha256','manifest_ref',req->>'manifest_ref',
   'reference_map_sha256',req->>'reference_map_sha256','reference_map_ref',req->>'reference_map_ref','object',item);
  -- source_id is the pinned provider version, retaining past states across operations instead of overwriting them.
  INSERT INTO si.si_source_occurrences(source,scope,path,source_id,size,native_hash_kind,native_hash,
    disposition,b2_key,matched_origin,metadata,recorded_at,integrity_status,integrity_reason)
   VALUES('family-court-library','b2:salem-data',k,v,(place->>'bytes')::bigint,'sha256',place->>'sha256',
    'verified_working_placement',k,place->>'source_ref',occurrence_meta,clock_timestamp(),
    'transfer_verified','Pinned version/hash read back by placement receipt; substantive integrity not assessed here')
   ON CONFLICT(source,scope,path,source_id) DO NOTHING;
  IF NOT EXISTS (SELECT 1 FROM si.si_source_occurrences s WHERE s.source='family-court-library' AND
     s.scope='b2:salem-data' AND s.path=k AND s.source_id=v AND s.size=(place->>'bytes')::bigint AND
     s.native_hash_kind='sha256' AND s.native_hash=place->>'sha256' AND s.b2_key=k AND
     s.disposition='verified_working_placement' AND s.matched_origin=place->>'source_ref' AND s.metadata=occurrence_meta AND
     s.integrity_status='transfer_verified' AND s.integrity_reason='Pinned version/hash read back by placement receipt; substantive integrity not assessed here') THEN
   RAISE EXCEPTION 'working source occurrence collision';
  END IF;
 END LOOP;
 RETURN p_sha256;
END $function$
;

COMMIT;
