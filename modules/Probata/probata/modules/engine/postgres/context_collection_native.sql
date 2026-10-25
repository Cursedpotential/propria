-- Bind typed native members to the existing immutable collection revision without altering legacy document JSON.
-- Inputs: explicit DBA migration after collection/native enrollment schemas. Outputs: additive native association table.
-- Effects: unapplied metadata DDL/RLS; no source/catalog changes, exclusion table, startup application or new login grant.
BEGIN;
CREATE TABLE context_review.collection_native_member (
 collection_id uuid NOT NULL,
 revision bigint NOT NULL,
 ordinal integer NOT NULL CHECK(ordinal>=0 AND ordinal<200),
 native_unit_id uuid NOT NULL,
 native_revision bigint NOT NULL CHECK(native_revision>0),
 observation_sha256 text NOT NULL CHECK(observation_sha256 ~ '^[0-9a-f]{64}$'),
 PRIMARY KEY(collection_id,revision,ordinal),
 UNIQUE(collection_id,revision,native_unit_id),
 FOREIGN KEY(collection_id,revision) REFERENCES context_review.collection_revision(collection_id,revision),
 FOREIGN KEY(native_unit_id,native_revision) REFERENCES context_review.native_unit_revision(unit_id,revision)
);
ALTER TABLE context_review.collection_native_member ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.collection_native_member FORCE ROW LEVEL SECURITY;
CREATE POLICY collection_native_member_owner ON context_review.collection_native_member
 USING(EXISTS(SELECT 1 FROM context_review.collection c WHERE c.collection_id=collection_native_member.collection_id)
 AND EXISTS(SELECT 1 FROM context_review.native_unit u WHERE u.unit_id=collection_native_member.native_unit_id));
REVOKE ALL ON context_review.collection_native_member FROM PUBLIC;
GRANT SELECT,INSERT ON context_review.collection_native_member TO context_collection_writer;
-- check_collection_native_member requires each association to match its exact typed slot in the immutable snapshot.
-- Inputs: proposed native association. Outputs: matching row or check violation. Effects: SELECT only during INSERT.
CREATE FUNCTION context_review.check_collection_native_member() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM context_review.collection_revision r
  WHERE r.collection_id=NEW.collection_id AND r.revision=NEW.revision
  AND r.members->NEW.ordinal->>'kind'='native_ai'
  AND r.members->NEW.ordinal->>'unit_id'=NEW.native_unit_id::text
  AND r.members->NEW.ordinal->>'unit_revision'=NEW.native_revision::text
  AND r.members->NEW.ordinal->'native'->>'observation_sha256'=NEW.observation_sha256) THEN
  RAISE EXCEPTION 'native member differs from exact collection snapshot slot' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION context_review.check_collection_native_member() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION context_review.check_collection_native_member() TO context_collection_writer;
CREATE TRIGGER collection_native_member_matches_snapshot BEFORE INSERT ON context_review.collection_native_member
 FOR EACH ROW EXECUTE FUNCTION context_review.check_collection_native_member();
COMMENT ON TABLE context_review.collection_native_member IS 'Exact typed native member associations; exclusion remains omission from immutable collection snapshots, never source deletion.';
COMMIT;
