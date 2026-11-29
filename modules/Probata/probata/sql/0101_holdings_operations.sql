-- 0101: Holdings single-object operational journal and publication checkpoints.
-- Source candidate only. Apply to the existing designated operational PostgreSQL through
-- the normal reviewed migration process; this file creates no database, role or source record.
-- The prior fixed-copy, placement and retained-source tables are untouched.
BEGIN;

CREATE TABLE intake.holdings_operation (
    operation_id uuid PRIMARY KEY,
    owner_subject text NOT NULL CHECK (length(owner_subject) BETWEEN 1 AND 1024),
    producer text NOT NULL CHECK (length(producer) BETWEEN 1 AND 128),
    client_operation_id uuid NOT NULL,
    fingerprint text NOT NULL CHECK (fingerprint ~ '^[0-9a-f]{64}$'),
    revision bigint NOT NULL CHECK (revision > 0),
    effect_state text NOT NULL CHECK (effect_state IN ('reserved','in_flight','provider_succeeded','rejected','uncertain')),
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object' AND octet_length(payload::text) <= 4194304),
    dispatch_pending boolean NOT NULL DEFAULT false,
    dispatch_version bigint NOT NULL DEFAULT 0 CHECK (dispatch_version >= 0),
    workflow_id text,
    dispatch_updated_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    UNIQUE (owner_subject, producer, client_operation_id),
    CHECK (payload->>'operation_id' IS NOT DISTINCT FROM operation_id::text),
    CHECK (payload->'scope'->>'owner' IS NOT DISTINCT FROM owner_subject),
    CHECK (payload->'scope'->>'producer' IS NOT DISTINCT FROM producer),
    CHECK (payload->'intent'->>'client_operation_id' IS NOT DISTINCT FROM client_operation_id::text),
    CHECK (payload->>'fingerprint' IS NOT DISTINCT FROM fingerprint),
    CHECK ((payload->>'revision')::bigint IS NOT DISTINCT FROM revision),
    CHECK (payload->>'effect_state' IS NOT DISTINCT FROM effect_state),
    CHECK ((payload->>'created_at')::timestamptz IS NOT DISTINCT FROM created_at),
    CHECK ((payload->>'updated_at')::timestamptz IS NOT DISTINCT FROM updated_at)
);
CREATE INDEX holdings_operation_pending_dispatch
    ON intake.holdings_operation(updated_at, operation_id) WHERE dispatch_pending;

CREATE TABLE intake.holdings_operation_event (
    operation_id uuid NOT NULL REFERENCES intake.holdings_operation(operation_id),
    event_sequence bigint NOT NULL CHECK (event_sequence > 0),
    step_id text NOT NULL CHECK (step_id ~ '^[a-z][a-z0-9_]{0,79}$'),
    event_kind text NOT NULL CHECK (event_kind IN ('present','removed')),
    member_key text NOT NULL CHECK (length(member_key) BETWEEN 1 AND 1024),
    event_digest text NOT NULL CHECK (event_digest ~ '^[0-9a-f]{64}$'),
    event_payload jsonb NOT NULL CHECK (jsonb_typeof(event_payload) = 'object' AND octet_length(event_payload::text) <= 4194304),
    observed_at timestamptz NOT NULL,
    publication_revision bigint NOT NULL CHECK (publication_revision > 0),
    publication jsonb NOT NULL CHECK (jsonb_typeof(publication) = 'object' AND octet_length(publication::text) <= 4194304),
    publication_pending boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (operation_id, event_sequence),
    UNIQUE (operation_id, step_id, event_kind, member_key),
    CHECK ((event_payload->>'sequence')::bigint IS NOT DISTINCT FROM event_sequence),
    CHECK (event_payload->>'step_id' IS NOT DISTINCT FROM step_id),
    CHECK (event_payload->>'kind' IS NOT DISTINCT FROM event_kind),
    CHECK ((event_payload->>'observed_at')::timestamptz IS NOT DISTINCT FROM observed_at),
    CHECK ((publication->>'revision')::bigint IS NOT DISTINCT FROM publication_revision),
    CHECK (publication_pending = (NOT (publication ? 'projection')))
);
CREATE INDEX holdings_operation_event_publication
    ON intake.holdings_operation_event(operation_id, event_sequence) WHERE publication_pending;

