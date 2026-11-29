-- Durable write intent and publication readback for the approved Holdings task.
BEGIN;
CREATE TABLE IF NOT EXISTS intake.holdings_transfer_write_attempt (
    destination_key text PRIMARY KEY,
    workflow_id text NOT NULL,
    sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
    size_bytes bigint NOT NULL CHECK (size_bytes > 0)
);
CREATE TABLE IF NOT EXISTS intake.holdings_transfer_publication (
    workflow_id text PRIMARY KEY,
    receipt jsonb NOT NULL CHECK (jsonb_typeof(receipt) = 'object'),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
GRANT SELECT, INSERT ON intake.holdings_transfer_write_attempt, intake.holdings_transfer_publication TO platform_runtime;
COMMIT;
