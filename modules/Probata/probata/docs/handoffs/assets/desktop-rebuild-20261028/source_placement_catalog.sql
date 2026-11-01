-- Byline: Codex · GPT-6.1 · 2026-10-11; frozen G01-G07, Case Vault v1.1.1.
-- Contract ZIP SHA-256: 0600edd27011cdf8b878b198ddba2fa376c9e88754f430f315a7905684c8f518.
-- Extend the existing Case Bible raw_duck catalog with ordinary-source identity and placement history.
-- Inputs: DBA-reviewed installation in casebible or a confirmed disposable fixture database and an existing dedicated writer role.
-- Outputs: execute-only API functions and additive catalog relations; effects: DDL, never legacy loader execution or source relocation.
-- Choose for ordinary-source preparation/placement only; native ai-context-catalog/v1 stays unchanged.
BEGIN;
CREATE SCHEMA IF NOT EXISTS raw_duck;
CREATE SCHEMA IF NOT EXISTS source_placement_api;
REVOKE ALL ON SCHEMA source_placement_api FROM PUBLIC;
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_catalog.pg_namespace n WHERE n.nspname='source_placement_api'
     AND (n.nspowner<>(SELECT oid FROM pg_catalog.pg_roles WHERE rolname=current_user)
       OR EXISTS (SELECT 1 FROM pg_catalog.aclexplode(coalesce(n.nspacl,pg_catalog.acldefault('n',n.nspowner))) a
                   WHERE a.grantee<>n.nspowner AND a.privilege_type='CREATE'))) THEN
    RAISE EXCEPTION 'placement API namespace must be installer-owned without delegated CREATE';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='source_placement_writer') THEN
    RAISE EXCEPTION 'DBA must explicitly provision the dedicated nonprivileged source_placement_writer role';
  END IF;
  IF EXISTS(SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='source_placement_writer'
     AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)) THEN
    RAISE EXCEPTION 'placement writer role must remain nonprivileged'; END IF;
END $$;