-- Keep immutable request/evidence and independent checkpoint revisions enforced at the storage boundary.
CREATE FUNCTION intake.holdings_operation_immutable() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
    IF NEW.operation_id IS DISTINCT FROM OLD.operation_id
       OR NEW.owner_subject IS DISTINCT FROM OLD.owner_subject
       OR NEW.producer IS DISTINCT FROM OLD.producer
       OR NEW.client_operation_id IS DISTINCT FROM OLD.client_operation_id
       OR NEW.fingerprint IS DISTINCT FROM OLD.fingerprint
       OR NEW.created_at IS DISTINCT FROM OLD.created_at
       OR NEW.payload->'intent' IS DISTINCT FROM OLD.payload->'intent'
       OR NEW.payload->'scope' IS DISTINCT FROM OLD.payload->'scope' THEN
        RAISE EXCEPTION 'immutable Holdings intent differs' USING ERRCODE='23514';
    END IF;
    IF NEW.payload IS DISTINCT FROM OLD.payload THEN
        IF NEW.revision <> OLD.revision + 1 THEN
            RAISE EXCEPTION 'Holdings operation revision differs' USING ERRCODE='23514';
        END IF;
    ELSIF NEW.revision <> OLD.revision OR NEW.effect_state IS DISTINCT FROM OLD.effect_state THEN
        RAISE EXCEPTION 'Holdings operation payload differs' USING ERRCODE='23514';
    END IF;
    IF NEW.dispatch_version < OLD.dispatch_version THEN
        RAISE EXCEPTION 'Holdings dispatch revision regressed' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER holdings_operation_immutable
    BEFORE UPDATE ON intake.holdings_operation
    FOR EACH ROW EXECUTE FUNCTION intake.holdings_operation_immutable();

CREATE FUNCTION intake.holdings_event_immutable() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog AS $$
DECLARE phase text;
BEGIN
    IF NEW.operation_id IS DISTINCT FROM OLD.operation_id
       OR NEW.event_sequence IS DISTINCT FROM OLD.event_sequence
       OR NEW.step_id IS DISTINCT FROM OLD.step_id
       OR NEW.event_kind IS DISTINCT FROM OLD.event_kind
       OR NEW.member_key IS DISTINCT FROM OLD.member_key
       OR NEW.event_digest IS DISTINCT FROM OLD.event_digest
       OR NEW.event_payload IS DISTINCT FROM OLD.event_payload
       OR NEW.observed_at IS DISTINCT FROM OLD.observed_at
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'immutable Holdings event differs' USING ERRCODE='23514';
    END IF;
    FOREACH phase IN ARRAY ARRAY['normalization','import','projection'] LOOP
        IF OLD.publication ? phase AND NEW.publication->phase IS DISTINCT FROM OLD.publication->phase THEN
            RAISE EXCEPTION 'immutable Holdings publication checkpoint differs' USING ERRCODE='23514';
        END IF;
    END LOOP;
    IF NEW.publication IS DISTINCT FROM OLD.publication THEN
        IF NEW.publication_revision <> OLD.publication_revision + 1 THEN
            RAISE EXCEPTION 'Holdings publication revision differs' USING ERRCODE='23514';
        END IF;
    ELSIF NEW.publication_revision <> OLD.publication_revision THEN
        RAISE EXCEPTION 'Holdings publication payload differs' USING ERRCODE='23514';
    END IF;
    IF (NEW.publication ? 'import' AND NOT (NEW.publication ? 'normalization'))
       OR (NEW.publication ? 'projection' AND NOT (NEW.publication ? 'import')) THEN
        RAISE EXCEPTION 'Holdings publication phases out of order' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER holdings_event_immutable
    BEFORE UPDATE ON intake.holdings_operation_event
    FOR EACH ROW EXECUTE FUNCTION intake.holdings_event_immutable();

REVOKE ALL ON intake.holdings_operation, intake.holdings_operation_event FROM PUBLIC;
GRANT SELECT, INSERT, UPDATE ON intake.holdings_operation, intake.holdings_operation_event TO platform_runtime;
REVOKE ALL ON FUNCTION intake.holdings_operation_immutable(), intake.holdings_event_immutable() FROM PUBLIC;

COMMIT;