-- Legacy mapping rows are privileged reviewed provenance, never caller-asserted identity_verified flags.
-- Inputs: independently validated original occurrence tuple/generation, stable retained identity and proof reference.
-- Outputs: a reusable mapping. Effects: none in this migration; choose DBA-reviewed bounded mapping admission, never byte equality.
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_identity_mappings (
  identity_ref text PRIMARY KEY, unit_id text NOT NULL UNIQUE,
  source text NOT NULL, scope text NOT NULL, path text NOT NULL, source_id text NOT NULL,
  original_unit_id text NOT NULL, generation text NOT NULL, validation_ref text NOT NULL,
  content_version text NOT NULL, unit_slug text NOT NULL, member_snapshot jsonb NOT NULL,
  occurrence_snapshot jsonb NOT NULL, validated_at timestamptz NOT NULL,
  CHECK (identity_ref<>'' AND unit_id<>'' AND generation<>'' AND original_unit_id<>'' AND validation_ref<>''),
  UNIQUE(source,scope,path,source_id,generation,original_unit_id)
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_units (
  unit_id text PRIMARY KEY, identity_ref text NOT NULL UNIQUE,
  registration jsonb NOT NULL, current_unit jsonb NOT NULL,
  revision bigint NOT NULL CHECK(revision>0), member_revision bigint NOT NULL CHECK(member_revision>0),
  content_version text NOT NULL, registered_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_membership_revisions (
  unit_id text NOT NULL REFERENCES raw_duck.source_placement_units(unit_id),
  member_revision bigint NOT NULL, content_version text NOT NULL, members jsonb NOT NULL,
  decision_ref text NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(unit_id,member_revision)
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_boundary_revisions (
  unit_id text NOT NULL REFERENCES raw_duck.source_placement_units(unit_id), unit_revision bigint NOT NULL,
  boundary text NOT NULL, package_format text, decision_ref text NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(unit_id,unit_revision)
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_category_revisions (
  unit_id text NOT NULL REFERENCES raw_duck.source_placement_units(unit_id), unit_revision bigint NOT NULL,
  category text NOT NULL, decision_ref text NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(unit_id,unit_revision)
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_operations (
  operation_id text PRIMARY KEY, unit_id text NOT NULL REFERENCES raw_duck.source_placement_units(unit_id),
  plan jsonb NOT NULL, fingerprint text NOT NULL, current_operation jsonb NOT NULL,
  revision bigint NOT NULL CHECK(revision>0), created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_operation_revisions (
  operation_id text NOT NULL REFERENCES raw_duck.source_placement_operations(operation_id),
  revision bigint NOT NULL, operation jsonb NOT NULL, attempts bigint NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(operation_id,revision)
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_member_results (
  operation_id text NOT NULL, operation_revision bigint NOT NULL, member_id text NOT NULL,
  result jsonb NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(operation_id,operation_revision,member_id),
  FOREIGN KEY(operation_id,operation_revision) REFERENCES raw_duck.source_placement_operation_revisions(operation_id,revision)
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_reservations (
  provider text NOT NULL,bucket text NOT NULL,key text NOT NULL,
  unit_id text NOT NULL, content_version text NOT NULL, member_revision bigint NOT NULL, member_id text NOT NULL,
  operation_id text NOT NULL REFERENCES raw_duck.source_placement_operations(operation_id),
  PRIMARY KEY(provider,bucket,key)
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_write_intents (
  token text PRIMARY KEY CHECK(length(token) BETWEEN 1 AND 512),
  provider text NOT NULL,bucket text NOT NULL,key text NOT NULL,
  sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'),
  byte_length bigint NOT NULL CHECK(byte_length BETWEEN 0 AND 5000000000),
  recorded_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(provider,bucket,key),
  FOREIGN KEY(provider,bucket,key) REFERENCES raw_duck.source_placement_reservations(provider,bucket,key)
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_receipts (
  receipt_id text PRIMARY KEY, operation_id text NOT NULL UNIQUE REFERENCES raw_duck.source_placement_operations(operation_id),
  receipt jsonb NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS raw_duck.source_placement_location_history (
  unit_id text NOT NULL REFERENCES raw_duck.source_placement_units(unit_id), content_version text NOT NULL,
  member_revision bigint NOT NULL, member_id text NOT NULL, location jsonb NOT NULL,
  location_kind text NOT NULL CHECK(location_kind IN ('received','placed')),
  operation_id text NOT NULL DEFAULT '', recorded_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(unit_id,member_revision,member_id,location_kind,operation_id)
);

-- assert_unit validates independent boundary/category and received or explicitly missing member declarations.
-- Inputs: bounded unit metadata. Outputs: void or invalid-request error. Effects: none.
-- Choose before registration/edit; classification never establishes identity or moves bytes.
CREATE OR REPLACE FUNCTION source_placement_api.assert_unit(u jsonb) RETURNS void
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE m jsonb; ids text[]:='{}'; paths text[]:='{}';
BEGIN
  IF jsonb_typeof(u) IS DISTINCT FROM 'object' OR octet_length(u::text)>4194304
    OR coalesce(u->>'unit_id','')='' OR length(u->>'unit_id')>256
    OR coalesce(u->>'identity_ref','')='' OR coalesce(u->>'content_version','')=''
    OR coalesce(u->>'decision_ref','')='' OR u->>'identity_verified' IS DISTINCT FROM 'true'
    OR coalesce(u->>'member_revision','') !~ '^[1-9][0-9]{0,17}$' OR coalesce(u->>'revision','') !~ '^[1-9][0-9]{0,17}$'
    OR coalesce(u->>'boundary','') NOT IN ('','independent','atomic-package')
    OR coalesce(u->>'category','') NOT IN ('','social','sms','calls','email','screenshots','photos','video','audio','geospatial','financial','public-record','documents','exports')
    OR jsonb_typeof(u->'members') IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'invalid unit declaration or identity' USING ERRCODE='22023';
  END IF;
  IF jsonb_array_length(u->'members') NOT BETWEEN 1 AND 4096 THEN
    RAISE EXCEPTION 'bounded nonempty member map required' USING ERRCODE='22023'; END IF;
  FOR m IN SELECT value FROM jsonb_array_elements(u->'members') LOOP
    IF coalesce(m->>'member_id','')='' OR (m->>'member_id')=ANY(ids)
       OR coalesce(m->>'native_path','')='' OR (m->>'native_path')=ANY(paths)
       OR m->>'native_path' ~ '(^/|\\|(^|/)\.\.?(/|$)|[[:cntrl:]])'
       OR (coalesce(m->>'sha256','')<>'' AND m->>'sha256' !~ '^[0-9a-f]{64}$')
       OR m->>'bytes' IS NULL OR m->>'bytes' !~ '^[0-9]{1,18}$'
       OR jsonb_typeof(m->'required') IS DISTINCT FROM 'boolean' THEN
      RAISE EXCEPTION 'invalid received or missing member declaration' USING ERRCODE='22023'; END IF;
    ids:=array_append(ids,m->>'member_id'); paths:=array_append(paths,m->>'native_path');
  END LOOP;
END $$;

-- verified_legacy_member resolves an exact non-upload association through privileged reviewed member provenance.
-- Inputs: one member with its original occurrence tuple/generation and proof reference. Outputs: verified mapping flag.
-- Effects: bounded catalog reads only; choose instead of trusting a caller's retained-version location or identity flag.
CREATE OR REPLACE FUNCTION source_placement_api.verified_legacy_member(m jsonb) RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT 1 FROM raw_duck.source_placement_identity_mappings v
   JOIN raw_duck.source_occurrences s ON s.source=v.source AND s.scope=v.scope AND s.path=v.path AND s.source_id=v.source_id
   WHERE m->'acquisition_provenance'->>'kind'='legacy-occurrence'
     AND v.source=m->'acquisition_provenance'->>'source' AND v.scope=m->'acquisition_provenance'->>'scope'
     AND v.path=m->'acquisition_provenance'->>'path' AND v.source_id=coalesce(m->'acquisition_provenance'->>'source_id','')
     AND v.generation=m->'acquisition_provenance'->>'generation' AND v.original_unit_id=m->'acquisition_provenance'->>'original_unit_id'
     AND v.validation_ref=m->'acquisition_provenance'->>'validation_ref'
     AND (to_jsonb(s)-'b2_key'-'recorded_at')=(v.occurrence_snapshot-'b2_key'-'recorded_at')
     AND EXISTS(SELECT 1 FROM jsonb_array_elements(v.member_snapshot) x
       WHERE (x-'acquisition_provenance')=(m-'acquisition_provenance')))
$$;

-- read_unit retrieves a single current durable catalog unit without treating outages as absence.
-- Inputs: stable identity. Outputs: unit JSON. Effects: read only; choose independent post-commit readback.
CREATE OR REPLACE FUNCTION source_placement_api.read_unit(id text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE u jsonb; BEGIN
  SELECT current_unit INTO u FROM raw_duck.source_placement_units WHERE unit_id=id;
  IF NOT FOUND THEN RAISE EXCEPTION 'unit absent' USING ERRCODE='P0002'; END IF; RETURN u;
END $$;

-- register_unit inserts a genuine upload acquisition or reuses an independently reviewed legacy mapping.
-- Inputs: complete original unit and identity provenance. Outputs: registered/exact replay unit.
-- Effects: additive identity, membership, declaration and original-location rows; choose without editing legacy inventory/loaders.
CREATE OR REPLACE FUNCTION source_placement_api.register_unit(u jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE old raw_duck.source_placement_units%ROWTYPE; p jsonb; m jsonb; mapping raw_duck.source_placement_identity_mappings%ROWTYPE;
BEGIN
  -- identity_verified is output of trusted registration, never the caller's proof.
  u:=jsonb_set(u,'{identity_verified}','true'::jsonb);
  PERFORM source_placement_api.assert_unit(u);
  IF u->>'revision'<>'1' OR u->>'member_revision'<>'1' OR u ? 'final_home' OR u ? 'final_members' THEN
    RAISE EXCEPTION 'registration cannot assert placement or revision history' USING ERRCODE='22023'; END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended('source-placement/unit/'||(u->>'unit_id'),0));
  SELECT * INTO old FROM raw_duck.source_placement_units WHERE unit_id=u->>'unit_id';
  IF FOUND THEN
    IF old.registration IS DISTINCT FROM u THEN RAISE EXCEPTION 'unit registration replay differs' USING ERRCODE='23505'; END IF;
    RETURN old.current_unit;
  END IF;
  p:=u->'identity_provenance';
  IF jsonb_typeof(p) IS DISTINCT FROM 'object' OR coalesce(p->>'validation_ref','')='' THEN
    RAISE EXCEPTION 'identity needs explicit validation provenance' USING ERRCODE='22023'; END IF;
  IF p->>'kind'='new-upload' THEN
    IF coalesce(p->>'acquisition_id','')='' OR u->>'identity_ref' IS DISTINCT FROM 'acquisition:'||(p->>'acquisition_id')
       OR coalesce(p->>'acquisition_ref','')='' OR p->>'acquisition_ref' NOT LIKE 'upload://%'
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(u->'members') x
          WHERE coalesce(x->>'sha256','')<>'' AND coalesce(x->'source'->>'provider','')<>''
            AND x->'source'->>'provider' IS DISTINCT FROM 'upload') THEN
      RAISE EXCEPTION 'new upload acquisition provenance differs' USING ERRCODE='22023'; END IF;
  ELSIF p->>'kind'='legacy-occurrence' THEN
    SELECT * INTO mapping FROM raw_duck.source_placement_identity_mappings WHERE identity_ref=u->>'identity_ref';
    IF NOT FOUND OR mapping.unit_id IS DISTINCT FROM u->>'unit_id'
       OR mapping.source IS DISTINCT FROM p->>'source' OR mapping.scope IS DISTINCT FROM p->>'scope'
       OR mapping.path IS DISTINCT FROM p->>'path' OR mapping.source_id IS DISTINCT FROM coalesce(p->>'source_id','')
       OR mapping.original_unit_id IS DISTINCT FROM p->>'original_unit_id' OR mapping.generation IS DISTINCT FROM p->>'generation'
       OR mapping.validation_ref IS DISTINCT FROM p->>'validation_ref'
       OR mapping.content_version IS DISTINCT FROM u->>'content_version' OR mapping.unit_slug IS DISTINCT FROM u->>'unit_slug'
       OR mapping.member_snapshot IS DISTINCT FROM u->'members' THEN
      RAISE EXCEPTION 'legacy identity mapping unverified or conflicting' USING ERRCODE='23505'; END IF;
    -- The native tuple, including a legitimately blank provider ID, must still exist with its validated original metadata.
    IF NOT EXISTS(SELECT 1 FROM raw_duck.source_occurrences s WHERE s.source=mapping.source AND s.scope=mapping.scope
       AND s.path=mapping.path AND s.source_id=mapping.source_id
       AND (to_jsonb(s)-'b2_key'-'recorded_at')=(mapping.occurrence_snapshot-'b2_key'-'recorded_at')) THEN
      RAISE EXCEPTION 'legacy occurrence validation no longer agrees' USING ERRCODE='23505'; END IF;
  ELSE RAISE EXCEPTION 'unsupported identity provenance' USING ERRCODE='22023'; END IF;
  INSERT INTO raw_duck.source_placement_units VALUES(u->>'unit_id',u->>'identity_ref',u,u,1,1,u->>'content_version',now());
  INSERT INTO raw_duck.source_placement_membership_revisions(unit_id,member_revision,content_version,members,decision_ref)
    VALUES(u->>'unit_id',1,u->>'content_version',u->'members',u->>'decision_ref');
  INSERT INTO raw_duck.source_placement_boundary_revisions(unit_id,unit_revision,boundary,package_format,decision_ref)
    VALUES(u->>'unit_id',1,u->>'boundary',u->>'package_format',u->>'decision_ref');
  INSERT INTO raw_duck.source_placement_category_revisions(unit_id,unit_revision,category,decision_ref)
    VALUES(u->>'unit_id',1,u->>'category',u->>'decision_ref');
  FOR m IN SELECT value FROM jsonb_array_elements(u->'members') LOOP
    IF coalesce(m->>'sha256','')<>'' AND coalesce(m->'source'->>'provider','')<>''
       AND coalesce(m->'source'->>'key','')<>'' AND coalesce(m->'source'->>'version_id','') NOT IN ('','null') THEN
      INSERT INTO raw_duck.source_placement_location_history(unit_id,content_version,member_revision,member_id,location,location_kind)
        VALUES(u->>'unit_id',u->>'content_version',1,m->>'member_id',m->'source','received'); END IF;
  END LOOP;
  RETURN u;
END $$;

-- edit_unit appends independently selected boundary/category and explicit immutable membership revisions.
-- Inputs: stable identity, expected revision and selected changes with decision provenance. Outputs: new unit.
-- Effects: metadata/history only; choose for corrections without changing physical locations or deleting prior proofs.
CREATE OR REPLACE FUNCTION source_placement_api.edit_unit(e jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE row raw_duck.source_placement_units%ROWTYPE; u jsonb; rev bigint; mr bigint; m jsonb; cv text;
BEGIN
  SELECT * INTO row FROM raw_duck.source_placement_units WHERE unit_id=e->>'unit_id' FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'unit absent' USING ERRCODE='P0002'; END IF;
  IF row.revision IS DISTINCT FROM (e->>'expected_revision')::bigint OR coalesce(e->>'decision_ref','')='' THEN
    RAISE EXCEPTION 'unit revision changed or decision provenance missing' USING ERRCODE='40001'; END IF;
  u:=row.current_unit; rev:=row.revision+1; mr:=row.member_revision;
  IF e ? 'boundary' THEN u:=jsonb_set(u,'{boundary}',e->'boundary'); END IF;
  IF e ? 'category' THEN u:=jsonb_set(u,'{category}',e->'category'); END IF;
  IF e ? 'package_format' THEN u:=jsonb_set(u,'{package_format}',e->'package_format'); END IF;
  IF e ? 'members' THEN
    cv:=coalesce(e->>'content_version',row.content_version);
    IF (e->>'expected_member_revision')::bigint IS DISTINCT FROM mr OR cv='' THEN
      RAISE EXCEPTION 'explicit membership and content-version CAS required' USING ERRCODE='40001'; END IF;
    IF e->'members' IS NOT DISTINCT FROM u->'members' AND cv IS NOT DISTINCT FROM row.content_version THEN
      RAISE EXCEPTION 'membership revision requires an explicit change' USING ERRCODE='22023'; END IF;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(u->'members') old
       WHERE old->>'required'='true' AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(e->'members') new
         WHERE new->>'member_id'=old->>'member_id' AND new->>'native_path'=old->>'native_path' AND new->>'required'='true')) THEN
      RAISE EXCEPTION 'required native member identity cannot be removed or waived' USING ERRCODE='23505'; END IF;
    IF cv=row.content_version AND EXISTS(SELECT 1 FROM jsonb_array_elements(u->'members') old
       JOIN jsonb_array_elements(e->'members') new ON old->>'member_id'=new->>'member_id'
       WHERE coalesce(old->>'sha256','')<>'' AND (old->>'sha256' IS DISTINCT FROM new->>'sha256' OR old->>'bytes' IS DISTINCT FROM new->>'bytes')) THEN
      RAISE EXCEPTION 'changed original bytes need a distinct explicit content version' USING ERRCODE='23505'; END IF;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(e->'members') new
       WHERE coalesce(new->>'sha256','')<>'' AND coalesce(new->'source'->>'provider','') NOT IN ('','upload')
         AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(u->'members') prior WHERE prior=new)
         AND NOT source_placement_api.verified_legacy_member(new)) THEN
      RAISE EXCEPTION 'new legacy member pin requires reviewed original occurrence/member provenance' USING ERRCODE='23505'; END IF;
    mr:=mr+1; u:=u||jsonb_build_object('members',e->'members','content_version',cv,'member_revision',mr);
  ELSIF e ? 'content_version' OR e ? 'expected_member_revision' THEN
    RAISE EXCEPTION 'content/member revisions must change together' USING ERRCODE='22023';
  END IF;
  u:=u||jsonb_build_object('revision',rev,'decision_ref',e->>'decision_ref');
  PERFORM source_placement_api.assert_unit(u);
  UPDATE raw_duck.source_placement_units SET current_unit=u,revision=rev,member_revision=mr,content_version=u->>'content_version' WHERE unit_id=row.unit_id;
  IF e ? 'boundary' OR e ? 'package_format' THEN
    INSERT INTO raw_duck.source_placement_boundary_revisions(unit_id,unit_revision,boundary,package_format,decision_ref)
      VALUES(row.unit_id,rev,u->>'boundary',u->>'package_format',e->>'decision_ref'); END IF;
  IF e ? 'category' THEN
    INSERT INTO raw_duck.source_placement_category_revisions(unit_id,unit_revision,category,decision_ref)
      VALUES(row.unit_id,rev,u->>'category',e->>'decision_ref'); END IF;
  IF e ? 'members' THEN
    INSERT INTO raw_duck.source_placement_membership_revisions(unit_id,member_revision,content_version,members,decision_ref)
      VALUES(row.unit_id,mr,u->>'content_version',u->'members',e->>'decision_ref');
    FOR m IN SELECT value FROM jsonb_array_elements(u->'members') LOOP
      IF coalesce(m->>'sha256','')<>'' AND coalesce(m->'source'->>'provider','')<>''
         AND coalesce(m->'source'->>'key','')<>'' AND coalesce(m->'source'->>'version_id','') NOT IN ('','null') THEN
        INSERT INTO raw_duck.source_placement_location_history(unit_id,content_version,member_revision,member_id,location,location_kind)
          VALUES(row.unit_id,u->>'content_version',mr,m->>'member_id',m->'source','received'); END IF; END LOOP;
  END IF;
  RETURN u;
END $$;

-- create_operation freezes exact source inputs and reserves every physical destination before provider I/O.
-- Inputs: complete immutable plan. Outputs: planned operation or exact replay. Effects: atomic insert/reservation.
-- Choose identical operation/fingerprint recovery; changed replay and foreign equal-byte ownership conflict.
CREATE OR REPLACE FUNCTION source_placement_api.create_operation(p jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE prior raw_duck.source_placement_operations%ROWTYPE; u jsonb; o jsonb; pm jsonb; m jsonb; d jsonb;
        r raw_duck.source_placement_reservations%ROWTYPE; ids text[]:='{}';
BEGIN
  IF jsonb_typeof(p) IS DISTINCT FROM 'object' OR octet_length(p::text)>4194304
     OR coalesce(p->>'operation_id','')='' OR length(p->>'operation_id')>256
     OR p->>'fingerprint' IS NULL OR p->>'fingerprint' !~ '^[0-9a-f]{64}$'
     OR jsonb_typeof(p->'members') IS DISTINCT FROM 'array' THEN
    RAISE EXCEPTION 'invalid immutable plan' USING ERRCODE='22023'; END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended('source-placement/operation/'||(p->>'operation_id'),0));
  SELECT * INTO prior FROM raw_duck.source_placement_operations WHERE operation_id=p->>'operation_id';
  IF FOUND THEN
    IF prior.plan IS DISTINCT FROM p THEN RAISE EXCEPTION 'operation replay differs' USING ERRCODE='23505'; END IF;
    RETURN prior.current_operation;
  END IF;
  SELECT current_unit INTO u FROM raw_duck.source_placement_units WHERE unit_id=p->'unit'->>'unit_id' FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION 'unit absent' USING ERRCODE='P0002'; END IF;
  IF u IS DISTINCT FROM p->'unit' OR p->'request'->>'unit_id' IS DISTINCT FROM u->>'unit_id'
     OR p->'request'->>'operation_id' IS DISTINCT FROM p->>'operation_id'
     OR p->'request'->>'content_version' IS DISTINCT FROM u->>'content_version'
     OR p->'request'->>'member_revision' IS DISTINCT FROM u->>'member_revision'
     OR p->'request'->>'expected_revision' IS DISTINCT FROM u->>'revision'
     OR EXISTS(SELECT 1 FROM jsonb_array_elements(u->'members') original
       WHERE (original->>'required'='true' OR (coalesce(original->>'sha256','') ~ '^[0-9a-f]{64}$'
          AND coalesce(original->'source'->>'provider','')<>'' AND coalesce(original->'source'->>'key','')<>''
          AND coalesce(original->'source'->>'version_id','') NOT IN ('','null')
          AND (original->'source'->>'provider'='upload' OR coalesce(original->'source'->>'bucket','')<>'')))
         AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p->'members') selected WHERE selected->'member'=original))
     OR p->'home'->>'provider' IS DISTINCT FROM 'b2' OR coalesce(p->'home'->>'bucket','')=''
     OR coalesce(p->'home'->>'key','')='' OR coalesce(p->'home'->>'version_id','')<>''
     OR u->>'boundary' NOT IN ('independent','atomic-package') OR coalesce(u->>'category','')=''
     OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(u->'members') x WHERE x->>'required'='true') THEN
    RAISE EXCEPTION 'plan no longer agrees with unit' USING ERRCODE='40001'; END IF;
  o:=jsonb_build_object('plan',p,'revision',1,'state','planned','attempts',0,'members','[]'::jsonb);
  INSERT INTO raw_duck.source_placement_operations(operation_id,unit_id,plan,fingerprint,current_operation,revision)
    VALUES(p->>'operation_id',u->>'unit_id',p,p->>'fingerprint',o,1);
  FOR pm IN SELECT value FROM jsonb_array_elements(p->'members') LOOP
    m:=pm->'member';d:=pm->'destination';
    IF (m->>'member_id')=ANY(ids) OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(u->'members') x WHERE x=m)
       OR coalesce(m->>'sha256','') !~ '^[0-9a-f]{64}$' OR coalesce(m->'source'->>'provider','')=''
       OR (m->'source'->>'provider'<>'upload' AND coalesce(m->'source'->>'bucket','')='')
       OR coalesce(m->'source'->>'key','')='' OR coalesce(m->'source'->>'version_id','') IN ('','null')
       OR d->>'provider' IS DISTINCT FROM 'b2' OR d->>'bucket' IS DISTINCT FROM p->'home'->>'bucket'
       OR d->>'key' IS DISTINCT FROM (p->'home'->>'key')||'/'||(m->>'native_path')
       OR jsonb_typeof(pm->'retain') IS DISTINCT FROM 'boolean'
       OR (pm->>'retain'='false' AND u ? 'final_home')
       OR (pm->>'retain'='false' AND coalesce(d->>'version_id','')<>'')
       OR (pm->>'retain'='true' AND (u->'final_home' IS DISTINCT FROM p->'home'
         OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(coalesce(u->'final_members','[]'::jsonb)) f
           WHERE f->>'member_id'=m->>'member_id' AND f->>'verified'='true' AND f->'location'=d
             AND f->>'sha256'=m->>'sha256' AND f->>'bytes'=m->>'bytes'))) THEN
      RAISE EXCEPTION 'plan member/destination differs' USING ERRCODE='22023'; END IF;
    ids:=array_append(ids,m->>'member_id');
    INSERT INTO raw_duck.source_placement_reservations(provider,bucket,key,unit_id,content_version,member_revision,member_id,operation_id)
      VALUES(d->>'provider',d->>'bucket',d->>'key',u->>'unit_id',u->>'content_version',(u->>'member_revision')::bigint,m->>'member_id',p->>'operation_id')
      ON CONFLICT(provider,bucket,key) DO NOTHING;
    SELECT * INTO r FROM raw_duck.source_placement_reservations WHERE provider=d->>'provider' AND bucket=d->>'bucket' AND key=d->>'key' FOR UPDATE;
    IF r.unit_id IS DISTINCT FROM u->>'unit_id' OR r.content_version IS DISTINCT FROM u->>'content_version'
       OR r.member_revision IS DISTINCT FROM (u->>'member_revision')::bigint OR r.member_id IS DISTINCT FROM m->>'member_id' THEN
      RAISE EXCEPTION 'destination owned by another source/content/member identity' USING ERRCODE='23505'; END IF;
  END LOOP;
  INSERT INTO raw_duck.source_placement_operation_revisions(operation_id,revision,operation,attempts) VALUES(p->>'operation_id',1,o,0);
  RETURN o;
END $$;

-- read_operation retrieves one bounded immutable plan and current recovery state.
-- Inputs: operation ID. Outputs: operation. Effects: read only; choose across clients/reloads.
CREATE OR REPLACE FUNCTION source_placement_api.read_operation(id text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE o jsonb; BEGIN
 SELECT current_operation INTO o FROM raw_duck.source_placement_operations WHERE operation_id=id;
 IF NOT FOUND THEN RAISE EXCEPTION 'operation absent' USING ERRCODE='P0002'; END IF; RETURN o;
END $$;

-- claim_write_attempt commits the sole PUT intent before a provider write can have an uncertain outcome.
-- Inputs: bounded operation/member token, reserved unwritten destination and exact digest/length. Outputs: first=true once; identical replay first=false.
-- Effects: append-only intent insert; choose immediately before PUT after source verification, never reset an uncertain intent on HEAD absence.
-- A different token for the same destination conflicts too: destination locking cannot fence an earlier request still running at the provider.
CREATE OR REPLACE FUNCTION source_placement_api.claim_write_attempt(p jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE existing raw_duck.source_placement_write_intents%ROWTYPE; d jsonb; claimed boolean;
BEGIN
  d:=p->'destination';
  IF jsonb_typeof(p) IS DISTINCT FROM 'object' OR octet_length(p::text)>16384
     OR coalesce(p->>'token','')='' OR length(p->>'token')>512 OR p->>'token' ~ '[[:cntrl:]]'
     OR d->>'provider' IS DISTINCT FROM 'b2' OR coalesce(d->>'bucket','')=''
     OR coalesce(d->>'key','')='' OR coalesce(d->>'version_id','')<>''
     OR coalesce(p->>'sha256','') !~ '^[0-9a-f]{64}$'
     OR coalesce(p->>'bytes','') !~ '^[0-9]{1,10}$' OR (p->>'bytes')::bigint>5000000000 THEN
    RAISE EXCEPTION 'invalid exact write-intent claim' USING ERRCODE='22023'; END IF;
  IF NOT EXISTS(SELECT 1 FROM raw_duck.source_placement_reservations r
     JOIN raw_duck.source_placement_operations o ON o.operation_id=r.operation_id
     WHERE r.provider=d->>'provider' AND r.bucket=d->>'bucket' AND r.key=d->>'key'
       AND EXISTS(SELECT 1 FROM jsonb_array_elements(o.plan->'members') pm
         WHERE pm->'member'->>'member_id'=r.member_id AND pm->'destination'->>'provider'=r.provider
           AND pm->'destination'->>'bucket'=r.bucket AND pm->'destination'->>'key'=r.key
           AND pm->'member'->>'sha256'=p->>'sha256' AND pm->'member'->>'bytes'=p->>'bytes')) THEN
    RAISE EXCEPTION 'write destination or content has no exact catalog reservation' USING ERRCODE='23505'; END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended('source-placement/write-token/'||(p->>'token'),0));
  INSERT INTO raw_duck.source_placement_write_intents(token,provider,bucket,key,sha256,byte_length)
    VALUES(p->>'token',d->>'provider',d->>'bucket',d->>'key',p->>'sha256',(p->>'bytes')::bigint)
    ON CONFLICT(token) DO NOTHING;
  claimed:=FOUND;
  SELECT * INTO existing FROM raw_duck.source_placement_write_intents WHERE token=p->>'token';
  IF NOT FOUND OR existing.provider IS DISTINCT FROM d->>'provider' OR existing.bucket IS DISTINCT FROM d->>'bucket'
     OR existing.key IS DISTINCT FROM d->>'key' OR existing.sha256 IS DISTINCT FROM p->>'sha256'
     OR existing.byte_length IS DISTINCT FROM (p->>'bytes')::bigint THEN
    RAISE EXCEPTION 'write-intent token replay differs' USING ERRCODE='23505'; END IF;
  RETURN jsonb_build_object('first',claimed);
END $$;

-- update_operation journals bounded attempts/member results under CAS while preserving the frozen plan.
-- Inputs: proposed state and expected journal revision. Outputs: next durable state. Effects: append result history.
-- Choose after provider verification; callers cannot assert completed state or replace immutable source pins.
CREATE OR REPLACE FUNCTION source_placement_api.update_operation(o jsonb, expected bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE old raw_duck.source_placement_operations%ROWTYPE; rev bigint; result jsonb; pm jsonb; ids text[]:='{}'; prior jsonb;
BEGIN
 SELECT * INTO old FROM raw_duck.source_placement_operations WHERE operation_id=o->'plan'->>'operation_id' FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'operation absent' USING ERRCODE='P0002'; END IF;
 IF octet_length(o::text)>4194304 OR old.revision IS DISTINCT FROM expected OR old.plan IS DISTINCT FROM o->'plan'
    OR (o->>'revision')::bigint IS DISTINCT FROM expected OR old.current_operation->>'state'='completed'
    OR coalesce(o->>'state','') NOT IN ('planned','running','incomplete')
    OR (o->>'attempts')::bigint<(old.current_operation->>'attempts')::bigint
    OR (o->>'attempts')::bigint>(old.current_operation->>'attempts')::bigint+1
    OR coalesce(o->>'receipt_id','')<>'' OR jsonb_typeof(o->'members') IS DISTINCT FROM 'array' THEN
   RAISE EXCEPTION 'operation revision/state/plan differs' USING ERRCODE='40001'; END IF;
 rev:=expected+1;o:=jsonb_set(o,'{revision}',to_jsonb(rev));
 FOR result IN SELECT value FROM jsonb_array_elements(o->'members') LOOP
   SELECT x INTO pm FROM jsonb_array_elements(old.plan->'members') x WHERE x->'member'->>'member_id'=result->>'member_id';
   IF NOT FOUND OR (result->>'member_id')=ANY(ids)
      OR result->>'sha256' IS DISTINCT FROM pm->'member'->>'sha256' OR result->>'bytes' IS DISTINCT FROM pm->'member'->>'bytes'
      OR result->'location'->>'provider' IS DISTINCT FROM pm->'destination'->>'provider'
      OR result->'location'->>'bucket' IS DISTINCT FROM pm->'destination'->>'bucket'
      OR result->'location'->>'key' IS DISTINCT FROM pm->'destination'->>'key'
      OR coalesce(result->'location'->>'version_id','')='' OR jsonb_typeof(result->'verified') IS DISTINCT FROM 'boolean'
      OR (pm->>'retain'='true' AND result->'location' IS DISTINCT FROM pm->'destination') THEN
     RAISE EXCEPTION 'member result mismatches exact plan' USING ERRCODE='22023'; END IF;
   ids:=array_append(ids,result->>'member_id');
   SELECT x INTO prior FROM jsonb_array_elements(old.current_operation->'members') x WHERE x->>'member_id'=result->>'member_id';
   IF FOUND AND (prior->'location' IS DISTINCT FROM result->'location' OR (prior->>'verified'='true' AND result->>'verified'<>'true')) THEN
     RAISE EXCEPTION 'retained version or verification cannot be replaced' USING ERRCODE='23505'; END IF;
 END LOOP;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(old.current_operation->'members') x WHERE NOT (x->>'member_id')=ANY(ids)) THEN
   RAISE EXCEPTION 'prior member results cannot disappear' USING ERRCODE='23505'; END IF;
 UPDATE raw_duck.source_placement_operations SET current_operation=o,revision=rev WHERE operation_id=old.operation_id;
 INSERT INTO raw_duck.source_placement_operation_revisions(operation_id,revision,operation,attempts)
   VALUES(old.operation_id,rev,o,(o->>'attempts')::bigint);
 FOR result IN SELECT value FROM jsonb_array_elements(o->'members') LOOP
   INSERT INTO raw_duck.source_placement_member_results(operation_id,operation_revision,member_id,result) VALUES(old.operation_id,rev,result->>'member_id',result);
 END LOOP;
 RETURN o;
END $$;

-- finalize atomically requires unchanged content/membership and every exact required retained member proof.
-- Inputs: operation ID/CAS revision. Outputs: stable receipt. Effects: receipt, final-home pointer and append-only old/new location lineage.
-- Choose after independent provider readback; separate subsequent reads establish catalog readback agreement.
CREATE OR REPLACE FUNCTION source_placement_api.finalize(id text, expected bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE row raw_duck.source_placement_operations%ROWTYPE; ur raw_duck.source_placement_units%ROWTYPE;
  receipt jsonb; o jsonb; p jsonb; u jsonb; result jsonb; rev bigint;
BEGIN
 SELECT * INTO row FROM raw_duck.source_placement_operations WHERE operation_id=id FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'operation absent' USING ERRCODE='P0002'; END IF;
 SELECT r.receipt INTO receipt FROM raw_duck.source_placement_receipts r WHERE r.operation_id=id;
 IF FOUND THEN RETURN receipt; END IF;
 p:=row.plan;o:=row.current_operation;
 SELECT * INTO ur FROM raw_duck.source_placement_units WHERE unit_id=row.unit_id FOR UPDATE;
 IF row.revision IS DISTINCT FROM expected OR ur.content_version IS DISTINCT FROM p->'unit'->>'content_version'
    OR ur.member_revision IS DISTINCT FROM (p->'unit'->>'member_revision')::bigint
    OR ur.current_unit->'members' IS DISTINCT FROM p->'unit'->'members'
    OR ur.current_unit->>'boundary' IS DISTINCT FROM p->'unit'->>'boundary'
    OR coalesce(ur.current_unit->>'package_format','') IS DISTINCT FROM coalesce(p->'unit'->>'package_format','')
    OR (ur.current_unit ? 'final_home' AND (ur.current_unit->'final_home' IS DISTINCT FROM p->'home'
       OR ur.current_unit->'final_members' IS DISTINCT FROM o->'members'))
    OR coalesce(o->>'state','') NOT IN ('running','incomplete')
    OR EXISTS(SELECT 1 FROM jsonb_array_elements(p->'members') pm
       WHERE NOT EXISTS(SELECT 1 FROM jsonb_array_elements(o->'members') r
         WHERE r->>'member_id'=pm->'member'->>'member_id' AND r->>'verified'='true'
           AND coalesce(r->'location'->>'version_id','')<>'' AND r->>'sha256'=pm->'member'->>'sha256'
           AND r->>'bytes'=pm->'member'->>'bytes')) THEN
   RAISE EXCEPTION 'required exact membership or catalog revision incomplete' USING ERRCODE='40001'; END IF;
 receipt:=jsonb_build_object('receipt_id','receipt:'||id,'operation_id',id,'fingerprint',p->>'fingerprint',
   'unit_id',ur.unit_id,'content_version',ur.content_version,'member_revision',ur.member_revision,'home',p->'home','members',o->'members');
 INSERT INTO raw_duck.source_placement_receipts(receipt_id,operation_id,receipt) VALUES('receipt:'||id,id,receipt);
 u:=ur.current_unit||jsonb_build_object('final_home',p->'home','final_members',o->'members');
 -- Placement doesn't change declaration CAS revision: category/boundary edits can proceed without relocation.
 UPDATE raw_duck.source_placement_units SET current_unit=u WHERE unit_id=ur.unit_id;
 FOR result IN SELECT value FROM jsonb_array_elements(o->'members') LOOP
   IF result->>'verified'='true' THEN
     INSERT INTO raw_duck.source_placement_location_history(unit_id,content_version,member_revision,member_id,location,location_kind,operation_id)
       VALUES(ur.unit_id,ur.content_version,ur.member_revision,result->>'member_id',result->'location','placed',id);
   END IF;
 END LOOP;
 rev:=row.revision+1;o:=(o-'blocker')||jsonb_build_object('state','completed','receipt_id','receipt:'||id,'revision',rev);
 UPDATE raw_duck.source_placement_operations SET current_operation=o,revision=rev WHERE operation_id=id;
 INSERT INTO raw_duck.source_placement_operation_revisions(operation_id,revision,operation,attempts) VALUES(id,rev,o,(o->>'attempts')::bigint);
 RETURN receipt;
END $$;

-- read_receipt retrieves a single immutable proof independently of finalization transaction results.
-- Inputs: receipt ID. Outputs: exact pinned receipt. Effects: read only; choose for admission and readback.
CREATE OR REPLACE FUNCTION source_placement_api.read_receipt(id text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE r jsonb; BEGIN
 SELECT receipt INTO r FROM raw_duck.source_placement_receipts WHERE receipt_id=id;
 IF NOT FOUND THEN RAISE EXCEPTION 'receipt absent' USING ERRCODE='P0002'; END IF; RETURN r;
END $$;

-- Public/app principals cannot mutate tables, mappings or helper functions directly.
REVOKE ALL ON TABLE raw_duck.source_placement_identity_mappings,raw_duck.source_placement_units,
 raw_duck.source_placement_membership_revisions,raw_duck.source_placement_boundary_revisions,
 raw_duck.source_placement_category_revisions,raw_duck.source_placement_operations,
 raw_duck.source_placement_operation_revisions,raw_duck.source_placement_member_results,
 raw_duck.source_placement_reservations,raw_duck.source_placement_write_intents,raw_duck.source_placement_receipts,
 raw_duck.source_placement_location_history FROM PUBLIC,source_placement_writer;
REVOKE ALL ON ALL TABLES IN SCHEMA source_placement_api FROM PUBLIC,source_placement_writer;
REVOKE ALL ON FUNCTION source_placement_api.assert_unit(jsonb) FROM PUBLIC,source_placement_writer;
REVOKE ALL ON FUNCTION source_placement_api.verified_legacy_member(jsonb) FROM PUBLIC,source_placement_writer;
REVOKE ALL ON FUNCTION source_placement_api.read_unit(text),source_placement_api.register_unit(jsonb),
 source_placement_api.edit_unit(jsonb),source_placement_api.create_operation(jsonb),source_placement_api.read_operation(text),
 source_placement_api.update_operation(jsonb,bigint),source_placement_api.finalize(text,bigint),source_placement_api.read_receipt(text),
 source_placement_api.claim_write_attempt(jsonb) FROM PUBLIC;
GRANT USAGE ON SCHEMA source_placement_api TO source_placement_writer;
GRANT EXECUTE ON FUNCTION source_placement_api.read_unit(text),source_placement_api.register_unit(jsonb),
 source_placement_api.edit_unit(jsonb),source_placement_api.create_operation(jsonb),source_placement_api.read_operation(text),
 source_placement_api.update_operation(jsonb,bigint),source_placement_api.finalize(text,bigint),source_placement_api.read_receipt(text),
 source_placement_api.claim_write_attempt(jsonb) TO source_placement_writer;
COMMIT;
